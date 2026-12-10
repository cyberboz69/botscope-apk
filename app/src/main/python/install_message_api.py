import ast
import shutil
from pathlib import Path
from datetime import datetime

path = Path("app.py")
source = path.read_text()

marker = "# BOTSCOPE_MESSAGE_API"

if marker in source:
    print("Message API already installed.")
    raise SystemExit(0)

tree = ast.parse(source)

assignment = None

for node in tree.body:
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        targets = (
            node.targets if isinstance(node, ast.Assign)
            else [node.target]
        )

        if any(
            isinstance(target, ast.Name) and target.id == "app"
            for target in targets
        ):
            assignment = node
            break

if assignment is None:
    raise SystemExit("Could not locate global app. No changes made.")

backup = Path(
    "app.py.before_message_api_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

shutil.copy2(path, backup)

lines = source.splitlines(keepends=True)
position = assignment.end_lineno

addition = """
# BOTSCOPE_MESSAGE_API
from integrations.message_api import register_routes as _register_message_api
_register_message_api(app)

"""

updated = (
    "".join(lines[:position])
    + addition
    + "".join(lines[position:])
)

try:
    ast.parse(updated)
    path.write_text(updated)

    import py_compile
    py_compile.compile(str(path), doraise=True)

except Exception:
    shutil.copy2(backup, path)
    raise SystemExit("Installation failed. Original app.py restored.")

print("Message API installed successfully.")
print("Backup:", backup)
