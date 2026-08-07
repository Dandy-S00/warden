"""
Plugin system.

A plugin is a plain .py file dropped into ~/.local/share/warden/plugins/.
It can define any of these top-level functions:

    def on_request(flow):
        '''Called for every outgoing request, before it's forwarded.
        `flow` is a mitmproxy HTTPFlow — mutate flow.request in place
        to rewrite it (headers, body, etc).'''

    def on_response(flow):
        '''Called once the response comes back, before it's returned
        to the client. Mutate flow.response in place to rewrite it.'''

    def register(app):
        '''Called once at startup with the running WardenApp instance,
        for plugins that need setup (e.g. registering a UI action).'''

Plugins run in-process with full Python access — no sandboxing, no
versioned SDK. That's the right trade-off for a single-user desktop tool
where you trust your own scripts; if this ever needs to run untrusted
plugins, the hook model here can stay but the execution needs to move
into a subprocess/sandbox.
"""
from __future__ import annotations

import importlib.util
import logging
from pathlib import Path

log = logging.getLogger(__name__)


class PluginHost:
    def __init__(self, plugin_dir: Path):
        self.plugin_dir = plugin_dir
        self.plugins: list = []

    def load_all(self) -> None:
        if not self.plugin_dir.exists():
            return
        for path in sorted(self.plugin_dir.glob("*.py")):
            self._load_one(path)
        log.info("Loaded %d plugin(s) from %s", len(self.plugins), self.plugin_dir)

    def _load_one(self, path: Path) -> None:
        try:
            spec = importlib.util.spec_from_file_location(path.stem, path)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            self.plugins.append(module)
            log.info("Loaded plugin: %s", path.name)
        except Exception:
            log.exception("Failed to load plugin %s", path.name)

    def register_all(self, app) -> None:
        for p in self.plugins:
            fn = getattr(p, "register", None)
            if fn:
                try:
                    fn(app)
                except Exception:
                    log.exception("Plugin %s.register failed", p.__name__)

    def on_request(self, flow) -> None:
        for p in self.plugins:
            fn = getattr(p, "on_request", None)
            if fn:
                try:
                    fn(flow)
                except Exception:
                    log.exception("Plugin %s.on_request failed", p.__name__)

    def on_response(self, flow) -> None:
        for p in self.plugins:
            fn = getattr(p, "on_response", None)
            if fn:
                try:
                    fn(flow)
                except Exception:
                    log.exception("Plugin %s.on_response failed", p.__name__)
