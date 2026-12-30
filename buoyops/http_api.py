"""Real TCP HTTP transport using the standard library server."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlsplit

Dispatch = Callable[[str, str, dict, dict, bytes], tuple[int, dict, bytes]]


class BuoyHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _flatten_query(raw: str) -> dict[str, str]:
    parsed = parse_qs(raw, keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}


def create_server(host: str, port: int, dispatch: Dispatch) -> BuoyHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "BuoyOps/3.0"

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _handle(self, method: str) -> None:
            split = urlsplit(self.path)
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            headers = {key.lower(): value for key, value in self.headers.items()}
            try:
                status, response_headers, payload = dispatch(
                    method,
                    split.path,
                    _flatten_query(split.query),
                    headers,
                    body,
                )
            except Exception:
                status = 500
                response_headers = {"Content-Type": "application/json"}
                payload = json.dumps(
                    {"error": {"code": "internal_error", "message": "internal error"}}
                ).encode("utf-8")
            self.send_response(status)
            sent = set()
            for key, value in response_headers.items():
                self.send_header(key, str(value))
                sent.add(key.lower())
            if "content-length" not in sent:
                self.send_header("Content-Length", str(len(payload)))
            if "connection" not in sent:
                self.send_header("Connection", "close")
            self.end_headers()
            if method != "HEAD" and payload:
                self.wfile.write(payload)

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

        def do_PUT(self) -> None:
            self._handle("PUT")

        def do_DELETE(self) -> None:
            self._handle("DELETE")

        def do_OPTIONS(self) -> None:
            self._handle("OPTIONS")

        def do_HEAD(self) -> None:
            self._handle("HEAD")

    return BuoyHTTPServer((host, port), Handler)


def serve_forever(host: str, port: int, dispatch: Dispatch) -> None:
    server = create_server(host, port, dispatch)
    try:
        server.serve_forever()
    finally:
        server.server_close()


def http_probe(dispatch: Dispatch) -> dict:
    status, headers, payload = dispatch("GET", "/health", {}, {}, b"")
    return {"status": status, "content_type": headers.get("Content-Type"), "bytes": len(payload)}
