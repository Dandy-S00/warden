"""
Scope tab: turn scope enforcement on/off and manage include/exclude host
patterns. When enforcement is on, only in-scope traffic gets persisted
to the traffic list (out-of-scope requests still pass through the proxy
untouched — this only controls what Warden logs).
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ...core.scope import ScopeManager


class ScopeView(Gtk.Box):
    def __init__(self, scope: ScopeManager):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL, spacing=8,
            margin_top=10, margin_bottom=10, margin_start=10, margin_end=10,
        )
        self.scope = scope

        self.enforce_switch = Gtk.Switch(active=scope.config.enforce, halign=Gtk.Align.START)
        self.enforce_switch.connect("state-set", self._on_enforce_toggled)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.append(Gtk.Label(label="Enforce scope:"))
        row.append(self.enforce_switch)
        self.append(row)

        self.append(Gtk.Label(
            label="With scope off, everything is logged. With it on, a host must match "
                  "an include pattern (if any exist) and no exclude pattern.",
            xalign=0, wrap=True, css_classes=["dim-label", "caption"],
        ))

        add_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.pattern_entry = Gtk.Entry(placeholder_text="*.example.com", hexpand=True)
        self.include_check = Gtk.CheckButton(label="Include", active=True)
        add_btn = Gtk.Button(label="Add")
        add_btn.connect("clicked", self._on_add)
        add_row.append(self.pattern_entry)
        add_row.append(self.include_check)
        add_row.append(add_btn)
        self.append(add_row)

        self.rule_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(self.rule_list)
        self.append(scroller)

        self._reload()

    def _on_enforce_toggled(self, _switch, state: bool) -> bool:
        self.scope.set_enforce(state)
        return False  # let GTK update the switch visually

    def _on_add(self, _btn: Gtk.Button) -> None:
        pattern = self.pattern_entry.get_text().strip()
        if not pattern:
            return
        self.scope.add_rule(pattern, include=self.include_check.get_active())
        self.pattern_entry.set_text("")
        self._reload()

    def _reload(self) -> None:
        while child := self.rule_list.get_first_child():
            self.rule_list.remove(child)

        for i, rule in enumerate(self.scope.config.rules):
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, margin_top=2, margin_bottom=2)
            kind = "include" if rule.include else "exclude"
            row_box.append(Gtk.Label(label=f"[{kind}]", width_chars=9, xalign=0))
            row_box.append(Gtk.Label(label=rule.pattern, hexpand=True, xalign=0))
            remove_btn = Gtk.Button(icon_name="user-trash-symbolic")
            remove_btn.connect("clicked", lambda _b, idx=i: self._on_remove(idx))
            row_box.append(remove_btn)

            list_row = Gtk.ListBoxRow()
            list_row.set_child(row_box)
            self.rule_list.append(list_row)

    def _on_remove(self, index: int) -> None:
        self.scope.remove_rule(index)
        self._reload()
