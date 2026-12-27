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


def browser_installed() -> bool:
    """True when the exact Chromium this Playwright needs is already in our folder."""
    import playwright
    try:
        listed = json.loads((Path(playwright.__file__).parent / "driver/package/browsers.json").read_text(encoding="utf-8"))["browsers"]
        need = [f"{b['name'].replace('-', '_')}-{b['revision']}" for b in listed if b["name"] in ("chromium", "chromium-headless-shell", "ffmpeg")]
        return len(need) == 3 and all((Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]) / n / "INSTALLATION_COMPLETE").exists() for n in need)
    except (OSError, ValueError, KeyError):
        return False  # let the installer decide


def ensure_browser(log) -> None:
    """Download Chromium for Playwright on first run (about 150 MB, one time only)."""
    if browser_installed():
        return
    import logging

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


LOADING = """<html><body style="font-family:Segoe UI,system-ui;display:grid;place-items:center;height:100vh;margin:0;background:linear-gradient(165deg,#0a66d6,#0a3f95);color:#fff">
<style>@keyframes s{to{transform:rotate(360deg)}}</style><div style="text-align:center">
<svg width="72" height="72" viewBox="0 0 32 32"><path d="M6 26 15 17" stroke="#cfe3ff" stroke-width="2.6" stroke-linecap="round" stroke-dasharray="3.2 4.2"/>
<path d="M26 6 11.5 11.8l6.2 2.5 2.5 6.2z" fill="#fff" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>
<h2 style="margin:12px 0 6px">JobPilot</h2><p id="m" style="color:#e6f0ff;margin:0">Starting…</p>
<div style="width:22px;height:22px;border:3px solid #cfe3ff;border-right-color:transparent;border-radius:50%;margin:16px auto;animation:s .8s linear infinite"></div>
</div></body></html>"""


def main():
    d = configure_env()
    import logging
    logging.basicConfig(filename=d / "jobpilot.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs full addresses, and some hold API keys
    import uvicorn
    import webview

    port = free_port()
    webview.settings["ALLOW_DOWNLOADS"] = True  # approved resumes and letters, tracker CSV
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
            from .asgi import application
        except Exception:
            logging.exception("database setup failed")
            log("Can't reach PostgreSQL. Start Docker Desktop, run run.ps1 once, then open JobPilot again.")
            return
        log("Starting…")
        server = uvicorn.Server(uvicorn.Config(application, host="127.0.0.1", port=port, lifespan="off",
                                               log_level="warning", log_config=None))
        threading.Thread(target=server.run, daemon=True).start()
        if wait_for(port):
            from .background import automation
            automation.start()
            window.load_url(f"http://127.0.0.1:{port}/")
        else:
            log("Could not start JobPilot. Please restart the app.")

    webview.start(boot, private_mode=False, storage_path=str(app_dir() / "webview"))
    sys.exit(0)


if __name__ == "__main__":
    main()
