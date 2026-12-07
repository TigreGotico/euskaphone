"""The orthography2ipa lattice as euskaphone's phonemization pipeline.

A dialect is an orthography2ipa Basque lect spec: its grapheme table, allophones
and sandhi produce the dialect phonology. euskaphone adds text normalization
(run as the engine's ``expand``), code-switch routing outside the engine, and a
per-lect pronunciation lexicon. Basque spelling is near-phonemic, so there is no
homograph stage.
"""
from __future__ import annotations

import functools
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple

from orthography2ipa import G2P, Pipeline, load_lexicon

from euskaphone.codeswitch import route_token, transcribe_contact
from euskaphone.normalize import normalize_text
from euskaphone.registry import default_contact, resolve_lect

_VALID_CONTACT = ("auto", "es", "fr", "en", "none")

#: lect code -> (lexicon source, entries read from it)
_LEXICONS: Dict[str, Tuple[str, Dict[str, str]]] = {}


@functools.lru_cache(maxsize=None)
def engine(lect: str, expand: bool = True) -> G2P:
    """A cached engine for ``lect``. ``expand=False`` reads text that
    :func:`normalize_text` has already normalized."""
    registered = _LEXICONS.get(lect)
    return G2P(lect, pipeline=Pipeline(
        lexicon=None if registered is None else registered[1],
        expand=(lambda text: normalize_text(text, lect)) if expand else None))


def _route_normalized(text: str, lect: str, contact: str,
                      side: str) -> List[Tuple[Optional[str], str]]:
    """Normalize ``text``, then route each word the normalizer left as written."""
    raw, normalized = text.split(), normalize_text(text, lect).split()
    runs: List[Tuple[Optional[str], str]] = []
    # A word the normalizer wrote is Basque and never routed: the detector
    # scores some of them as foreign (hamabost as en, segundo as es).
    matcher = SequenceMatcher(a=raw, b=normalized, autojunk=False)
    for op, _, _, start, end in matcher.get_opcodes():
        words = normalized[start:end]
        if op == "equal":
            runs += [(route_token(word, contact, side), word) for word in words]
        else:
            runs += [(None, word) for word in words]
    return runs


def phonemize(text: str, dialect: str = "eu", contact: str = "none") -> str:
    """Phonemize ``text`` for ``dialect``.

    ``contact`` is ``none`` (no switching), ``auto`` (detect es/fr/en per word,
    unclassified words fall to the dialect's side), ``es``, ``fr`` or ``en``.
    """
    if contact not in _VALID_CONTACT:
        raise ValueError(
            f"unknown contact {contact!r}; expected one of {_VALID_CONTACT}")
    lect = resolve_lect(dialect)
    if contact == "none":
        return engine(lect).transcribe(text)
    keep_y = lect == "eu-x-zuberera"
    side = default_contact(lect)

    runs = _route_normalized(text, lect, contact, side)
    out: List[str] = []
    # Contiguous Basque tokens form one phrase, to keep the sandhi.
    basque_buffer: List[str] = []

    def flush():
        if basque_buffer:
            phrase = " ".join(basque_buffer)
            out.append(engine(lect, expand=False).transcribe(phrase))
            basque_buffer.clear()

    for contact_lang, token in runs:
        if contact_lang is not None:
            flush()
            out.append(transcribe_contact(token, contact_lang, keep_y=keep_y))
        else:
            basque_buffer.append(token)
    flush()
    return " ".join(p for p in out if p)


def register_lexicon(dialect: str, source: str) -> None:
    """Register a ``word<TAB>ipa`` lexicon (path, URL or ``hf://`` id) for ``dialect``.

    A later registration for the same lect replaces the earlier one. Raises
    :class:`FileNotFoundError` for a missing local ``source``.
    """
    _LEXICONS[resolve_lect(dialect)] = (source, load_lexicon(source))
    engine.cache_clear()


def lexicon_source(dialect: str) -> Optional[str]:
    """The lexicon source registered for ``dialect``, or ``None``."""
    registered = _LEXICONS.get(resolve_lect(dialect))
    return None if registered is None else registered[0]


def clear_caches() -> None:
    """Drop the per-lect engine cache."""
    engine.cache_clear()
