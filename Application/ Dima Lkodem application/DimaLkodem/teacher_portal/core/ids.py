"""Stable identifiers shared with the educational box (see shared/schemas)."""
import re
import secrets

_PREFIXES = {"student": "STU", "module": "MOD", "exercise": "EX", "package": "PKG", "device": "BOX"}
_PATTERNS = {
    "student": re.compile(r"^STU-[0-9A-F]{8}$"),
    "module": re.compile(r"^MOD-[0-9A-F]{8}$"),
    "exercise": re.compile(r"^EX-[0-9A-F]{8}$"),
    "package": re.compile(r"^PKG-[0-9A-F]{8}$"),
    "device": re.compile(r"^BOX-[0-9A-F]{8}$"),
}


def new_id(kind: str) -> str:
    return f"{_PREFIXES[kind]}-{secrets.token_hex(4).upper()}"


def is_valid_id(kind: str, value: str) -> bool:
    return bool(_PATTERNS[kind].match(value or ""))
