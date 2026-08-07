"""
Match & Replace: live rewrite rules applied to every request/response
passing through the proxy — the same core feature in both Burp and Caido.

A rule matches a regex against a chosen field (URL, a specific header, or
the body) of either the request or the response, and replaces matches
with a (possibly templated, via regex backreferences) replacement string.

Rules run in-process against the actual mitmproxy flow objects, so they
affect real traffic, not just what gets displayed.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

log = logging.getLogger(__name__)

Direction = Literal["request", "response"]
Field = Literal["url", "header", "body"]


@dataclass
class Rule:
    enabled: bool = True
    direction: Direction = "request"
    field: Field = "body"
    header_name: str = ""     # only used when field == "header"
    pattern: str = ""
    replacement: str = ""
    label: str = ""


class RuleEngine:
    def __init__(self, path: Path):
        self.path = path
        self.rules: list[Rule] = self._load()

    def _load(self) -> list[Rule]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text())
            return [Rule(**r) for r in data]
        except (json.JSONDecodeError, TypeError):
            return []

    def save(self) -> None:
        self.path.write_text(json.dumps([asdict(r) for r in self.rules], indent=2))

    def add(self, rule: Rule) -> None:
        self.rules.append(rule)
        self.save()

    def remove(self, index: int) -> None:
        if 0 <= index < len(self.rules):
            del self.rules[index]
            self.save()

    def _apply_to_bytes(self, data: bytes, rule: Rule) -> bytes:
        try:
            return re.sub(rule.pattern.encode(), rule.replacement.encode(), data)
        except re.error as e:
            log.warning("Match & Replace rule %r has a bad pattern: %s", rule.label or rule.pattern, e)
            return data

    def apply_request(self, flow) -> None:
        for rule in self.rules:
            if not rule.enabled or rule.direction != "request":
                continue
            self._apply_one(flow.request, rule)

    def apply_response(self, flow) -> None:
        for rule in self.rules:
            if not rule.enabled or rule.direction != "response":
                continue
            self._apply_one(flow.response, rule)

    def _apply_one(self, message, rule: Rule) -> None:
        if rule.field == "url" and hasattr(message, "path"):
            try:
                message.path = re.sub(rule.pattern, rule.replacement, message.path)
            except re.error:
                pass
        elif rule.field == "header" and rule.header_name:
            if rule.header_name in message.headers:
                message.headers[rule.header_name] = self._apply_to_bytes(
                    message.headers[rule.header_name].encode(), rule
                ).decode(errors="replace")
        elif rule.field == "body":
            message.content = self._apply_to_bytes(message.content or b"", rule)
