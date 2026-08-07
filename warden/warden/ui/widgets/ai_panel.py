"""
AI panel: local-LLM (Ollama) integration, in two modes:

  - Analyze: send the currently selected flow's request/response to a
    local model and ask it to flag concrete issues.
  - Chat: freeform conversation, optionally with the selected flow
    attached as context.

Requires `ollama serve` running locally with at least one model pulled
(e.g. `ollama pull llama3.1`).
"""
from __future__ import annotations

import threading
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from ...core.ollama_client import OllamaClient, OllamaError
from ...core.storage import Storage

ANALYZE_SYSTEM_PROMPT = (
    "You are a web security auditing assistant reviewing captured HTTP "
    "traffic. Given a request and response, point out concrete security "
    "issues (missing headers, injection risk, auth/session problems, "
    "sensitive data exposure, etc) and suggest specific follow-up tests. "
    "Be concise and specific to what's actually in front of you."
)

CHAT_SYSTEM_PROMPT = (
    "You are a web security auditing assistant embedded in a desktop "
    "proxy tool called Warden. Help the user understand captured HTTP "
    "traffic and plan tests. Be concise."
)


def _decode(data: bytes, limit: int = 4000) -> str:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return f"<{len(data)} bytes of binary data>"
    return text[:limit] + ("…[truncated]" if len(text) > limit else "")


class AIPanel(Gtk.Box):
    def __init__(self, storage: Storage, ai_client: OllamaClient):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL, spacing=6,
            margin_top=6, margin_bottom=6, margin_start=6, margin_end=6,
        )
        self.storage = storage
        self.ai = ai_client
        self.current_flow_id: Optional[int] = None
        self.chat_history: list[dict] = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}]

        model_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.model_dropdown = Gtk.DropDown.new_from_strings(["(loading…)"])
        refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Refresh model list")
        refresh_btn.connect("clicked", lambda _b: self._refresh_models())
        model_row.append(Gtk.Label(label="Model:"))
        model_row.append(self.model_dropdown)
        model_row.append(refresh_btn)
        self.append(model_row)

        self.status_label = Gtk.Label(xalign=0, css_classes=["dim-label", "caption"])
        self.append(self.status_label)

        sub_stack = Adw.ViewStack(vexpand=True)
        sub_switcher = Adw.ViewSwitcher(stack=sub_stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        self.append(sub_switcher)
        self.append(sub_stack)

        sub_stack.add_titled(self._build_analyze_page(), "analyze", "Analyze")
        sub_stack.add_titled(self._build_chat_page(), "chat", "Chat")

        self._refresh_models()

    # --- model list ---

    def _refresh_models(self) -> None:
        def worker():
            try:
                models = self.ai.list_models()
                error = None
            except OllamaError as e:
                models, error = [], str(e)
            GLib.idle_add(self._on_models_loaded, models, error)

        threading.Thread(target=worker, daemon=True).start()

    def _on_models_loaded(self, models: list[str], error: Optional[str]) -> None:
        if error:
            self.status_label.set_text(error)
            model_list = Gtk.StringList.new(["(none — is `ollama serve` running?)"])
        elif not models:
            self.status_label.set_text("No local models found. Run: ollama pull llama3.1")
            model_list = Gtk.StringList.new(["(no models pulled)"])
        else:
            self.status_label.set_text("")
            model_list = Gtk.StringList.new(models)
        self.model_dropdown.set_model(model_list)

    def _selected_model(self) -> Optional[str]:
        item = self.model_dropdown.get_selected_item()
        if item is None:
            return None
        name = item.get_string()
        return None if name.startswith("(") else name

    # --- Analyze page ---

    def _build_analyze_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self.analyze_context_label = Gtk.Label(
            label="Select a request in the Proxy tab, then click Analyze.",
            xalign=0, wrap=True, css_classes=["dim-label"],
        )
        box.append(self.analyze_context_label)

        analyze_btn = Gtk.Button(label="Analyze selected request")
        analyze_btn.connect("clicked", self._on_analyze_clicked)
        box.append(analyze_btn)

        self.analyze_buf = Gtk.TextBuffer()
        analyze_view = Gtk.TextView(buffer=self.analyze_buf, editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(analyze_view)
        box.append(scroller)
        return box

    def set_flow(self, flow_id: int) -> None:
        """Called from the main window whenever the traffic list selection changes."""
        self.current_flow_id = flow_id
        row = self.storage.get(flow_id)
        if row:
            self.analyze_context_label.set_text(
                f"Selected: {row['method']} {row['scheme']}://{row['host']}{row['path']} "
                f"({row['status_code']})"
            )

    def send_to_ai(self, flow_id: int) -> None:
        """'Send to AI' context-menu action: load the flow and kick off
        analysis immediately, rather than making the user click twice."""
        self.set_flow(flow_id)
        self._on_analyze_clicked(None)

    def _on_analyze_clicked(self, _btn: Gtk.Button) -> None:
        if self.current_flow_id is None:
            self.analyze_buf.set_text("No request selected — pick one in the Proxy tab first.")
            return
        model = self._selected_model()
        if model is None:
            self.analyze_buf.set_text("No model selected. Pull one with: ollama pull llama3.1")
            return

        row = self.storage.get(self.current_flow_id)
        prompt = (
            f"Request:\n{row['method']} {row['path']} {row['scheme']}://{row['host']}:{row['port']}\n"
            f"{row['request_headers']}\n\n{_decode(row['request_body'] or b'')}\n\n"
            f"Response:\nStatus {row['status_code']}\n{row['response_headers']}\n\n"
            f"{_decode(row['response_body'] or b'')}"
        )
        messages = [
            {"role": "system", "content": ANALYZE_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        self.analyze_buf.set_text("Analyzing…")

        def worker():
            try:
                text = self.ai.chat(model, messages)
            except OllamaError as e:
                text = str(e)
            GLib.idle_add(self.analyze_buf.set_text, text)

        threading.Thread(target=worker, daemon=True).start()

    # --- Chat page ---

    def _build_chat_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self.chat_buf = Gtk.TextBuffer()
        chat_view = Gtk.TextView(buffer=self.chat_buf, editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(chat_view)
        box.append(scroller)

        self.include_flow_check = Gtk.CheckButton(label="Include selected request as context")
        box.append(self.include_flow_check)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.chat_entry = Gtk.Entry(placeholder_text="Ask about the traffic…", hexpand=True)
        self.chat_entry.connect("activate", self._on_chat_send)
        send_btn = Gtk.Button(label="Send")
        send_btn.connect("clicked", self._on_chat_send)
        input_row.append(self.chat_entry)
        input_row.append(send_btn)
        box.append(input_row)
        return box

    def _append_chat(self, text: str) -> None:
        end = self.chat_buf.get_end_iter()
        self.chat_buf.insert(end, text)

    def _on_chat_send(self, _widget) -> None:
        text = self.chat_entry.get_text().strip()
        if not text:
            return
        model = self._selected_model()
        if model is None:
            self._append_chat("\n[No model selected — pull one with: ollama pull llama3.1]\n")
            return

        user_content = text
        if self.include_flow_check.get_active() and self.current_flow_id is not None:
            row = self.storage.get(self.current_flow_id)
            if row:
                user_content += (
                    f"\n\n[Context — selected request]\n"
                    f"{row['method']} {row['path']} {row['scheme']}://{row['host']}\n"
                    f"Status: {row['status_code']}\n"
                    f"{_decode(row['response_body'] or b'', limit=1500)}"
                )

        self.chat_history.append({"role": "user", "content": user_content})
        self._append_chat(f"\nYou: {text}\n")
        self.chat_entry.set_text("")
        self._append_chat("Assistant: ")

        def on_chunk(piece: str) -> None:
            GLib.idle_add(self._append_chat, piece)

        def worker():
            try:
                full = self.ai.chat(model, self.chat_history, stream_callback=on_chunk)
                self.chat_history.append({"role": "assistant", "content": full})
            except OllamaError as e:
                GLib.idle_add(self._append_chat, f"\n[{e}]\n")
            GLib.idle_add(self._append_chat, "\n")

        threading.Thread(target=worker, daemon=True).start()
