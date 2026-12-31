"""iOS Localizable.strings format handler."""

from __future__ import annotations

import re

from ..model import EntryState, TranslationCatalog, TranslationEntry
from ..registry import register_format
from .base import BaseFormat

_ESCAPES = {
    r'\"': '"', r'\\': '\\', r'\n': '\n', r'\r': '\r', r'\t': '\t',
    r'\b': '\b', r'\f': '\f', r'\a': '\a', r'\v': '\v',
}
_ESCAPE_TABLE = str.maketrans({char: escape for escape, char in _ESCAPES.items()})


def _unescape(text: str) -> str:
    def decode(match: re.Match) -> str:
        token = match.group()
        if len(token) == 2:
            return _ESCAPES.get(token, token)

        # Decode adjacent \U escapes together so UTF-16 surrogate pairs stay intact.
        units = token.split(r"\U")[1:]
        data = b"".join(int(unit, 16).to_bytes(2, "big") for unit in units)
        try:
            return data.decode("utf-16-be")
        except UnicodeDecodeError:
            return token

    # Consume each escape once: a literal backslash followed by n is not a newline.
    return re.sub(r"(?:\\U[0-9a-fA-F]{1,4})+|\\.", decode, text)


@register_format("strings")
class StringsFormat(BaseFormat):
    def read(self, filepath: str) -> TranslationCatalog:
        catalog = TranslationCatalog()

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Match /* comments */ and "key" = "value";
        for m in re.finditer(
            r'(?:/\*\s*(.*?)\s*\*/\s*)?'
            r'"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)"\s*;',
            content, re.DOTALL
        ):
            comment = m.group(1) or ""
            key = _unescape(m.group(2))
            value = _unescape(m.group(3))
            state = EntryState.TRANSLATED if value else EntryState.UNTRANSLATED
            catalog.entries.append(TranslationEntry(
                key=key, source=key, target=value, state=state, comment=comment.strip(),
            ))

        return catalog

    def write(self, catalog: TranslationCatalog, filepath: str) -> None:
        with open(filepath, "w", encoding="utf-8") as f:
            for entry in catalog.entries:
                if entry.comment:
                    f.write(f"/* {entry.comment} */\n")
                key = entry.key.translate(_ESCAPE_TABLE)
                val = (entry.target or "").translate(_ESCAPE_TABLE)
                f.write(f'"{key}" = "{val}";\n\n')
