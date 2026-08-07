"""
Request replay ("Repeater").

Sends a raw, user-editable HTTP request directly over a socket to the
target host/port, bypassing the proxy entirely. This is deliberately
low-level: the user edits the exact bytes that go on the wire, which is
what you want when probing how a server handles malformed or unusual
requests.
"""
from __future__ import annotations

import socket
import ssl
import time
from dataclasses import dataclass


@dataclass
class ReplayResult:
    raw_response: bytes
    elapsed_ms: float


def send_raw(
    host: str,
    port: int,
    raw_request: bytes,
    use_tls: bool,
    timeout: float = 15.0,
) -> ReplayResult:
    """Send `raw_request` bytes as-is and return everything read back.

    Note: TLS verification is disabled here on purpose — this is a
    security testing tool aimed at servers you're auditing, which often
    present self-signed or otherwise "invalid" certs. Never reuse this
    helper for anything that needs real certificate validation.
    """
    start = time.monotonic()
    sock = socket.create_connection((host, port), timeout=timeout)
    try:
        if use_tls:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            sock = ctx.wrap_socket(sock, server_hostname=host)

        sock.sendall(raw_request)

        chunks = []
        sock.settimeout(timeout)
        try:
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
        except socket.timeout:
            # Server didn't close the connection (e.g. keep-alive) — treat
            # whatever we've read so far as the response.
            pass

        elapsed_ms = (time.monotonic() - start) * 1000
        return ReplayResult(raw_response=b"".join(chunks), elapsed_ms=elapsed_ms)
    finally:
        sock.close()


def build_raw_request(method: str, path: str, host: str, headers: dict[str, str], body: bytes) -> bytes:
    """Convenience: assemble raw request bytes from structured pieces,
    so the Repeater UI can pre-fill an editable text box from a captured
    flow instead of starting from a blank one.
    """
    lines = [f"{method} {path} HTTP/1.1"]
    headers = {**headers}
    headers.setdefault("Host", host)
    headers["Content-Length"] = str(len(body))
    for k, v in headers.items():
        lines.append(f"{k}: {v}")
    head = "\r\n".join(lines).encode() + b"\r\n\r\n"
    return head + body
