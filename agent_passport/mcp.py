"""Minimal stdio MCP server exposing a passport to agents (stdlib only).

Protocol: newline-delimited JSON-RPC 2.0 (MCP stdio transport).
Implements initialize, ping, tools/list and tools/call.
"""
import json
import sys
from pathlib import Path

from . import __version__
from .doctor import run_doctor
from .exporter import TARGETS, render_export
from .i18n import t
from .quiz import (answers_from_payload, grade_ordered, make_quiz, quiz_id)
from .quota import recommend_agent
from .store import load_passport_file

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {"name": "passport_get",
     "description": "Read the current Agent Passport JSON.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "passport_validate",
     "description": "Validate the passport and report errors, warnings and privacy findings.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "passport_export",
     "description": "Render a handoff prompt pack (CLAUDE.md, AGENTS.md, Cursor, Windsurf, GEMINI.md, ...).",
     "inputSchema": {"type": "object", "properties": {
         "target": {"type": "string", "enum": list(TARGETS)},
         "language": {"type": "string"}}, "additionalProperties": False}},
    {"name": "passport_quiz",
     "description": "Create an acceptance quiz for a receiving agent.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "passport_grade",
     "description": "Grade quiz answers ({question_id: answer}) against the current passport.",
     "inputSchema": {"type": "object", "properties": {
         "answers": {"type": ["object", "array"]}}, "required": ["answers"],
         "additionalProperties": False}},
    {"name": "passport_quota",
     "description": "Recommend which AI agent has the best remaining quota for a task.",
     "inputSchema": {"type": "object", "properties": {
         "task": {"type": "string"}}, "additionalProperties": False}},
]


def _load(path):
    data, err = load_passport_file(path, "en")
    if err:
        raise RuntimeError(err)
    return data


def call_tool(path, name, arguments):
    arguments = arguments or {}
    if name == "passport_get":
        return _load(path)
    if name == "passport_validate":
        return run_doctor(_load(path), "en")
    if name == "passport_export":
        target = arguments.get("target", "generic")
        if target not in TARGETS:
            raise RuntimeError(f"unknown target: {target}")
        return {"target": target,
                "content": render_export(_load(path), target, arguments.get("language"))}
    if name == "passport_quiz":
        data = _load(path)
        lang = arguments.get("language") or (data.get("owner") or {}).get("language") or "en"
        questions = make_quiz(data, lang)
        return {"quiz_id": quiz_id(data, lang, questions), "language": lang,
                "instructions": t(lang, "verify.instructions"),
                "questions": [{k: q[k] for k in ("id", "type", "question")} for q in questions]}
    if name == "passport_grade":
        data = _load(path)
        lang = arguments.get("language") or (data.get("owner") or {}).get("language") or "en"
        questions = make_quiz(data, lang)
        answer_map = answers_from_payload({"answers": arguments.get("answers", {})}, questions)
        return grade_ordered(questions, answer_map, float(arguments.get("min_ratio", 0.5)))
    if name == "passport_quota":
        return recommend_agent(_load(path), arguments.get("task", ""))
    raise RuntimeError(f"unknown tool: {name}")


def handle_message(message, path):
    """Return a JSON-RPC response dict, or None for notifications."""
    if not isinstance(message, dict):
        return {"jsonrpc": "2.0", "id": None,
                "error": {"code": -32600, "message": "Invalid Request"}}
    method = message.get("method")
    msg_id = message.get("id")
    if msg_id is None and method != "initialize":
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "agent-passport", "version": __version__}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name", "")
        try:
            result = call_tool(path, name, params.get("arguments") or {})
            text = json.dumps(result, ensure_ascii=False, indent=2)
            return {"jsonrpc": "2.0", "id": msg_id, "result": {
                "content": [{"type": "text", "text": text}], "isError": False}}
        except Exception as exc:  # noqa: BLE001 - tool errors become MCP error content
            return {"jsonrpc": "2.0", "id": msg_id, "result": {
                "content": [{"type": "text", "text": str(exc)}], "isError": True}}
    return {"jsonrpc": "2.0", "id": msg_id,
            "error": {"code": -32601, "message": "Method not found"}}


def serve(path, stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for stream in (stdin, stdout):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": "Parse error"}}
        else:
            response = handle_message(message, path)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()
