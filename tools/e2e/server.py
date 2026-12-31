"""Start the Agent Passport GUI server for end-to-end tests.

Usage: python tools/e2e/server.py <home_dir> <port_file>
The chosen port is written to <port_file> once the server is listening.
"""
import os
import sys
import threading
from pathlib import Path

home = sys.argv[1]
port_file = sys.argv[2]
os.makedirs(home, exist_ok=True)
os.environ["AGENT_PASSPORT_HOME"] = home
os.environ["AGENT_PASSPORT_LANG"] = "en"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agent_passport.gui_service import GuiService  # noqa: E402
from agent_passport.server import create_server  # noqa: E402

svc = GuiService()
server, svc = create_server(svc, host="127.0.0.1", port=0, quiet=False)
port = server.server_address[1]
with open(port_file, "w", encoding="utf-8") as fh:
    fh.write(str(port))


def stop():
    server.shutdown()


svc._on_quit = lambda: threading.Thread(target=stop, daemon=True).start()
try:
    server.serve_forever(poll_interval=0.2)
finally:
    server.server_close()
