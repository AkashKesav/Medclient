"""Guards against failure paths that raise a second error (e.g. undefined names).

The scoring/chat fixes added error branches that reference `logger`. If the module never
imported logging, the error path itself raises NameError and the API returns 500 instead of
the intended 409 — a bug that only shows up when the failure path runs.
"""
import ast
import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def _module_defines_or_imports(tree: ast.Module, name: str) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Import):
            if any((a.asname or a.name.split(".")[0]) == name for a in node.names):
                return True
        if isinstance(node, ast.ImportFrom):
            if any((a.asname or a.name) == name for a in node.names):
                return True
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
            return True
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return True
    return False


def _parse(path: pathlib.Path) -> ast.Module:
    # Several modules are saved as UTF-8-with-BOM; ast.parse rejects the BOM if it is kept.
    return ast.parse(path.read_text(encoding="utf-8-sig"))


def test_logger_is_defined_wherever_used():
    offenders = []
    for path in APP.rglob("*.py"):
        tree = _parse(path)
        used = any(
            isinstance(n, ast.Name) and n.id == "logger" for n in ast.walk(tree)
        )
        if used and not _module_defines_or_imports(tree, "logger"):
            offenders.append(str(path.relative_to(APP)))
    assert offenders == [], f"modules use `logger` without defining it: {offenders}"


def test_settings_used_in_modules_that_reference_it():
    offenders = []
    for path in APP.rglob("*.py"):
        tree = _parse(path)
        used = any(isinstance(n, ast.Name) and n.id == "get_settings" for n in ast.walk(tree))
        if used and not _module_defines_or_imports(tree, "get_settings"):
            offenders.append(str(path.relative_to(APP)))
    assert offenders == [], f"modules call get_settings without importing it: {offenders}"
