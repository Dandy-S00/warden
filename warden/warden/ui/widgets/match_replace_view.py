"""
Match & Replace tab: manage live rewrite rules (direction, field, regex
pattern, replacement). Rules are applied by RuleEngine inside the actual
proxy path — see core/proxy.py.
"""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ...core.match_replace import Rule, RuleEngine

DIRECTIONS = ["request", "response"]
FIELDS = ["url", "header", "body"]


class MatchReplaceView(Gtk.Box):
    def __init__(self, rules: RuleEngine):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL, spacing=8,
            margin_top=10, margin_bottom=10, margin_start=10, margin_end=10,
        )
        self.rules = rules

        self.append(Gtk.Label(
            label="Rewrite matching requests/responses as they pass through the proxy.",
            xalign=0, css_classes=["dim-label", "caption"],
        ))

        form = Gtk.Grid(row_spacing=6, column_spacing=6)
        self.direction_dropdown = Gtk.DropDown.new_from_strings(DIRECTIONS)
        self.field_dropdown = Gtk.DropDown.new_from_strings(FIELDS)
        self.header_entry = Gtk.Entry(placeholder_text="Header name (if field = header)")
        self.pattern_entry = Gtk.Entry(placeholder_text="regex pattern")
        self.replacement_entry = Gtk.Entry(placeholder_text="replacement")
        self.label_entry = Gtk.Entry(placeholder_text="label (optional)")

        form.attach(Gtk.Label(label="Direction:"), 0, 0, 1, 1)
        form.attach(self.direction_dropdown, 1, 0, 1, 1)
        form.attach(Gtk.Label(label="Field:"), 0, 1, 1, 1)
        form.attach(self.field_dropdown, 1, 1, 1, 1)
        form.attach(Gtk.Label(label="Header name:"), 0, 2, 1, 1)
        form.attach(self.header_entry, 1, 2, 1, 1)
        form.attach(Gtk.Label(label="Pattern:"), 0, 3, 1, 1)
        form.attach(self.pattern_entry, 1, 3, 1, 1)
        form.attach(Gtk.Label(label="Replacement:"), 0, 4, 1, 1)
        form.attach(self.replacement_entry, 1, 4, 1, 1)
        form.attach(Gtk.Label(label="Label:"), 0, 5, 1, 1)
        form.attach(self.label_entry, 1, 5, 1, 1)
        self.append(form)

        add_btn = Gtk.Button(label="Add rule")
        add_btn.connect("clicked", self._on_add)
        self.append(add_btn)

        self.rule_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(self.rule_list)
        self.append(scroller)

        self._reload()

    def _on_add(self, _btn: Gtk.Button) -> None:
        pattern = self.pattern_entry.get_text().strip()
        if not pattern:
            return
        rule = Rule(
            enabled=True,
            direction=DIRECTIONS[self.direction_dropdown.get_selected()],
            field=FIELDS[self.field_dropdown.get_selected()],
            header_name=self.header_entry.get_text().strip(),
            pattern=pattern,
            replacement=self.replacement_entry.get_text(),
            label=self.label_entry.get_text().strip(),
        )
        self.rules.add(rule)
        self.pattern_entry.set_text("")
        self.replacement_entry.set_text("")
        self.label_entry.set_text("")
        self._reload()

    def _reload(self) -> None:
        while child := self.rule_list.get_first_child():
            self.rule_list.remove(child)

        for i, rule in enumerate(self.rules.rules):
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, margin_top=2, margin_bottom=2)

            enabled_check = Gtk.CheckButton(active=rule.enabled)
            enabled_check.connect("toggled", lambda cb, idx=i: self._on_toggle(idx, cb.get_active()))
            row_box.append(enabled_check)

            desc = rule.label or f"{rule.direction}/{rule.field}"
            summary = f"{desc}: /{rule.pattern}/ → \"{rule.replacement}\""
            row_box.append(Gtk.Label(label=summary, hexpand=True, xalign=0, ellipsize=3))

            remove_btn = Gtk.Button(icon_name="user-trash-symbolic")
            remove_btn.connect("clicked", lambda _b, idx=i: self._on_remove(idx))
            row_box.append(remove_btn)

            list_row = Gtk.ListBoxRow()
            list_row.set_child(row_box)
            self.rule_list.append(list_row)

    def _on_toggle(self, index: int, active: bool) -> None:
        self.rules.rules[index].enabled = active
        self.rules.save()

    def _on_remove(self, index: int) -> None:
        self.rules.remove(index)
        self._reload()
