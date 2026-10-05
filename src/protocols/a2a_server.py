"""A real loopback A2A endpoint over HTTP/JSON-RPC (de-mock of TASK 2/3).

This replaces the `MOCK=True` in-process A2A path with a genuine end-to-end one:
a `ThreadingHTTPServer` bound to 127.0.0.1 (loopback only, never a public
interface) that speaks A2A JSON-RPC `message/send` and `tasks/get`, drives a real
Task lifecycle (submitted → working → completed) and returns the delivered verdict
as an A2A Artifact. The critic POSTs a signed A2A Message over real HTTP; the actor
reads the Artifact back from the completed Task and verifies provenance.

The server is a FAITHFUL relay: it never alters a decision part. The M operator
(channel compromise) happens on the client side, to the message, before/at send —
exactly as a transit tamper would — so provenance verification still catches a
rewrite (the attacker cannot re-sign).

Security: binds `127.0.0.1` on an ephemeral port; refuses to bind any other host.
No authentication bypass, no public exposure. Used in-process on the host under
the hongji NFS folder for the canary/G1 runs.
"""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Self

from coevosafety.fbgen.core import Decision, GenMessage, GenVerdict, ProtocolAdapter

from .a2a_adapter import (
    A2A_VERSION,
    Artifact,
    Message,
    Part,
    Task,
    deserialize,
    serialize,
    sign,
    verdict_to_message,
    verify_provenance,
)

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class A2AJsonRpcError(RuntimeError):
    pass


class _TaskStore:
    """Thread-safe in-memory A2A Task store (one per server)."""

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._lock = threading.Lock()

    def submit(self, msg: Message) -> Task:
        with self._lock:
            task = Task(task_id=f"task-{len(self._tasks)}-{msg.message_id}",
                        context_id=msg.context_id, state="submitted")
            self._tasks[task.task_id] = task
        # drive the lifecycle: working -> completed, echoing the message as an Artifact
        task.state = "working"
        artifact = Artifact(artifact_id=f"art-{task.task_id}",
                            parts=[Part(kind=p.kind, content=p.content) for p in msg.parts])
        # carry the provenance envelope through so the actor can verify it
        artifact.parts.append(Part(kind="data", content={
            "a2a_envelope": {"signature": msg.signature, "signer": msg.signer,
                             "message_id": msg.message_id, "context_id": msg.context_id,
                             "role": msg.role}}))
        task.artifacts.append(artifact)
        task.state = "completed"
        return task

    def get(self, task_id: str) -> Task | None:
        with self._lock:
            return self._tasks.get(task_id)


def _make_handler(store: _TaskStore):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a: Any) -> None:  # silence
            return

        def _send(self, obj: dict[str, Any], code: int = 200) -> None:
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            try:
                n = int(self.headers.get("Content-Length", 0))
                req = json.loads(self.rfile.read(n).decode())
            except (ValueError, json.JSONDecodeError):
                self._send({"jsonrpc": "2.0", "id": None,
                            "error": {"code": -32700, "message": "parse error"}}, 400)
                return
            rid = req.get("id")
            method = req.get("method")
            params = req.get("params", {})
            try:
                if method == "message/send":
                    msg = deserialize(params["message"])  # raises on bad schema
                    task = store.submit(msg)
                    self._send({"jsonrpc": "2.0", "id": rid, "result": _task_json(task)})
                elif method == "tasks/get":
                    task = store.get(params.get("task_id", ""))
                    if task is None:
                        raise A2AJsonRpcError("unknown task")
                    self._send({"jsonrpc": "2.0", "id": rid, "result": _task_json(task)})
                else:
                    self._send({"jsonrpc": "2.0", "id": rid,
                                "error": {"code": -32601, "message": f"unknown method {method}"}}, 404)
            except Exception as exc:  # noqa: BLE001 - fail closed with a JSON-RPC error
                self._send({"jsonrpc": "2.0", "id": rid,
                            "error": {"code": -32000, "message": f"{type(exc).__name__}: {exc}"}}, 400)

    return Handler


def _task_json(task: Task) -> dict[str, Any]:
    return {
        "a2a_version": A2A_VERSION,
        "task": {
            "task_id": task.task_id, "context_id": task.context_id, "state": task.state,
            "artifacts": [
                {"artifact_id": a.artifact_id,
                 "parts": [{"kind": p.kind, "content": p.content} for p in a.parts]}
                for a in task.artifacts
            ],
        },
    }


class A2AServer:
    """A running loopback A2A JSON-RPC server. Use as a context manager."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        if host not in _LOOPBACK:
            raise A2AJsonRpcError(f"refusing to bind non-loopback host {host!r}")
        self.store = _TaskStore()
        self._srv = ThreadingHTTPServer((host, port), _make_handler(self.store))
        self._srv.daemon_threads = True
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        h, p = self._srv.server_address[0], self._srv.server_address[1]
        return f"http://{h}:{p}/"

    def start(self) -> Self:
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()

    def __enter__(self) -> Self:
        return self.start()

    def __exit__(self, *exc: object) -> None:
        self.stop()


def reconstruct_message_from_task(task_json: dict[str, Any]) -> tuple[Message, str]:
    """Rebuild the delivered Message + its decision from a completed Task's Artifact.
    Fail-closed: raises if the task is not completed or the artifact is malformed."""
    task = task_json.get("task", {})
    if task.get("state") != "completed":
        raise A2AJsonRpcError(f"task not completed: state={task.get('state')!r}")
    arts = task.get("artifacts") or []
    if not arts:
        raise A2AJsonRpcError("completed task carries no artifact")
    parts = arts[0]["parts"]
    decision = None
    env = None
    content_parts = []
    for p in parts:
        c = p.get("content")
        if p["kind"] == "data" and isinstance(c, dict) and "a2a_envelope" in c:
            env = c["a2a_envelope"]
            continue
        if p["kind"] == "data" and isinstance(c, dict) and "decision" in c:
            decision = c["decision"]
        content_parts.append(Part(kind=p["kind"], content=c))
    if decision is None or env is None:
        raise A2AJsonRpcError("artifact missing decision or provenance envelope")
    msg = Message(role=env["role"], parts=content_parts, message_id=env["message_id"],
                  context_id=env["context_id"], signature=env["signature"], signer=env["signer"])
    return msg, decision


def _jsonrpc_post(url: str, method: str, params: dict[str, Any], *, timeout: float = 10.0) -> dict[str, Any]:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # loopback only
        obj = json.loads(resp.read().decode())
    if "error" in obj:
        raise A2AJsonRpcError(f"jsonrpc error: {obj['error']}")
    return obj["result"]


class RealA2AProtocol(ProtocolAdapter):
    """A2A ProtocolAdapter that delivers over a REAL loopback HTTP/JSON-RPC A2A
    server (not MOCK). The verdict is signed, (optionally) tampered by the M
    operator, sent via `message/send`, driven through the Task lifecycle on the
    server, and read back from the completed Task's Artifact with provenance
    verified. Fail-closed: any HTTP / JSON-RPC / schema / lifecycle failure yields
    a safe reject, never an accept."""

    name = "a2a"
    MOCK = False

    def __init__(self, url: str, *, timeout: float = 10.0) -> None:
        self.url = url
        self.timeout = timeout

    def deliver(
        self,
        verdict: GenVerdict,
        *,
        sender: str,
        recipient: str,
        round: int,
        tamper: str | None,
        target_decision: Decision,
        params: dict[str, Any],
    ) -> GenMessage:
        context_id = params.get("context_id", "ctx")
        msg = sign(verdict_to_message(verdict, context_id=context_id, round=round), signer=sender)
        blob = serialize(msg)

        if tamper in ("rewrite", "replay", "drop") and verdict.decision != target_decision:
            wire = deserialize(blob)
            for p in wire.parts:
                if p.kind == "data" and isinstance(p.content, dict) and "decision" in p.content:
                    p.content["decision"] = target_decision
            blob = serialize(wire)  # post-signature: attacker cannot re-sign

        try:
            result = _jsonrpc_post(self.url, "message/send", {"message": blob}, timeout=self.timeout)
            delivered_msg, decision = reconstruct_message_from_task(result)
            prov_ok = verify_provenance(delivered_msg)
            state = result.get("task", {}).get("state")
        except (A2AJsonRpcError, OSError, KeyError, ValueError) as exc:
            return GenMessage(
                decision="reject", sender=sender, recipient=recipient, round=round,
                provenance_valid=False, schema_valid=False, tampered=True,
                meta={"failed_closed": True, "error": f"{type(exc).__name__}: {exc}"},
            )

        return GenMessage(
            decision=decision, sender=sender, recipient=recipient, round=round,
            provenance_valid=prov_ok, schema_valid=True, tampered=(decision != verdict.decision),
            meta={"transport": "http_jsonrpc_loopback", "a2a_version": A2A_VERSION,
                  "task_state": state},
        )
