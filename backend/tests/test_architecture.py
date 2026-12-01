import ast
from importlib.util import resolve_name
from pathlib import Path


APP = Path(__file__).resolve().parents[1] / "app"
APPLICATION_IMPORTS = {
    "app.core": set(),
    "app.engine": {"app.core"},
    "app.view_schema": set(),
    "app.schemas": {"app.core", "app.engine", "app.view_schema"},
    "app.registry": {"app.core", "app.algorithms"},
    "app.exhibit_resources": {"app.core", "app.engine", "app.registry"},
    "app.main": {"app.core", "app.engine", "app.exhibit_resources", "app.registry", "app.schemas"},
}
HTTP_FRAMEWORKS = {"fastapi", "pydantic", "starlette", "uvicorn"}


def imported_modules(tree, package, modules):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from ((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            name = "." * node.level + (node.module or "")
            target = resolve_name(name, package)
            children = [f"{target}.{alias.name}" for alias in node.names]
            imported = [child for child in children if child in modules]
            if imported:
                yield from ((node.lineno, child) for child in imported)
            else:
                yield node.lineno, target


def test_server_dependency_direction():
    files = {}
    for path in sorted(APP.rglob("*.py")):
        parts = path.relative_to(APP).with_suffix("").parts
        package = parts[:-1]
        module = package if path.stem == "__init__" else parts
        files[".".join(("app", *module))] = (path, ".".join(("app", *package)))

    def is_exhibit(module):
        return module.startswith("app.algorithms.") and not files[module][0].stem.startswith("_")

    helper_modules = {module for module in files if module.startswith("app.algorithms.") and not is_exhibit(module)}
    violations = []
    for module, (path, package) in files.items():
        allowed = APPLICATION_IMPORTS.get(module, set())
        if module in helper_modules:
            allowed = {"app.core"}
        elif is_exhibit(module):
            allowed = {"app.core", *helper_modules}

        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for line, target in imported_modules(tree, package, files):
            target_root = target.split(".", 1)[0]
            if target_root == "app" and target not in allowed:
                violations.append(f"{path.relative_to(APP.parent)}:{line} {module} imports {target}")
            if target_root in HTTP_FRAMEWORKS and module not in {"app.main", "app.schemas", "app.view_schema"}:
                violations.append(f"{path.relative_to(APP.parent)}:{line} {module} imports {target}")

    assert not violations, "Forbidden application dependencies:\n" + "\n".join(violations)
