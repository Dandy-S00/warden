"""
Decoder: the standalone encode/decode/hash tool present in both Burp
("Decoder") and Caido ("Convert"). Stdlib-only, no dependencies.
"""
from __future__ import annotations

import base64
import hashlib
import html
import urllib.parse

OPERATIONS = [
    "URL encode",
    "URL decode",
    "Base64 encode",
    "Base64 decode",
    "HTML entity encode",
    "HTML entity decode",
    "Hex encode",
    "Hex decode",
    "MD5 hash",
    "SHA1 hash",
    "SHA256 hash",
]


class DecoderError(ValueError):
    pass


def run(operation: str, text: str) -> str:
    try:
        if operation == "URL encode":
            return urllib.parse.quote(text)
        if operation == "URL decode":
            return urllib.parse.unquote(text)
        if operation == "Base64 encode":
            return base64.b64encode(text.encode()).decode()
        if operation == "Base64 decode":
            return base64.b64decode(text.encode()).decode(errors="replace")
        if operation == "HTML entity encode":
            return html.escape(text)
        if operation == "HTML entity decode":
            return html.unescape(text)
        if operation == "Hex encode":
            return text.encode().hex()
        if operation == "Hex decode":
            return bytes.fromhex(text.strip()).decode(errors="replace")
        if operation == "MD5 hash":
            return hashlib.md5(text.encode()).hexdigest()
        if operation == "SHA1 hash":
            return hashlib.sha1(text.encode()).hexdigest()
        if operation == "SHA256 hash":
            return hashlib.sha256(text.encode()).hexdigest()
    except Exception as e:  # noqa: BLE001 - surface any decode failure to the UI
        raise DecoderError(f"{operation} failed: {e}") from e
    raise DecoderError(f"Unknown operation: {operation}")
