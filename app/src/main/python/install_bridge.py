import ast
import shutil
from pathlib import Path
from datetime import datetime

path = Path("app.py")
source = path.read_text()

marker = "# BOTSCOPE_HTTP_BRIDGE"

if marker in source:
    print("Bridge integration already exists.")
    raise SystemExit(0)

tree = ast.parse(source)

app_assignment = None

for node in tree.body:
    if isinstance(node, ast.Assign):
        if any(
            isinstance(target, ast.Name)
            and target.id == "app"
            for target in node.targets
        ):
            app_assignment = node
            break

    if isinstance(node, ast.AnnAssign):
        if (
            isinstance(node.target, ast.Name)
            and node.target.id == "app"
        ):
            app_assignment = node
            break

if app_assignment is None:
    raise SystemExit(
        "Could not safely locate the global app assignment. "
        "app.py was not modified."
    )

backup = Path(
    "app.py.before_bridge_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

shutil.copy2(path, backup)

lines = source.splitlines(keepends=True)
insert_at = app_assignment.end_lineno

addition = """
# BOTSCOPE_HTTP_BRIDGE
from integrations.bridge import register_routes as _register_bridge_routes
_register_bridge_routes(app)

"""

new_source = (
    "".join(lines[:insert_at])
    + addition
    + "".join(lines[insert_at:])
)

try:
    ast.parse(new_source)
    path.write_text(new_source)

    import py_compile
    py_compile.compile(str(path), doraise=True)

except Exception:
    shutil.copy2(backup, path)
    raise SystemExit(
        "Bridge installation failed. Original app.py restored."
    )

print("Bridge installed successfully.")
print("Backup:", backup)
