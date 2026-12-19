from pathlib import Path

import pytest

from patchpilot.consequence import analyze_consequences, index_repository


def write(root: Path, path: str, content: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def test_change_propagates_to_importers_and_downstream_tests(tmp_path: Path):
    write(tmp_path, "src/app/auth.py", "def validate_session(token):\n    return bool(token)\n")
    write(
        tmp_path,
        "src/app/middleware.py",
        """from app.auth import validate_session

def guard(token):
    return validate_session(token)
""",
    )
    write(
        tmp_path,
        "tests/test_login.py",
        """from app.middleware import guard

def test_login():
    assert guard('x')
""",
    )

    diff = (
        "diff --git a/src/app/auth.py b/src/app/auth.py\n"
        "--- a/src/app/auth.py\n+++ b/src/app/auth.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-    return bool(token)\n+    return token == 'valid'\n"
    )
    report = analyze_consequences(
        tmp_path,
        diff,
        coverage_data={
            "files": {
                "src/app/auth.py": {
                    "contexts": {"1": ["tests/test_coverage.py::test_auth|run"]}
                }
            }
        },
    )

    assert report.changed_files == ["src/app/auth.py"]
    impacted = {item.path for item in report.impacted_files}
    assert "src/app/middleware.py" in impacted
    assert "tests/test_login.py" in impacted
    assert "tests/test_login.py" in report.targeted_tests
    assert report.coverage_selected_tests == ["tests/test_coverage.py"]
    assert report.graph_only_tests == ["tests/test_login.py"]
    test_impact = next(item for item in report.impacted_files if item.path == "tests/test_login.py")
    assert len(test_impact.edge_evidence) == 2
    assert any("imports app.middleware" in evidence for evidence in test_impact.edge_evidence)
    assert test_impact.causal_path == [
        "src/app/auth.py",
        "src/app/middleware.py",
        "tests/test_login.py",
    ]


def test_indexing_is_static_and_reports_syntax_errors(tmp_path: Path):
    write(tmp_path, "src/pkg/good.py", "def run():\n    return 1\n")
    write(tmp_path, "src/pkg/broken.py", "def broken(:\n")
    modules, edges, warnings = index_repository(tmp_path)

    assert "pkg.good" in modules
    assert "pkg.broken" in modules
    assert edges == []
    assert any("SyntaxError" in warning for warning in warnings)


def test_unknown_changed_file_is_reported_without_failing(tmp_path: Path):
    write(tmp_path, "src/pkg/core.py", "def run():\n    return True\n")
    diff = (
        "diff --git a/config/settings.yaml b/config/settings.yaml\n"
        "--- a/config/settings.yaml\n+++ b/config/settings.yaml\n"
        "@@ -1 +1 @@\n-old: false\n+old: true\n"
    )
    report = analyze_consequences(tmp_path, diff)
    assert report.changed_files == ["config/settings.yaml"]
    assert any("not present as indexed" in warning for warning in report.warnings)


def test_analysis_limits_are_validated(tmp_path: Path):
    with pytest.raises(ValueError, match="max_depth"):
        analyze_consequences(tmp_path, "diff", max_depth=0)


def test_relative_imports_resolve_and_deleted_modules_propagate(tmp_path: Path):
    write(tmp_path, "src/pkg/__init__.py", "")
    core_path = tmp_path / "src/pkg/core.py"
    write(tmp_path, "src/pkg/core.py", "def run():\n    return True\n")
    write(
        tmp_path,
        "src/pkg/consumer.py",
        "from . import core\n"
        "\ndef use():\n"
        "    return core.run()\n",
    )
    core_path.unlink()
    diff = (
        "diff --git a/src/pkg/core.py b/src/pkg/core.py\n"
        "deleted file mode 100644\n"
        "--- a/src/pkg/core.py\n+++ /dev/null\n"
        "@@ -1,2 +0,0 @@\n"
        "-def run():\n"
        "-    return True\n"
    )
    report = analyze_consequences(tmp_path, diff)
    assert report.changed_files == ["src/pkg/core.py"]
    assert "src/pkg/consumer.py" in {item.path for item in report.impacted_files}
