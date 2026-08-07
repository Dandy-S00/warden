"""
Detail pane: shows the raw request and response for whichever flow is
selected in the traffic list, in two stacked, read-only text views.
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ...core.storage import Storage


def _decode_body(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return f"<{len(data)} bytes of binary data>"


class RequestView(Gtk.Paned):
    def __init__(self, storage: Storage):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, vexpand=True, hexpand=True)
        self.storage = storage

        self.request_buf = Gtk.TextBuffer()
        self.response_buf = Gtk.TextBuffer()

        self.set_start_child(self._make_pane("Request", self.request_buf))
        self.set_end_child(self._make_pane("Response", self.response_buf))
        self.set_position(300)

    def _make_pane(self, title: str, buf: Gtk.TextBuffer) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(Gtk.Label(label=title, xalign=0, css_classes=["heading"], margin_start=6, margin_top=4))
        view = Gtk.TextView(buffer=buf, editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(view)
        box.append(scroller)
        return box

    def show_flow(self, flow_id: int) -> None:
        row = self.storage.get(flow_id)
        if row is None:
            return

        req_text = (
            f"{row['method']} {row['path']} ({row['scheme']}://{row['host']}:{row['port']})\n\n"
            f"{row['request_headers']}\n\n"
            f"{_decode_body(row['request_body'] or b'')}"
        )
        resp_text = (
            f"Status: {row['status_code']}\n\n"
            f"{row['response_headers']}\n\n"
            f"{_decode_body(row['response_body'] or b'')}"
        )
        self.request_buf.set_text(req_text)
        self.response_buf.set_text(resp_text)
