import ast
import os
import py_compile
import shutil

SRC = os.path.expanduser("~/botscope")
DST = os.path.expanduser("~/botscope-apk/app/src/main/python")
GRADLE = os.path.expanduser("~/botscope-apk/app/build.gradle")

os.makedirs(DST, exist_ok=True)
ALLOW_EXTS = (".py", ".html", ".js", ".css", ".svg", ".png", ".ico", ".webmanifest")

copied = []
for name in sorted(os.listdir(SRC)):
    src_path = os.path.join(SRC, name)
    if not os.path.isfile(src_path):
        continue
    if not name.endswith(ALLOW_EXTS):
        continue
    if "_before_" in name or "backup" in name.lower() or name == "server_entry.py":
        continue
    dst_path = os.path.join(DST, name)
    shutil.copy2(src_path, dst_path)
    copied.append(name)
    if name.endswith(".py"):
        py_compile.compile(dst_path, doraise=True)

py_compile.compile(os.path.join(DST, "server_entry.py"), doraise=True)

# Auto-check if app.py imports fastapi or aiofiles and ensure build.gradle has them
imports = set()
for name in copied:
    if name.endswith(".py"):
        tree = ast.parse(open(os.path.join(DST, name)).read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    imports.add(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])

extra_map = {
    "fastapi": '            install "fastapi==0.104.1"\n            install "pydantic<2"\n',
    "aiofiles": '            install "aiofiles"\n',
    "jinja2": '            install "jinja2"\n',
}
gradle_txt = open(GRADLE).read()
added = []
for mod, line in extra_map.items():
    if mod in imports and f'install "{mod}' not in gradle_txt:
        gradle_txt = gradle_txt.replace('            install "rsa"\n', '            install "rsa"\n' + line, 1)
        added.append(mod)
if added:
    open(GRADLE, "w").write(gradle_txt)

print("Bundled files:", ", ".join(copied))
if added:
    print("Auto-added pip deps:", ", ".join(added))
print("CHUNK 2 (PYTHON ENTRYPOINT + BUNDLE) READY!")
