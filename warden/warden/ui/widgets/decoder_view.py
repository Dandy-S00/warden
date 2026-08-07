"""
Decoder tab: paste text in, pick an operation, see the transformed
output. Same role as Burp's Decoder / Caido's Convert.
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ...core.decoder import OPERATIONS, DecoderError, run


class DecoderView(Gtk.Box):
    def __init__(self):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL, spacing=8,
            margin_top=10, margin_bottom=10, margin_start=10, margin_end=10,
        )

        self.input_buf = Gtk.TextBuffer()
        input_view = Gtk.TextView(buffer=self.input_buf, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        input_scroller = Gtk.ScrolledWindow(vexpand=True)
        input_scroller.set_child(input_view)
        self.append(Gtk.Label(label="Input", xalign=0, css_classes=["heading"]))
        self.append(input_scroller)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.op_dropdown = Gtk.DropDown.new_from_strings(OPERATIONS)
        run_btn = Gtk.Button(label="Run")
        run_btn.connect("clicked", self._on_run)
        controls.append(self.op_dropdown)
        controls.append(run_btn)
        self.append(controls)

        self.output_buf = Gtk.TextBuffer()
        output_view = Gtk.TextView(buffer=self.output_buf, editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        output_scroller = Gtk.ScrolledWindow(vexpand=True)
        output_scroller.set_child(output_view)
        self.append(Gtk.Label(label="Output", xalign=0, css_classes=["heading"]))
        self.append(output_scroller)

    def _on_run(self, _btn: Gtk.Button) -> None:
        start, end = self.input_buf.get_bounds()
        text = self.input_buf.get_text(start, end, False)
        operation = OPERATIONS[self.op_dropdown.get_selected()]
        try:
            result = run(operation, text)
        except DecoderError as e:
            result = str(e)
        self.output_buf.set_text(result)
