"""
The capture engine.

This runs mitmproxy's proxy core in-process, as a library, on a background
thread with its own asyncio event loop. mitmproxy handles the genuinely
hard and security-sensitive part: generating/managing the local CA,
terminating TLS, and re-encrypting to the real upstream server for
HTTP/1.1, HTTP/2, and WebSocket traffic.

Everything Warden-specific happens in the CaptureAddon below: every
completed request/response pair is persisted to SQLite and passed through
the plugin hooks.
"""
from __future__ import annotations

import asyncio
import logging
import threading
from typing import Optional

from mitmproxy import http
from mitmproxy.options import Options
from mitmproxy.tools.dump import DumpMaster

from .storage import Storage
from .plugins import PluginHost
from .scope import ScopeManager
from .match_replace import RuleEngine

log = logging.getLogger(__name__)


class CaptureAddon:
    """mitmproxy addon: the bridge between mitmproxy's flow objects and Warden."""

    def __init__(self, storage: Storage, plugins: PluginHost, scope: ScopeManager, rules: RuleEngine):
        self.storage = storage
        self.plugins = plugins
        self.scope = scope
        self.rules = rules

    def request(self, flow: http.HTTPFlow) -> None:
        # Runs before the request is forwarded upstream. Match & Replace
        # rules run first so plugins see the already-rewritten request.
        self.rules.apply_request(flow)
        self.plugins.on_request(flow)

    def response(self, flow: http.HTTPFlow) -> None:
        # Runs once the response has come back, before it's returned to
        # the client. Same ordering: rules, then plugins.
        self.rules.apply_response(flow)
        self.plugins.on_response(flow)

        if not self.scope.in_scope(flow.request.host):
            return

        req, resp = flow.request, flow.response
        duration_ms = None
        if resp.timestamp_end and req.timestamp_start:
            duration_ms = (resp.timestamp_end - req.timestamp_start) * 1000

        self.storage.save_flow(
            method=req.method,
            scheme=req.scheme,
            host=req.host,
            port=req.port,
            path=req.path,
            status_code=resp.status_code,
            request_headers=_headers_to_text(req.headers),
            request_body=req.content or b"",
            response_headers=_headers_to_text(resp.headers),
            response_body=resp.content or b"",
            duration_ms=duration_ms,
        )


def _headers_to_text(headers) -> str:
    return "\n".join(f"{k}: {v}" for k, v in headers.items())


class ProxyEngine:
    """Owns the mitmproxy DumpMaster and its background event loop."""

    def __init__(
        self,
        storage: Storage,
        plugins: PluginHost,
        scope: ScopeManager,
        rules: RuleEngine,
        listen_host: str = "127.0.0.1",
        listen_port: int = 8080,
    ):
        self.storage = storage
        self.plugins = plugins
        self.scope = scope
        self.rules = rules
        self.listen_host = listen_host
        self.listen_port = listen_port
        self._master: Optional[DumpMaster] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None

    def start_in_thread(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="warden-proxy")
        self._thread.start()

    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._amain())
        except Exception:
            log.exception("Proxy engine crashed")

    async def _amain(self) -> None:
        opts = Options(listen_host=self.listen_host, listen_port=self.listen_port)
        self._master = DumpMaster(opts, with_termlog=False, with_dumper=False)
        self._master.addons.add(CaptureAddon(self.storage, self.plugins, self.scope, self.rules))
        log.info("Proxy listening on %s:%d", self.listen_host, self.listen_port)
        await self._master.run()

    def stop(self) -> None:
        if self._master and self._loop:
            self._loop.call_soon_threadsafe(self._master.shutdown)
