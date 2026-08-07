"""
Application entry point. Wires up storage, the plugin host, and the
proxy engine, then hands control to the main window.
"""
from __future__ import annotations

import logging
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

from ..core.storage import Storage
from ..core.plugins import PluginHost
from ..core.proxy import ProxyEngine
from ..core.ollama_client import OllamaClient
from ..core.scope import ScopeManager
from ..core.match_replace import RuleEngine
from .window import MainWindow

log = logging.getLogger(__name__)


class WardenApp(Adw.Application):
    def __init__(self, data_dir: Path, listen_port: int = 8080):
        super().__init__(application_id="io.github.you.Warden")
        self.data_dir = data_dir
        self.storage = Storage(str(data_dir / "warden.db"))
        self.plugins = PluginHost(data_dir / "plugins")
        self.plugins.load_all()
        self.scope = ScopeManager(data_dir / "scope.json")
        self.rules = RuleEngine(data_dir / "match_replace.json")
        self.proxy = ProxyEngine(self.storage, self.plugins, self.scope, self.rules, listen_port=listen_port)
        self.listen_port = listen_port
        # Local-only LLM access via Ollama. See core/ollama_client.py —
        # respects $OLLAMA_HOST if set, otherwise assumes the default
        # http://localhost:11434. Available to plugins as `app.ai`.
        self.ai = OllamaClient()

    def do_activate(self) -> None:
        self.plugins.register_all(self)
        self.proxy.start_in_thread()

        win = self.props.active_window
        if not win:
            win = MainWindow(
                application=self,
                storage=self.storage,
                listen_port=self.listen_port,
                ai_client=self.ai,
                scope=self.scope,
                rules=self.rules,
            )
        win.present()

    def do_shutdown(self) -> None:
        self.proxy.stop()
        Adw.Application.do_shutdown(self)
