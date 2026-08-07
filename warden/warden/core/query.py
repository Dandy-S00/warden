"""
A small filter language for the traffic list, in the spirit of Caido's
HTTPQL but deliberately much simpler for v1.

Grammar (case-insensitive keywords, one level of and/or, left-to-right,
no parentheses yet):

    <field> <op> <value> [ (and|or) <field> <op> <value> ]*

Fields:  host, path, method, status, scheme
Ops:     ==, !=, contains, >, <, >=, <=
Values:  "quoted string" or a bare number

Examples:
    host contains "example.com" and status == 200
    method == "POST" or status >= 500
    path contains "/api/" and status != 404
"""
from __future__ import annotations

import re
from typing import Tuple

FIELD_MAP = {
    "host": "host",
    "path": "path",
    "method": "method",
    "status": "status_code",
    "scheme": "scheme",
}

_TOKEN_RE = re.compile(
    r'''\s*(?:
        (?P<AND>\band\b)
      | (?P<OR>\bor\b)
      | (?P<OP>==|!=|>=|<=|>|<|\bcontains\b)
      | (?P<STR>"[^"]*")
      | (?P<NUM>\d+)
      | (?P<FIELD>[a-zA-Z_]+)
    )''',
    re.IGNORECASE | re.VERBOSE,
)


class QueryError(ValueError):
    pass


def compile_query(query: str) -> Tuple[str, tuple]:
    """Compile a filter string into (where_sql, params) for sqlite3.

    Raises QueryError on malformed input. An empty/blank query matches
    everything.
    """
    query = query.strip()
    if not query:
        return "1=1", ()

    tokens = [m.groupdict() for m in _TOKEN_RE.finditer(query) if m.group().strip()]
    if not tokens:
        raise QueryError(f"Could not parse query: {query!r}")

    where_parts: list[str] = []
    params: list = []
    i = 0

    def expect(kind: str) -> str:
        nonlocal i
        if i >= len(tokens) or not tokens[i].get(kind):
            raise QueryError(f"Expected {kind} near token {i} in query: {query!r}")
        value = tokens[i][kind]
        i += 1
        return value

    while i < len(tokens):
        field_raw = expect("FIELD")
        field = FIELD_MAP.get(field_raw.lower())
        if field is None:
            raise QueryError(
                f"Unknown field '{field_raw}'. Valid fields: {', '.join(FIELD_MAP)}"
            )

        op = expect("OP").lower()

        if i < len(tokens) and tokens[i].get("STR"):
            value = expect("STR")[1:-1]
        elif i < len(tokens) and tokens[i].get("NUM"):
            value = expect("NUM")
        else:
            raise QueryError(f"Expected a value after '{op}' in query: {query!r}")

        if op == "contains":
            where_parts.append(f"{field} LIKE ?")
            params.append(f"%{value}%")
        else:
            sql_op = {"==": "=", "!=": "!=", ">": ">", "<": "<", ">=": ">=", "<=": "<="}[op]
            where_parts.append(f"{field} {sql_op} ?")
            params.append(value)

        if i < len(tokens):
            if tokens[i].get("AND"):
                where_parts.append("AND")
                i += 1
            elif tokens[i].get("OR"):
                where_parts.append("OR")
                i += 1
            else:
                raise QueryError(f"Expected 'and'/'or' near token {i} in query: {query!r}")

    return " ".join(where_parts), tuple(params)
