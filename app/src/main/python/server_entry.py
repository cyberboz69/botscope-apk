import asyncio
import os
import shutil
import socket
import sys
import threading
import traceback

_lock = threading.Lock()
_started = False
_last_error = ""
_port = 8000


def _prepare_workdir(data_dir: str) -> str:
    os.environ["HOME"] = data_dir
    work_dir = os.path.join(data_dir, "botscope")
    os.makedirs(work_dir, exist_ok=True)

    bundle_dir = os.path.dirname(os.path.abspath(__file__))
    if bundle_dir not in sys.path:
        sys.path.insert(0, bundle_dir)

    # Copy UI assets into ~/botscope while keeping existing SQLite DB & sessions untouched
    asset_exts = (".html", ".js", ".css", ".svg", ".png", ".ico", ".webmanifest")
    for name in os.listdir(bundle_dir):
        if name.endswith(asset_exts):
            src = os.path.join(bundle_dir, name)
            dst = os.path.join(work_dir, name)
            if os.path.isfile(src):
                shutil.copyfile(src, dst)

    os.chdir(work_dir)
    return work_dir


def _run_uvicorn(data_dir: str, port: int):
    global _last_error
    try:
        _prepare_workdir(data_dir)
        import uvicorn
        import app as botscope_mod

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        config = uvicorn.Config(
            botscope_mod.app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            access_log=False,
            loop="asyncio",
            http="h11",
            ws="websockets",
        )
        server = uvicorn.Server(config)
        # Signal handlers cannot run inside a non-main thread on Android
        server.install_signal_handlers = lambda: None
        loop.run_until_complete(server.serve())
    except Exception:
        _last_error = traceback.format_exc()


def start_server(data_dir: str, port: int = 8000) -> str:
    global _started, _last_error, _port
    with _lock:
        _port = int(port)
        if _started and not _last_error:
            return "already_running"
        _last_error = ""
        _started = True
        t = threading.Thread(
            target=_run_uvicorn,
            args=(data_dir, _port),
            name="BotScopeUvicorn",
            daemon=True,
        )
        t.start()
        return "starting"


def get_status() -> str:
    if _last_error:
        return "error:" + _last_error
    try:
        with socket.create_connection(("127.0.0.1", _port), timeout=0.25):
            return "ready"
    except OSError:
        return "starting"
