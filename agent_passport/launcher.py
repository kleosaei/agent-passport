"""Open the Agent Passport GUI in a clean desktop window.

The window is a local single-page app served on 127.0.0.1 and shown in an
app-mode window (Microsoft Edge or Google Chrome), so no browser chrome,
tabs or address bar are visible. When no Chromium browser is found the
default browser is used instead.
"""
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from .server import create_server
from .store import passport_home

_WINDOWS_CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
)
_MAC_CANDIDATES = (
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
_NIX_NAMES = ("microsoft-edge", "microsoft-edge-stable", "google-chrome",
              "google-chrome-stable", "chromium", "chromium-browser")


def find_browser(prefer=None):
    """Return ``(path, kind)`` for a Chromium browser, or ``(None, None)``."""
    prefer = (prefer or "").strip().lower()
    if prefer == "default":
        return None, None
    env_path = os.environ.get("AGENT_PASSPORT_BROWSER", "").strip()
    candidates = []
    if env_path:
        candidates.append(env_path)
    if sys.platform == "win32":
        candidates.extend(_WINDOWS_CANDIDATES)
    elif sys.platform == "darwin":
        candidates.extend(_MAC_CANDIDATES)
    else:
        candidates.extend(shutil.which(n) or "" for n in _NIX_NAMES)
    normalized = []
    for item in candidates:
        if item and item not in normalized:
            normalized.append(item)
    for path in normalized:
        if not Path(path).is_file():
            continue
        kind = "chrome" if "chrome" in Path(path).name.lower() else "edge"
        if prefer in ("edge", "chrome") and kind != prefer:
            continue
        return path, kind
    return None, None


def window_profile_dir():
    directory = passport_home() / "gui-window-profile"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def browser_command(browser, url, profile_dir, width=1280, height=840):
    return [
        browser,
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        f"--window-size={width},{height}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate,msEdgeTranslate",
        "--disable-session-crashed-bubble",
        "--disable-popup-blocking",
    ]


def launch_window(url, browser=None, profile_dir=None, width=1280, height=840):
    """Open ``url`` as a desktop app window. Returns a Popen handle or None."""
    path, _kind = find_browser(browser)
    if not path:
        webbrowser.open(url)
        return None
    profile = Path(profile_dir) if profile_dir else window_profile_dir()
    profile.mkdir(parents=True, exist_ok=True)
    cmd = browser_command(path, url, str(profile), width, height)
    creationflags = 0
    if sys.platform == "win32":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=creationflags)
    except OSError:
        webbrowser.open(url)
        return None


def run_gui(no_window=False, port=0, browser=None, host="127.0.0.1", quiet=True):
    """Start the local server and (unless ``no_window``) the desktop window.

    Blocks until the window closes or the user presses Ctrl+C / Quit.
    """
    server, service = create_server(host=host, port=port, quiet=quiet)
    stop_event = threading.Event()
    server._stop_event = stop_event

    def request_shutdown():
        if not stop_event.is_set():
            stop_event.set()
            try:
                server.shutdown()
            except Exception:
                pass

    service._on_quit = request_shutdown
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}/"
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True)
    thread.start()
    proc = None
    try:
        if no_window:
            print(url, flush=True)
            try:
                while not stop_event.wait(0.3):
                    if not thread.is_alive():
                        break
            except KeyboardInterrupt:
                pass
        else:
            proc = launch_window(url, browser=browser)
            if proc is None:
                # Default browser fallback: keep serving until Ctrl+C.
                print("Agent Passport is running at " + url + "  (Ctrl+C to stop)", flush=True)
                try:
                    while not stop_event.wait(0.3) and thread.is_alive():
                        pass
                except KeyboardInterrupt:
                    pass
            else:
                # A dedicated profile keeps the browser process attached to the
                # app window, so the server stops shortly after the window closes.
                while not stop_event.wait(0.2) and thread.is_alive():
                    if proc.poll() is not None:
                        # Grace period for any in-flight save requests.
                        stop_event.wait(0.6)
                        break
        return 0
    finally:
        try:
            server.shutdown()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
        thread.join(timeout=1.0)
