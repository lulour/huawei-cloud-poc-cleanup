"""Small bilingual helper (pt-BR / en). No network, no third-party packages."""
from __future__ import annotations

import os

LANGS = ("pt-BR", "en")
DEFAULT_LANG = "pt-BR"


def normalize(lang: str | None) -> str:
    value = (lang or "").strip().lower().replace("_", "-")
    if value.startswith("en"):
        return "en"
    if value.startswith("pt"):
        return "pt-BR"
    return DEFAULT_LANG


def env_lang() -> str:
    return normalize(os.environ.get("POC_LANG"))


def tr(table: dict, lang: str, key: str, **fields) -> str:
    """Translate key from a {lang: {key: text}} table, falling back to pt-BR."""
    lang = normalize(lang)
    text = table.get(lang, {}).get(key) or table[DEFAULT_LANG][key]
    return text.format(**fields) if fields else text


def missing_keys(table: dict) -> dict:
    """Return keys present in one language and absent in another (used by tests)."""
    keys = set().union(*(set(v) for v in table.values()))
    return {lang: sorted(keys - set(table.get(lang, {}))) for lang in LANGS if keys - set(table.get(lang, {}))}
