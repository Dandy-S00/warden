"""
Main window: a header bar, and two tabs — Proxy (traffic list + detail
pane) and Repeater.
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from ..core.storage import Storage
from ..core.ollama_client import OllamaClient
from ..core.scope import ScopeManager
from ..core.match_replace import RuleEngine
from .widgets.traffic_list import TrafficList
from .widgets.request_view import RequestView
from .widgets.repeater import RepeaterView
from .widgets.ai_panel import AIPanel
from .widgets.scope_view import ScopeView
from .widgets.match_replace_view import MatchReplaceView
from .widgets.decoder_view import DecoderView


class MainWindow(Adw.ApplicationWindow):
    def __init__(
        self, application, storage: Storage, listen_port: int, ai_client: OllamaClient,
        scope: ScopeManager, rules: RuleEngine, **kwargs,
    ):
        super().__init__(application=application, title="Warden", default_width=1200, default_height=800, **kwargs)
        self.storage = storage

        toolbar_view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        toolbar_view.add_top_bar(header)

        self.view_stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.view_stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        proxy_status = Gtk.Label(label=f"Listening on 127.0.0.1:{listen_port}")
        header.pack_end(proxy_status)

        # --- Proxy tab: traffic list on the left, request/response on the right ---
        self.traffic_list = TrafficList(storage)
        self.request_view = RequestView(storage)
        self.traffic_list.connect("flow-selected", self._on_flow_selected)
        self.traffic_list.connect("send-to-repeater", self._on_send_to_repeater)
        self.traffic_list.connect("send-to-ai", self._on_send_to_ai)

        proxy_pane = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        proxy_pane.set_start_child(self.traffic_list)
        proxy_pane.set_end_child(self.request_view)
        proxy_pane.set_position(420)

        self.view_stack.add_titled_with_icon(proxy_pane, "proxy", "Proxy", "network-transmit-receive-symbolic")

        # --- Repeater tab ---
        self.repeater = RepeaterView(storage)
        self.view_stack.add_titled_with_icon(self.repeater, "repeater", "Repeater", "view-refresh-symbolic")

        # --- AI tab (local Ollama models: analyze + chat) ---
        self.ai_panel = AIPanel(storage, ai_client)
        self.view_stack.add_titled_with_icon(self.ai_panel, "ai", "AI", "starred-symbolic")

        # --- Scope tab ---
        self.scope_view = ScopeView(scope)
        self.view_stack.add_titled_with_icon(self.scope_view, "scope", "Scope", "find-location-symbolic")

        # --- Match & Replace tab ---
        self.match_replace_view = MatchReplaceView(rules)
        self.view_stack.add_titled_with_icon(self.match_replace_view, "match-replace", "Match & Replace", "edit-find-replace-symbolic")

        # --- Decoder tab ---
        self.decoder_view = DecoderView()
        self.view_stack.add_titled_with_icon(self.decoder_view, "decoder", "Decoder", "insert-text-symbolic")

        toolbar_view.set_content(self.view_stack)
        self.set_content(toolbar_view)

    def _on_flow_selected(self, _widget, flow_id: int) -> None:
        self.request_view.show_flow(flow_id)
        self.ai_panel.set_flow(flow_id)

    def _on_send_to_repeater(self, _widget, flow_id: int) -> None:
        self.repeater.load_flow(flow_id)
        self.view_stack.set_visible_child_name("repeater")

    def _on_send_to_ai(self, _widget, flow_id: int) -> None:
        self.view_stack.set_visible_child_name("ai")
        self.ai_panel.send_to_ai(flow_id)
