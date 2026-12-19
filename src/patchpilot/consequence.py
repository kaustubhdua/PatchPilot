"""Repository-local consequence analysis using Python AST and import relationships.

This module is deliberately static: it never imports, executes, installs, or evaluates
repository code. Edges retain evidence so impact predictions remain inspectable.
"""
from __future__ import annotations

import ast
import importlib.util
from collections import deque
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from patchpilot.parser import parse_unified_diff


@dataclass(frozen=True, slots=True)
class GraphEdge:
    source: str
    target: str
    kind: str
    evidence: str


@dataclass(slots=True)
class Consequence:
    path: str
    depth: int
    relationship: str
    causal_path: list[str] = field(default_factory=list)
    confidence: str = "medium"
    edge_evidence: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ConsequenceReport:
    repository: str
    changed_files: list[str]
    impacted_files: list[Consequence]
    targeted_tests: list[str]
    coverage_selected_tests: list[str]
    graph_only_tests: list[str]
    shared_tests: list[str]
    warnings: list[str]
    graph_stats: dict[str, int]
    analysis_mode: str = "static-python-ast"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class _Module:
    path: str
    module: str
    imports: set[str] = field(default_factory=set)
    symbols: dict[str, str] = field(default_factory=dict)
    calls: list[tuple[str, str]] = field(default_factory=list)
    is_test: bool = False


class _ModuleVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.scope: list[str] = []
        self.symbols: dict[str, str] = {}
        self.calls: list[tuple[str, str]] = []

    @property
    def current_symbol(self) -> str:
        return ".".join(self.scope) if self.scope else "<module>"

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        qualname = ".".join([*self.scope, node.name])
        self.symbols[node.name] = qualname
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualname = ".".join([*self.scope, node.name])
        self.symbols[node.name] = qualname
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_Call(self, node: ast.Call) -> None:
        name = _call_name(node.func)
        if name:
            self.calls.append((self.current_symbol, name.split(".")[-1]))
        self.generic_visit(node)


def _call_name(node: ast.expr) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _module_name(path: Path, root: Path) -> str:
    relative = path.relative_to(root)
    parts = list(relative.with_suffix("").parts)
    if parts and parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _resolve_import(module: str, modules: dict[str, _Module]) -> str | None:
    parts = module.split(".")
    while parts:
        candidate = ".".join(parts)
        if candidate in modules:
            return modules[candidate].path
        parts.pop()
    return None


def _relative_import_name(node: ast.ImportFrom, current: _Module) -> list[str]:
    if node.level == 0:
        if not node.module:
            return []
        return [
            node.module,
            *(f"{node.module}.{alias.name}" for alias in node.names if alias.name != "*"),
        ]
    package = (
        current.module
        if current.path.endswith("__init__.py")
        else current.module.rpartition(".")[0]
    )
    relative = "." * node.level + (node.module or "")
    try:
        base = importlib.util.resolve_name(relative, package)
    except (ImportError, ValueError):
        return []
    if node.module:
        return [base, *(f"{base}.{alias.name}" for alias in node.names if alias.name != "*")]
    return [f"{base}.{alias.name}" for alias in node.names if alias.name != "*"]


def _safe_python_files(root: Path) -> Iterable[Path]:
    ignored = {".git", ".venv", "venv", "__pycache__", "node_modules", "build", "dist"}
    for path in root.rglob("*.py"):
        if not any(part in ignored for part in path.parts):
            yield path


def index_repository(
    repository_root: str | Path,
) -> tuple[dict[str, _Module], list[GraphEdge], list[str]]:
    """Index Python modules and conservative import/call relationships."""
    root = Path(repository_root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Repository root is not a directory: {root}")

    modules: dict[str, _Module] = {}
    warnings: list[str] = []
    source_files = sorted(_safe_python_files(root))
    for path in source_files:
        relative = path.relative_to(root).as_posix()
        module_name = _module_name(path, root)
        modules[module_name] = _Module(
            path=relative,
            module=module_name,
            is_test=(
                "/tests/" in f"/{relative.lower()}/"
                or relative.lower().startswith(("tests/", "test_"))
                or path.name.startswith("test_")
            ),
        )

    for path in source_files:
        relative = path.relative_to(root).as_posix()
        module_name = _module_name(path, root)
        module = modules[module_name]
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=relative)
        except (OSError, UnicodeError, SyntaxError) as exc:
            warnings.append(f"{relative}: AST indexing skipped ({type(exc).__name__}).")
            continue

        visitor = _ModuleVisitor()
        visitor.visit(tree)
        module.symbols = visitor.symbols
        module.calls = visitor.calls
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                module.imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module.imports.update(_relative_import_name(node, module))

    edges: list[GraphEdge] = []
    for module in modules.values():
        for imported in sorted(module.imports):
            target = _resolve_import(imported, modules)
            if target and target != module.path:
                edges.append(
                    GraphEdge(
                        source=module.path,
                        target=target,
                        kind="imports",
                        evidence=f"{module.module} imports {imported}",
                    )
                )

    symbol_owners: dict[str, list[str]] = {}
    for module in modules.values():
        for name in module.symbols:
            symbol_owners.setdefault(name, []).append(module.path)
    for module in modules.values():
        for caller, callee in module.calls:
            for owner in symbol_owners.get(callee, []):
                if owner != module.path:
                    edges.append(
                        GraphEdge(
                            source=module.path,
                            target=owner,
                            kind="calls-symbol",
                            evidence=(
                                f"{module.path}:{caller} calls symbol {callee} "
                                f"defined in {owner}"
                            ),
                        )
                    )

    # Deduplicate exact edges while preserving deterministic ordering.
    unique: dict[tuple[str, str], GraphEdge] = {}
    for edge in edges:
        unique.setdefault((edge.source, edge.target), edge)
    return modules, sorted(unique.values(), key=lambda e: (e.source, e.target, e.kind)), warnings


def analyze_consequences(
    repository_root: str | Path,
    diff: str,
    *,
    max_depth: int = 5,
    max_impacted_files: int = 200,
    coverage_data: dict | None = None,
) -> ConsequenceReport:
    """Predict downstream Python file and test impact from a unified diff.

    Relationships are traversed backwards: if A imports/calls B, changing B may
    affect A. Results are hypotheses, not proof of runtime failure.
    """
    if max_depth < 1 or max_depth > 20:
        raise ValueError("max_depth must be between 1 and 20")
    if max_impacted_files < 1 or max_impacted_files > 2_000:
        raise ValueError("max_impacted_files must be between 1 and 2000")

    root = Path(repository_root).expanduser().resolve()
    modules, edges, warnings = index_repository(root)
    parsed = parse_unified_diff(diff)
    changed = sorted({
        item.path.replace("\\", "/")
        for item in parsed
        if item.path
    })
    changed.extend(sorted({
        item.old_path.replace("\\", "/")
        for item in parsed
        if item.renamed and item.old_path
    }))
    changed = sorted(set(changed))

    deleted_modules = {
        _module_name(root / item.path, root): item.path
        for item in parsed
        if item.deleted and item.path
    }
    for module in modules.values():
        for imported in sorted(module.imports):
            deleted_path = deleted_modules.get(imported)
            if deleted_path:
                edges.append(
                    GraphEdge(
                        source=module.path,
                        target=deleted_path,
                        kind="imports-deleted-module",
                        evidence=f"{module.module} imports deleted module {imported}",
                    )
                )

    reverse: dict[str, list[GraphEdge]] = {}
    for edge in edges:
        reverse.setdefault(edge.target, []).append(edge)

    queue = deque((path, 0, [path], []) for path in changed)
    visited = set(changed)
    impacted: list[Consequence] = []
    impacted_test_paths: set[str] = set()

    while queue and len(impacted) < max_impacted_files:
        current, depth, chain, evidence_chain = queue.popleft()
        if depth >= max_depth:
            continue
        for edge in reverse.get(current, []):
            dependent = edge.source
            if dependent in visited:
                continue
            visited.add(dependent)
            next_chain = [*chain, dependent]
            next_evidence = [*evidence_chain, edge.evidence]
            module = next((m for m in modules.values() if m.path == dependent), None)
            is_test = bool(module and module.is_test)
            if is_test:
                impacted_test_paths.add(dependent)
            impacted.append(
                Consequence(
                    path=dependent,
                    depth=depth + 1,
                    relationship=edge.kind,
                    causal_path=next_chain,
                    confidence="medium" if edge.kind == "imports" else "low",
                    edge_evidence=next_evidence,
                )
            )
            queue.append((dependent, depth + 1, next_chain, next_evidence))

    changed_modules = {m.path: m for m in modules.values()}
    for path in changed:
        module = changed_modules.get(path)
        if module and module.is_test:
            impacted_test_paths.add(path)

    missing = [path for path in changed if path not in {m.path for m in modules.values()}]
    if missing:
        warnings.append(
            "Changed paths not present as indexed Python modules (possibly non-Python or deleted): "
            + ", ".join(missing[:10])
        )
    if not changed:
        warnings.append("No changed file paths could be extracted from the supplied diff.")
    if len(impacted) >= max_impacted_files:
        warnings.append("Impact traversal reached max_impacted_files; results are truncated.")

    coverage_tests: set[str] = set()
    if coverage_data is not None:
        coverage_files = coverage_data.get("files", {})
        for item in parsed:
            file_path = item.path.replace("\\", "/")
            file_record = next(
                (
                    value
                    for key, value in coverage_files.items()
                    if key.replace("\\", "/").endswith(file_path)
                    or file_path.endswith(key.replace("\\", "/"))
                ),
                {},
            )
            contexts = file_record.get("contexts", {})
            for line_number in item.added_line_numbers:
                for context in contexts.get(str(line_number), []):
                    test_id = context.split("|", 1)[0]
                    test_path = test_id.split("::", 1)[0]
                    if test_path.endswith(".py"):
                        coverage_tests.add(test_path.replace("\\", "/"))

    graph_tests = set(impacted_test_paths)
    impacted.sort(key=lambda item: (item.depth, item.path))
    return ConsequenceReport(
        repository=str(root),
        changed_files=changed,
        impacted_files=impacted,
        targeted_tests=sorted(impacted_test_paths),
        coverage_selected_tests=sorted(coverage_tests),
        graph_only_tests=sorted(graph_tests - coverage_tests),
        shared_tests=sorted(graph_tests & coverage_tests),
        warnings=warnings,
        graph_stats={
            "modules": len(modules),
            "edges": len(edges),
            "symbols": sum(len(module.symbols) for module in modules.values()),
            "impacted_files": len(impacted),
        },
    )
