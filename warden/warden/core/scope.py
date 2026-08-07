"""
Scope: which hosts Warden should actually capture/persist traffic for.

Both Burp and Caido have this — without it, every ad network, telemetry
endpoint, and CDN request drowns out the traffic you actually care about.

Patterns are simple glob-style host matches (`*.example.com`, `api.*`,
`example.com`). A host is in-scope if it matches an include pattern (or
there are no include patterns at all) AND doesn't match an exclude
pattern. Persisted as JSON so it survives restarts.
"""
from __future__ import annotations

import fnmatch
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class ScopeRule:
    pattern: str
    include: bool = True   # True = allow-list entry, False = deny-list entry
    enabled: bool = True


@dataclass
class ScopeConfig:
    enforce: bool = False   # if False, everything is in scope (scope is "off")
    rules: list[ScopeRule] = field(default_factory=list)


class ScopeManager:
    def __init__(self, path: Path):
        self.path = path
        self.config = self._load()

    def _load(self) -> ScopeConfig:
        if not self.path.exists():
            return ScopeConfig()
        try:
            data = json.loads(self.path.read_text())
            return ScopeConfig(
                enforce=data.get("enforce", False),
                rules=[ScopeRule(**r) for r in data.get("rules", [])],
            )
        except (json.JSONDecodeError, TypeError):
            return ScopeConfig()

    def save(self) -> None:
        self.path.write_text(json.dumps(
            {"enforce": self.config.enforce, "rules": [asdict(r) for r in self.config.rules]},
            indent=2,
        ))

    def add_rule(self, pattern: str, include: bool = True) -> None:
        self.config.rules.append(ScopeRule(pattern=pattern, include=include))
        self.save()

    def remove_rule(self, index: int) -> None:
        if 0 <= index < len(self.config.rules):
            del self.config.rules[index]
            self.save()

    def set_enforce(self, enforce: bool) -> None:
        self.config.enforce = enforce
        self.save()

    def in_scope(self, host: str) -> bool:
        if not self.config.enforce:
            return True

        includes = [r for r in self.config.rules if r.enabled and r.include]
        excludes = [r for r in self.config.rules if r.enabled and not r.include]

        if any(fnmatch.fnmatch(host, r.pattern) for r in excludes):
            return False
        if includes:
            return any(fnmatch.fnmatch(host, r.pattern) for r in includes)
        return True
