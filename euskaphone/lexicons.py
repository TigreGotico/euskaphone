"""Shipped Basque lexicons and their registration hooks.

Both are ``word<TAB>ipa`` tables under :data:`LEXICON_DIR`, registered through
:func:`euskaphone.register_lexicon` and validated by ``scripts/build_lexicons.py``.

``eu_toponyms.tsv`` (opt-out) holds Basque toponyms and exonyms in their
Euskaltzaindia normative spellings (source: EODA, https://www.euskaltzaindia.eus/eoda;
only the normative spellings are transcribed). It is registered for ``eu`` when
no lexicon exists for that code, through euskaphone or the deprecated
orthography2ipa process-wide API.

``eu_hitz_overlay.tsv`` (opt-in, ``lexicon="hitz"``) holds proper nouns from the
HiTZ/EHU ``wikipedia_basque_ipa`` set, which is also the cross-engine benchmark.
The benchmark therefore excludes every row that contains an overlay key
(:func:`hitz_overlay_words`).
"""
from __future__ import annotations

import functools
import os
from typing import FrozenSet, Optional

LEXICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "data", "lexicons")

TOPONYM_LEXICON = os.path.join(LEXICON_DIR, "eu_toponyms.tsv")
HITZ_OVERLAY_LEXICON = os.path.join(LEXICON_DIR, "eu_hitz_overlay.tsv")

#: The lect code the built-in lexicons pin (normative Batua).
BUILTIN_CODE = "eu"


def _already_registered(code: str) -> bool:
    """Whether *code* already has a caller-registered lexicon (do not clobber)."""
    from orthography2ipa import lexicon_path
    from euskaphone.lattice_core import lexicon_source
    return lexicon_source(code) is not None or lexicon_path(code) is not None


def register_toponyms(dialect: str = "eu", *, force: bool = False) -> bool:
    """Register the built-in toponym lexicon for ``dialect``.

    Returns ``True`` if it was registered, ``False`` if skipped because a
    lexicon is already registered for the resolved code (``force=True``
    overrides). A caller's own lexicon therefore always takes precedence.
    """
    from euskaphone.lattice_core import register_lexicon
    from euskaphone.registry import resolve_lect
    code = resolve_lect(dialect)
    if not force and _already_registered(code):
        return False
    register_lexicon(dialect, TOPONYM_LEXICON)
    return True


def register_hitz_overlay(dialect: str = "eu") -> None:
    """Register the opt-in HiTZ proper-noun overlay for ``dialect``.

    This overrides any lexicon currently registered for the code (the overlay is
    an explicit opt-in). See the module docstring for the circularity caveat.
    """
    from euskaphone.lattice_core import register_lexicon
    register_lexicon(dialect, HITZ_OVERLAY_LEXICON)


@functools.lru_cache(maxsize=None)
def hitz_overlay_words() -> FrozenSet[str]:
    """The lower-cased keys of the HiTZ overlay (the benchmark-exclusion set).

    A benchmark harness that has the overlay active must drop every reference
    row whose text contains one of these words, so the overlay is never graded
    against the data it was drawn from.
    """
    from orthography2ipa import parse_lexicon_text
    if not os.path.isfile(HITZ_OVERLAY_LEXICON):
        return frozenset()
    with open(HITZ_OVERLAY_LEXICON, encoding="utf-8") as fh:
        return frozenset(parse_lexicon_text(fh.read()))


def apply_builtins(toponyms: bool = True, lexicon: Optional[str] = None,
                   dialect: str = "eu") -> None:
    """Register the built-in lexicons selected by the constructor flags.

    ``toponyms`` (opt-out, default on) registers the toponym seed unless a
    caller lexicon already owns the code. ``lexicon="hitz"`` (opt-in) registers
    the HiTZ overlay, which then takes precedence for the code.
    """
    if toponyms:
        register_toponyms(dialect)
    if lexicon == "hitz":
        register_hitz_overlay(dialect)
    elif lexicon not in (None, "toponyms"):
        raise ValueError(
            f"unknown lexicon {lexicon!r}; expected None, 'toponyms' or 'hitz'")
