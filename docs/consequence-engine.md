# Consequence engine (initial implementation)

PatchPilot now has an opt-in, repository-local Python consequence analyzer. It complements the existing diff-only risk analyzer and does not replace it.

## What it does

1. Reads Python source files under a local repository root.
2. Parses source with Python's built-in AST without importing or executing it.
3. Extracts module imports, defined symbols, and simple call-name references.
4. Builds evidence-bearing dependency edges.
5. Starts from paths in a unified diff and traverses dependency edges backwards (dependents of changed modules).
6. Optionally reads a coverage.py JSON report with per-test contexts to select tests that executed changed lines.
7. Compares graph-selected tests with the changed-line coverage baseline and reports graph-only candidates.
8. Reports downstream files, causal file paths, likely affected test files, indexing warnings, and graph statistics.

An import edge is stronger evidence than a bare same-name call match. Call-name matches are deliberately low-confidence because they do not yet resolve lexical scope, dynamic dispatch, aliases, or full symbol identity.

## CLI

Run against a checked-out repository and a patch:

```bash
patchpilot consequence \
  --repo-root . \
  --diff-file change.diff \
  --max-depth 5
```

Get machine-readable JSON:

```bash
patchpilot consequence --repo-root . --diff-file change.diff --json

# Optional: compare against coverage.py per-test contexts for changed lines
python -m pip install pytest-cov coverage
pytest --cov=src --cov-context=test
coverage json --show-contexts -o coverage.json
patchpilot consequence --repo-root . --diff-file change.diff --coverage-json coverage.json
```

The command analyzes the repository state present at `--repo-root`; check out the intended head revision before running it. It does not fetch refs or execute project code.

## Current boundaries

- Python only; TypeScript/JavaScript and other languages are not indexed yet.
- Import and simple call-name edges only; no type inference, full call graph, dynamic dispatch, framework route discovery, database schema lineage, or API contract diffing yet.
- Graph test selection is inferred from import reachability and test-file naming. The optional changed-line baseline depends on an existing coverage.py JSON artifact with per-test contexts; neither strategy executes tests.
- The analyzer reports impact hypotheses, not defect probabilities or proof of regression.
- Syntax errors and non-Python changed paths are surfaced as warnings.
- The analyzer does not clone repositories, install dependencies, import project modules, run tests, or execute untrusted pull-request code.

## Next validation milestone

Compare this graph-based candidate-test set against changed-file/changed-line selection on a versioned set of historical regressions. Execute tests only in a separate disposable runner with no secrets, restricted network access, resource limits, and an explicit trust policy. Report recall, precision, selected-test count, execution time, and missed regressions; do not claim superiority until that experiment is reproducible.
