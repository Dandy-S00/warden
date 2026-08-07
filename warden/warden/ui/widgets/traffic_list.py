"""
The traffic list: a filter entry above a scrollable list of captured
flows. Polls storage on a timer rather than getting a push from the
proxy thread — simple, and plenty fast enough for a desktop tool where
new rows arrive a handful of times a second at most.
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GObject, Gtk, GLib  # noqa: E402

from ...core.query import compile_query, QueryError
from ...core.storage import Storage

POLL_INTERVAL_MS = 750


class FlowRow(GObject.Object):
    """Lightweight GObject wrapper so a sqlite3.Row can live in a Gio.ListStore."""

    def __init__(self, row):
        super().__init__()
        self.id = row["id"]
        self.method = row["method"]
        self.host = row["host"]
        self.path = row["path"]
        self.status_code = row["status_code"]
        self.duration_ms = row["duration_ms"]

    @property
    def display_status(self) -> str:
        return str(self.status_code) if self.status_code is not None else "—"

    @property
    def display_duration(self) -> str:
        return f"{self.duration_ms:.0f} ms" if self.duration_ms else "—"


class TrafficList(Gtk.Box):
    __gsignals__ = {
        "flow-selected": (GObject.SignalFlags.RUN_FIRST, None, (int,)),
        "send-to-repeater": (GObject.SignalFlags.RUN_FIRST, None, (int,)),
        "send-to-ai": (GObject.SignalFlags.RUN_FIRST, None, (int,)),
    }

    def __init__(self, storage: Storage):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.storage = storage
        self._last_seen_id = 0
        self._where_sql = "1=1"
        self._params: tuple = ()

        self.filter_entry = Gtk.SearchEntry(
            placeholder_text='host contains "example.com" and status == 200'
        )
        self.filter_entry.connect("search-changed", self._on_filter_changed)
        self.append(self.filter_entry)

        self.status_label = Gtk.Label(xalign=0, css_classes=["dim-label", "caption"])
        self.append(self.status_label)

        self.list_store = Gtk.ListStore  # placeholder, replaced below
        self.model = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.model.connect("row-selected", self._on_row_selected)

        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(self.model)
        self.append(scroller)

        self._rows: dict[int, Gtk.ListBoxRow] = {}
        GLib.timeout_add(POLL_INTERVAL_MS, self._refresh)
        self._refresh()

    def _on_filter_changed(self, entry: Gtk.SearchEntry) -> None:
        text = entry.get_text()
        try:
            self._where_sql, self._params = compile_query(text)
            self.status_label.set_text("")
        except QueryError as e:
            self.status_label.set_text(str(e))
            return
        self._reload_all()

    def _reload_all(self) -> None:
        while child := self.model.get_first_child():
            self.model.remove(child)
        self._rows.clear()
        self._last_seen_id = 0
        self._refresh()

    def _refresh(self) -> bool:
        rows = self.storage.query(self._where_sql, self._params)
        for row in reversed(rows):  # oldest of the batch first
            if row["id"] <= self._last_seen_id:
                continue
            self._add_row(row)
            self._last_seen_id = max(self._last_seen_id, row["id"])
        return True  # keep the GLib timeout running

    def _add_row(self, row) -> None:
        flow = FlowRow(row)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, margin_top=4, margin_bottom=4, margin_start=6, margin_end=6)
        box.append(Gtk.Label(label=flow.method, width_chars=6, xalign=0))
        box.append(Gtk.Label(label=flow.display_status, width_chars=4, xalign=0))
        host_path = Gtk.Label(label=f"{flow.host}{flow.path}", xalign=0, hexpand=True, ellipsize=3)
        box.append(host_path)
        box.append(Gtk.Label(label=flow.display_duration, xalign=1, css_classes=["dim-label"]))

        list_row = Gtk.ListBoxRow()
        list_row.set_child(box)
        list_row.flow_id = flow.id  # type: ignore[attr-defined]

        right_click = Gtk.GestureClick(button=3)
        right_click.connect("pressed", self._on_row_right_click, list_row)
        list_row.add_controller(right_click)

        self.model.prepend(list_row)
        self._rows[flow.id] = list_row

    def _on_row_right_click(self, gesture: Gtk.GestureClick, _n_press: int, x: float, y: float, list_row: Gtk.ListBoxRow) -> None:
        flow_id = list_row.flow_id  # type: ignore[attr-defined]

        menu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        popover = Gtk.Popover()
        popover.set_parent(list_row)
        popover.set_pointing_to(Gdk.Rectangle(int(x), int(y), 1, 1))

        def make_item(label: str, signal: str):
            btn = Gtk.Button(label=label, has_frame=False)
            btn.connect("clicked", lambda _b: (self.emit(signal, flow_id), popover.popdown()))
            return btn

        menu_box.append(make_item("Send to Repeater", "send-to-repeater"))
        menu_box.append(make_item("Send to AI", "send-to-ai"))
        popover.set_child(menu_box)
        popover.connect("closed", lambda p: p.unparent())
        popover.popup()

    def _on_row_selected(self, listbox: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if row is not None:
            self.emit("flow-selected", row.flow_id)  # type: ignore[attr-defined]
