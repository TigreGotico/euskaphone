"""Dialect registry: names and codes to orthography2ipa Basque lects.

The canonical set is the eight ``eu`` specs of orthography2ipa
(``eu``, ``eu-x-bizkaiera``, ``eu-x-gipuzkera``, ``eu-x-lapurtera``,
``eu-x-nafarra-garaia``, ``eu-x-nafarra-beherea``, ``eu-x-zuberera``,
``eu-x-erronkariera``). Each also has aliases such as ``souletin`` or
``biscayan``. Matching ignores case and trailing subtags.

    >>> from euskaphone.registry import resolve_lect
    >>> resolve_lect("souletin")
    'eu-x-zuberera'
"""
from __future__ import annotations

import functools
import warnings
from typing import Dict, List

from linguatag import closest_lang, lang_matches, parse_tag, standardize_lang
from orthography2ipa import available_codes, resolve

from euskaphone.version import VERSION_MAJOR

#: The default dialect: Standard Basque (Euskara Batua).
DEFAULT_DIALECT = "eu"


_CANONICAL: List[str] = sorted(
    c for c in available_codes() if parse_tag(c).language == "eu")


#: Alias -> lect code, as documented.
_NAMES: Dict[str, str] = {
    # Standard Basque
    "batua": "eu",
    "euskara-batua": "eu",
    "standard": "eu",
    # Biscayan
    "bizkaiera": "eu-x-bizkaiera",
    "biscayan": "eu-x-bizkaiera",
    "vizcaino": "eu-x-bizkaiera",
    "bizkaiera-western": "eu-x-bizkaiera",
    "western": "eu-x-bizkaiera",
    # Gipuzkoan
    "gipuzkera": "eu-x-gipuzkera",
    "guipuzcoan": "eu-x-gipuzkera",
    "gipuzkoan": "eu-x-gipuzkera",
    "central": "eu-x-gipuzkera",
    # Lapurdian
    "lapurtera": "eu-x-lapurtera",
    "labourdin": "eu-x-lapurtera",
    "labortano": "eu-x-lapurtera",
    "navarro-labourdin": "eu-x-lapurtera",
    # High Navarrese
    "nafarra-garaia": "eu-x-nafarra-garaia",
    "goi-nafarrera": "eu-x-nafarra-garaia",
    "high-navarrese": "eu-x-nafarra-garaia",
    "alto-navarro": "eu-x-nafarra-garaia",
    # Low Navarrese
    "nafarra-beherea": "eu-x-nafarra-beherea",
    "behe-nafarrera": "eu-x-nafarra-beherea",
    "low-navarrese": "eu-x-nafarra-beherea",
    "bajo-navarro": "eu-x-nafarra-beherea",
    # Souletin
    "zuberera": "eu-x-zuberera",
    "souletin": "eu-x-zuberera",
    "xiberotarra": "eu-x-zuberera",
    "suletino": "eu-x-zuberera",
    # Roncalese (extinct)
    "erronkariera": "eu-x-erronkariera",
    "roncalese": "eu-x-erronkariera",
    "roncales": "eu-x-erronkariera",
}

#: Documented lect code -> the key orthography2ipa registers its spec under.
#: orthography2ipa keeps the old key of a renamed spec as an alias.
_CODES: Dict[str, str] = {code: resolve(code) for code in _NAMES.values()}

#: Human-readable aliases → the key orthography2ipa registers the spec under.
_ALIASES: Dict[str, str] = {name: _CODES[code] for name, code in _NAMES.items()}


#: Iparralde lects default to French contact; the others default to Spanish.
_CONTINENTAL = {
    _CODES["eu-x-lapurtera"],
    _CODES["eu-x-nafarra-beherea"],
    _CODES["eu-x-zuberera"],
}


def normalize_dialect_code(name: str) -> str:
    """Deprecated: use :func:`resolve_lect`, or :func:`linguatag.standardize_lang`."""
    warnings.warn(
        "normalize_dialect_code() is deprecated; use linguatag.standardize_lang(). "
        f"It will be removed in euskaphone {VERSION_MAJOR + 1}.0.0.",
        DeprecationWarning,
        stacklevel=2,
    )
    return (name or "").strip().lower()


@functools.lru_cache(maxsize=4096)
def resolve_lect(dialect: str = DEFAULT_DIALECT) -> str:
    """Resolve a lect code or alias to an eu lect code.

    Matching tries a documented code, then an alias, dropping trailing subtags
    one at a time, with and without a region before the lect
    (``eu-FR-x-zuberera`` -> ``eu-x-zuberera``). Then the nearest canonical lect.
    A tag whose language is not Basque, and the empty string, raise ``ValueError``.
    """
    tag = standardize_lang((dialect or "").strip())
    # A region before the private-use lect names no other lect, but would drop
    # only after the lect, so match with and without it.
    parts = tag.split("-")
    candidates = [tag]
    if (len(parts) > 3 and parts[2] == "x"
            and (len(parts[1]) == 2 and parts[1].isalpha() or len(parts[1]) == 3 and parts[1].isdigit())):
        candidates.append("-".join([parts[0], *parts[2:]]))
    for candidate in candidates:
        key = candidate
        while key and key != DEFAULT_DIALECT:
            if lect := _CODES.get(key) or _ALIASES.get(key):
                return lect
            if key in _CANONICAL:
                return key
            key = key.rpartition("-")[0]
    if not lang_matches(tag, "eu"):
        raise ValueError(
            f"{dialect!r} is not a Basque tag; supported lects: {', '.join(_CANONICAL)}")
    return closest_lang(tag, _CANONICAL, lects="standard") or DEFAULT_DIALECT


def is_supported(dialect: str) -> bool:
    """Whether ``dialect`` is Basque or a known alias, that is, whether
    ``resolve_lect`` accepts it."""
    tag = standardize_lang((dialect or "").strip())
    return tag in _ALIASES or lang_matches(tag, "eu")


def list_dialects() -> List[str]:
    """Every canonical dialect code."""
    return list(_CANONICAL)


def dialect_aliases() -> Dict[str, str]:
    """The human-readable alias → lect-code table (a copy)."""
    return dict(_ALIASES)


def is_continental(lect: str) -> bool:
    """Whether ``lect`` is an Iparralde (continental, France-side) dialect."""
    return resolve_lect(lect) in _CONTINENTAL


def default_contact(lect: str) -> str:
    """``"fr"`` for continental lects, ``"es"`` otherwise."""
    return "fr" if is_continental(lect) else "es"
