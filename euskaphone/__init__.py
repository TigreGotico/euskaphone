"""euskaphone: dialect-aware Basque phonemization on the orthography2ipa lattice.

A dialect is an orthography2ipa Basque lect spec. euskaphone adds base-20 number
reading, Spanish/French/English code-switch nativization and a proper-name
lexicon hook. See :mod:`euskaphone.lattice_core`.
"""
from typing import Optional

from orthography2ipa import resolve

from euskaphone.version import __version__
from euskaphone.lattice_core import phonemize as _phonemize, register_lexicon
from euskaphone.lexicons import (
    apply_builtins, register_hitz_overlay, register_toponyms,
)
from euskaphone.pitch_accent import (
    AccentClass, PitchAccentLexicon, annotate_sentence as _annotate_pitch,
    default_lexicon,
)
from euskaphone.registry import (
    DEFAULT_DIALECT, dialect_aliases, is_supported,
    list_dialects, resolve_lect,
)

#: Lects with a pitch accent lexicon (Northern Bizkaian only).
_PITCH_ACCENT_LECTS = (resolve("eu-x-bizkaiera"),)


class EuskaPhonemizer:
    """Dialect-aware Basque phonemization.

    ``dialect`` is a lect code (``eu-x-bizkaiera``) or an alias (``souletin``);
    see :func:`euskaphone.list_dialects`. The Euskaltzaindia toponym lexicon is
    registered for ``eu`` unless ``toponyms=False`` or a lexicon is already
    registered. ``lexicon="hitz"`` adds the HiTZ proper-noun overlay, which
    makes the HiTZ benchmark circular.
    """

    def __init__(self, toponyms: bool = True,
                 lexicon: Optional[str] = None) -> None:
        apply_builtins(toponyms=toponyms, lexicon=lexicon)

    def phonemize_sentence(self, sentence: str, dialect: str = DEFAULT_DIALECT,
                           contact: str = "none",
                           pitch_accent: bool = False) -> str:
        """Phonemize ``sentence`` for ``dialect``.

        ``contact`` is ``"none"``, ``"auto"``, ``"es"``, ``"fr"`` or ``"en"``
        (see :func:`euskaphone.lattice_core.phonemize`). ``pitch_accent=True``
        marks the lexical Northern Bizkaian accent without cross-word sandhi,
        and raises ``ValueError`` for any other lect.
        """
        if pitch_accent:
            lect = resolve_lect(dialect)
            if lect not in _PITCH_ACCENT_LECTS:
                raise ValueError(
                    f"pitch_accent is only defined for Biscayan "
                    f"({', '.join(_PITCH_ACCENT_LECTS)}); got {dialect!r} "
                    f"({lect}). Coverage is scoped to the Northern Bizkaian "
                    f"sub-area Hualde documents.")
            return _annotate_pitch(
                sentence,
                lambda tok: _phonemize(tok, dialect, contact))
        return _phonemize(sentence, dialect, contact)

    @staticmethod
    def is_supported(dialect: str) -> bool:
        """Whether ``dialect`` names a known Basque lect."""
        return is_supported(dialect)


__all__ = [
    "EuskaPhonemizer",
    "register_lexicon",
    "register_toponyms",
    "register_hitz_overlay",
    "list_dialects",
    "dialect_aliases",
    "resolve_lect",
    "is_supported",
    "AccentClass",
    "PitchAccentLexicon",
    "default_lexicon",
    "__version__",
]


if __name__ == "__main__":
    ph = EuskaPhonemizer()
    sentences = [
        "Gaur 1936ko gerra ikasi dugu.",
        "Hogeita hamaika katu zuri ikusi ditut.",
        "Bilbon 20:00etan hasiko da kontzertua.",
    ]
    for s in sentences:
        print(s)
        for code in ["eu", "eu-x-bizkaiera", "eu-x-zuberera"]:
            print(f"{code} → {ph.phonemize_sentence(s, code)}")
        print("######")
