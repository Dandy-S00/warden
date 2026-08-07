"""
Repeater tab: an editable raw request on one side, a "Send" button, and
the raw response on the other. Runs the actual socket I/O on a background
thread so the UI doesn't freeze on slow/unresponsive servers.
"""
from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ...core.repeater import send_raw
from ...core.storage import Storage


class RepeaterView(Gtk.Box):
    def __init__(self, storage: Storage):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        self.storage = storage

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.host_entry = Gtk.Entry(placeholder_text="host")
        self.port_entry = Gtk.Entry(placeholder_text="port", text="443", width_chars=6)
        self.tls_check = Gtk.CheckButton(label="TLS", active=True)
        send_btn = Gtk.Button(label="Send")
        send_btn.connect("clicked", self._on_send)

        controls.append(Gtk.Label(label="Host:"))
        controls.append(self.host_entry)
        controls.append(Gtk.Label(label="Port:"))
        controls.append(self.port_entry)
        controls.append(self.tls_check)
        controls.append(send_btn)
        self.append(controls)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, vexpand=True)

        self.request_buf = Gtk.TextBuffer()
        self.request_buf.set_text(
            "GET / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n"
        )
        req_view = Gtk.TextView(buffer=self.request_buf, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        req_scroller = Gtk.ScrolledWindow()
        req_scroller.set_child(req_view)
        paned.set_start_child(req_scroller)

        self.response_buf = Gtk.TextBuffer()
        resp_view = Gtk.TextView(buffer=self.response_buf, editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        resp_scroller = Gtk.ScrolledWindow()
        resp_scroller.set_child(resp_view)
        paned.set_end_child(resp_scroller)

        paned.set_position(400)
        self.append(paned)

    def load_flow(self, flow_id: int) -> None:
        """Pre-fill the Repeater from a captured flow (e.g. via a
        'Send to Repeater' action in the traffic list — wire that up in
        window.py once you add a context menu)."""
        row = self.storage.get(flow_id)
        if row is None:
            return
        self.host_entry.set_text(row["host"])
        self.port_entry.set_text(str(row["port"]))
        self.tls_check.set_active(row["scheme"] == "https")
        raw = (
            f"{row['method']} {row['path']} HTTP/1.1\r\n"
            f"{row['request_headers']}\r\n\r\n"
        )
        self.request_buf.set_text(raw)

    def _on_send(self, _btn: Gtk.Button) -> None:
        host = self.host_entry.get_text().strip()
        try:
            port = int(self.port_entry.get_text().strip())
        except ValueError:
            self.response_buf.set_text("Invalid port.")
            return
        use_tls = self.tls_check.get_active()

        start, end = self.request_buf.get_bounds()
        raw_text = self.request_buf.get_text(start, end, False)
        raw_bytes = raw_text.encode().replace(b"\n", b"\r\n").replace(b"\r\r\n", b"\r\n")

        self.response_buf.set_text("Sending…")

        def worker():
            try:
                result = send_raw(host, port, raw_bytes, use_tls)
                text = result.raw_response.decode("utf-8", errors="replace")
                text += f"\n\n[{result.elapsed_ms:.0f} ms]"
            except Exception as e:  # noqa: BLE001 - surfacing any network error to the UI
                text = f"Request failed: {e}"
            GLib.idle_add(self.response_buf.set_text, text)

        threading.Thread(target=worker, daemon=True).start()
