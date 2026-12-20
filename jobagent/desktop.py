r"""JobPilot desktop app: runs the server in the background and shows it in a native window.

Accounts and jobs are stored in PostgreSQL. Resume files and keys live in %LOCALAPPDATA%\JobPilot."""
from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path


def app_dir() -> Path:
    base = os.getenv("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    d = Path(base) / "JobPilot"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_or_create_keys(d: Path) -> dict:
    """Keys are created once per Windows user and kept in their private app-data folder."""
    f = d / "keys.json"
    if f.exists():
        return json.loads(f.read_text())
    from cryptography.fernet import Fernet
    keys = {"encryption_key": Fernet.generate_key().decode(), "secret_key": secrets.token_urlsafe(48)}
    f.write_text(json.dumps(keys))
    return keys


def configure_env() -> Path:
    d = app_dir()
    keys = load_or_create_keys(d)
    os.environ.setdefault("JOBAGENT_ENCRYPTION_KEY", keys["encryption_key"])
    os.environ.setdefault("JOBAGENT_SECRET_KEY", keys["secret_key"])
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobagent.settings")
    os.environ.setdefault("JOBAGENT_DATA_DIR", str(d / "data"))
    # Keep the browser engine in our app-data folder so it survives app updates/rebuilds.
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(d / "browsers"))
    return d


def prepare_database() -> None:
    """Create or update the PostgreSQL tables."""
    import django
    from django.core.management import call_command
    django.setup()
    call_command("migrate", interactive=False, verbosity=0)


def ensure_browser(log) -> None:
    import logging
    """Download Chromium for Playwright on first run (about 150 MB, one time only)."""
    from playwright._impl._driver import compute_driver_executable, get_driver_env
    exe = compute_driver_executable()
    cmd = [*exe, "install", "chromium"] if isinstance(exe, tuple) else [str(exe), "install", "chromium"]
    log("Checking the browser engine (first start can take a few minutes)…")
    r = subprocess.run(cmd, env=get_driver_env(), capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    logging.info("playwright install rc=%s out=%s err=%s", r.returncode, r.stdout[-2000:], r.stderr[-2000:])
    r.check_returncode()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(port: int, timeout=30) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.2)
    return False


LOADING = """<html><body style="font-family:Segoe UI,system-ui;display:grid;place-items:center;height:100vh;margin:0;
background:linear-gradient(160deg,#0a1330,#10246a 65%,#09535f);color:#fff"><style>
@keyframes p{50%{transform:scale(1.08);box-shadow:0 0 38px #2f5bff}}@keyframes s{to{transform:rotate(360deg)}}</style>
<div style="text-align:center"><div style="width:64px;height:64px;border-radius:18px;background:linear-gradient(135deg,#2f5bff,#00b8a9);
display:grid;place-items:center;font-size:30px;font-weight:700;margin:auto;animation:p 1.6s ease-in-out infinite">J</div>
<h2 style="margin:16px 0 6px">JobPilot</h2><p id="m" style="color:#b9c8f7;margin:0">Starting…</p>
<div style="width:22px;height:22px;border:3px solid #00b8a9;border-right-color:transparent;border-radius:50%;margin:16px auto;animation:s .8s linear infinite"></div>
</div></body></html>"""


def main():
    d = configure_env()
    import logging
    logging.basicConfig(filename=d / "jobpilot.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    import uvicorn
    import webview

    port = free_port()
    window = webview.create_window("JobPilot", html=LOADING, width=1280, height=860, min_size=(900, 600))

    def log(msg):
        try:
            window.evaluate_js(f"document.getElementById('m').textContent = {json.dumps(msg)}")
        except Exception:
            pass

    def boot():
        try:
            ensure_browser(log)
        except Exception as e:  # app still works; form reading will report the problem
            logging.exception("browser install failed")
            log(f"Browser engine setup failed ({e}). Starting anyway…")
            time.sleep(2)
        log("Connecting to the database…")
        try:
            prepare_database()
            from jobagent.asgi import application
        except Exception:
            logging.exception("database setup failed")
            log("Can't reach PostgreSQL. Start Docker Desktop, run run.ps1 once, then open JobPilot again.")
            return
        log("Starting…")
        server = uvicorn.Server(uvicorn.Config(application, host="127.0.0.1", port=port, lifespan="off",
                                               log_level="warning", log_config=None))
        threading.Thread(target=server.run, daemon=True).start()
        if wait_for(port):
            window.load_url(f"http://127.0.0.1:{port}/")
        else:
            log("Could not start JobPilot. Please restart the app.")

    webview.start(boot, private_mode=False, storage_path=str(app_dir() / "webview"))
    sys.exit(0)


if __name__ == "__main__":
    main()
