from pathlib import Path
import ast
import shutil
from datetime import datetime

app_file = Path("app.py")

if not app_file.exists():
    raise SystemExit("ERROR: app.py not found")

source = app_file.read_text()

marker = "# BOTSCOPE_JOIN_API_INTEGRATION"

if marker in source:
    print("Join API integration already exists.")
    raise SystemExit(0)

tree = ast.parse(source)

app_found = False

for node in tree.body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "app":
                if isinstance(node.value, ast.Call):
                    app_found = True

    elif isinstance(node, ast.AnnAssign):
        if isinstance(node.target, ast.Name) and node.target.id == "app":
            app_found = True

if not app_found:
    raise SystemExit(
        "ERROR: Could not safely identify the Starlette app variable. "
        "No changes made to app.py."
    )

backup = Path(
    "app.py.before_join_api_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

shutil.copy2(app_file, backup)

addition = '''

# BOTSCOPE_JOIN_API_INTEGRATION
try:
    from integrations.join_api import register_routes
    register_routes(app)
except Exception:
    import logging
    logging.getLogger("botscope").exception(
        "Join request API registration failed"
    )
'''

app_file.write_text(source.rstrip() + "\n" + addition)

try:
    ast.parse(app_file.read_text())
except SyntaxError:
    shutil.copy2(backup, app_file)
    raise SystemExit("Syntax error: original app.py restored.")

print("Join API integration added.")
print("Backup:", backup)
