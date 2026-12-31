"""Local HTTP transport for the Agent Passport desktop GUI (stdlib only).

The server binds to 127.0.0.1 and serves the static single-page app plus a
small JSON API. It is intentionally tiny: all business rules live in
``gui_service.GuiService``.
"""
import json
import mimetypes
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .gui_service import GuiError, GuiService
from .i18n import resolve_ui_lang

GUI_DIR = Path(__file__).resolve().parent / "gui"
MAX_BODY = 8 * 1024 * 1024

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}

POST_ACTIONS = {
    "settings": "set_settings",
    "passport": "open_passport",
    "profiles": "profiles",
    "snapshots": "snapshots",
    "init": "init_passport",
    "save_raw": "save_raw",
    "validate": "validate_file",
    "doctor": "doctor",
    "add": "add_item",
    "edit": "edit_item",
    "done": "done_task",
    "delete": "delete_item",
    "import_preview": "import_preview",
    "import_save": "import_save",
    "export": "export",
    "quiz_create": "quiz_create",
    "quiz_grade": "quiz_grade",
    "quota": "quota",
    "diff": "diff",
    "merge": "merge",
    "restore": "restore",
    "snapshot_preview": "snapshot_preview",
    "profile_create": "profile_create",
    "profile_use": "profile_use",
    "profile_rename": "profile_rename",
    "fs_list": "fs_list",
    "fs_read": "fs_read",
    "reveal": "reveal",
    "quit": "quit_app",
}

GET_ACTIONS = {
    "bootstrap": "bootstrap",
    "i18n": "i18n_payload",
    "passport": "open_passport",
    "profiles": "profiles",
    "snapshots": "snapshots",
    "fs_list": "fs_list",
    "validate": "validate_file",
    "doctor": "doctor",
    "quota": "quota",
    "export": "export",
    "quiz_create": "quiz_create",
    "diff": "diff",
    "merge": "merge",
}


class GuiHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler, service=None, quiet=True):
        super().__init__(addr, handler)
        self.service = service or GuiService()
        self.quiet = quiet


class GuiHandler(BaseHTTPRequestHandler):
    server_version = "AgentPassportGUI/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # noqa: A003 - stdlib hook
        if not getattr(self.server, "quiet", True):
            sys.stderr.write("[gui] " + (fmt % args) + "\n")

    # ------------------------------------------------------------- responses
    def _send(self, status, body, content_type):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    def _error_json(self, exc):
        extra = dict(getattr(exc, "extra", {}) or {})
        payload = {"ok": False, "error": str(getattr(exc, "message", exc)),
                   "code": getattr(exc, "code", "error")}
        payload.update(extra)
        return payload

    def _lang_from(self, payload=None):
        if isinstance(payload, dict) and payload.get("lang"):
            return payload.get("lang")
        query = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(query)
        return (params.get("lang") or [""])[0]

    def _query_payload(self):
        query = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(query, keep_blank_values=True)
        out = {}
        for key, values in params.items():
            out[key] = values[0] if values else ""
        return out

    def _body_payload(self):
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError:
            raise GuiError("invalid Content-Length", "bad_request", 400)
        if length < 0 or length > MAX_BODY:
            raise GuiError("request body too large", "too_large", 413)
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GuiError("invalid JSON body: " + str(exc), "bad_request", 400)
        if not isinstance(data, dict):
            raise GuiError("JSON body must be an object", "bad_request", 400)
        return data

    def _default_lang(self):
        try:
            return self.server.service._ui_lang(None)
        except Exception:
            return resolve_ui_lang()

    # ------------------------------------------------------------------ verbs
    def do_GET(self):  # noqa: N802 - stdlib hook
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in STATIC_FILES:
            filename, ctype = STATIC_FILES[path]
            target = GUI_DIR / filename
            try:
                data = target.read_bytes()
            except OSError:
                self._send(404, "Not found: GUI asset missing. Reinstall the package.",
                           "text/plain; charset=utf-8")
                return
            self._send(200, data, ctype)
            return
        if path == "/api/health":
            self._json(200, {"ok": True, "service": "agent-passport-gui"})
            return
        if path == "/api/e2e_report":
            self._json(200, self.server.service.self_test_report or {"ok": False, "pending": True})
            return
        if path.startswith("/api/"):
            action = path[len("/api/"):].strip("/")
            method_name = GET_ACTIONS.get(action)
            if not method_name:
                self._json(404, {"ok": False, "error": "unknown endpoint: " + action,
                                 "code": "not_found"})
                return
            payload = self._query_payload()
            try:
                result = getattr(self.server.service, method_name)(payload)
                status = 200
            except GuiError as exc:
                status = exc.status
                result = self._error_json(exc)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                status = 500
                result = {"ok": False, "error": "Internal error: " + str(exc), "code": "internal"}
            self._json(status, result)
            return
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):  # noqa: N802 - stdlib hook
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            self._json(404, {"ok": False, "error": "Not found", "code": "not_found"})
            return
        action = path[len("/api/"):].strip("/")
        if action == "e2e_report":
            try:
                payload = self._body_payload()
                self._json(200, self.server.service.set_self_test_report(payload))
            except GuiError as exc:
                self._json(exc.status, self._error_json(exc))
            return
        method_name = POST_ACTIONS.get(action)
        if not method_name:
            self._json(404, {"ok": False, "error": "unknown endpoint: " + action,
                             "code": "not_found"})
            return
        try:
            payload = self._body_payload()
            if not payload.get("lang"):
                payload["lang"] = self._default_lang()
            result = getattr(self.server.service, method_name)(payload)
            status = 200
        except GuiError as exc:
            status = exc.status
            result = self._error_json(exc)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            status = 500
            result = {"ok": False, "error": "Internal error: " + str(exc), "code": "internal"}
        self._json(status, result)


def create_server(service=None, host="127.0.0.1", port=0, quiet=True):
    """Create (but do not start) a bound GUI server. Returns ``(server, service)``."""
    service = service or GuiService()
    server = GuiHTTPServer((host, int(port)), GuiHandler, service=service, quiet=quiet)
    return server, service


def serve_forever(service=None, host="127.0.0.1", port=0, quiet=True):
    server, service = create_server(service, host, port, quiet)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


def build_url(host, port, path="/"):
    return f"http://{host}:{port}{path}"


__all__ = ["GuiHTTPServer", "GuiHandler", "create_server", "serve_forever", "build_url",
           "mimetypes"]
