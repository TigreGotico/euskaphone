"""Code-switch handling: embedded Spanish, French and English words are routed
to their lattice and nativized onto the Basque inventory.

A word-level step decides whether a token is Basque or contact language, and
which contact language. A contact word goes through the orthography2ipa
``es-ES`` / ``fr-FR`` / ``en-GB`` lattice, and every phone of the result is
projected onto the Basque phonemes; no phone is dropped except the marks in
``_DROP``. The char-Markov detector (:mod:`euskaphone.langdetect`) decides when
its models load. The orthographic heuristic backstops it for loans that the
detector scores as Basque, and decides alone when the detector is absent.

``contact`` is ``"none"`` (no switching), ``"auto"`` (classify each word as
en, fr or es; an unclassified word takes the dialect's side, see
:func:`euskaphone.registry.default_contact`) or ``"es"``/``"fr"``/``"en"``
(force that lattice for detected contact words).

The heuristic flags a token with a letter that native Basque spelling lacks
(``c q v w y ñ ç``, Romance accents), an English digraph, or a common function
word. It counts ``th`` as English although Northern spelling uses it
(*urthe*). Sequences native to Basque (``ea``, ``ee``, ``ing``) are excluded.

The English projection follows the loanword adaptations documented for Basque
anglicisms (``θ→t``, ``ð→d``, ``w→u̯``, ``ɹ→r``, ``ŋ→n``, ``dʒ→tʃ``, vowels onto
``a e i o u``); where the literature is silent the mapping is a convention.
"""
from __future__ import annotations

import functools
from typing import List, Optional, Tuple

from linguatag import with_default_region
from orthography2ipa import G2P

from euskaphone import langdetect
from euskaphone.langdetect import DEFAULT_MARGIN, is_keep_word

#: Letters not used natively in Basque orthography (loans/proper names only).
_NON_BASQUE_LETTERS = set("cqvwyçáéíóúàâèêîïôùäëö")

#: Letters/accents that point specifically at Spanish.
_SPANISH_LETTERS = set("ñáíóú")

#: Letters/accents that point specifically at French.
_FRENCH_LETTERS = set("çàâèêëîïôùûœ")

#: English digraphs. ``ea``, ``ou``, ``au``, ``ing`` and ``ee`` are absent: they
#: occur in Basque (etxean, inguru, mendeetan).
_ENGLISH_DIGRAPHS = ("th", "sh", "wh", "ck", "gh", "ght", "oo", "aw")

# A Basque wordform of BASQUE_KEEP stays Basque even when a list below also
# claims it (``du`` is French, ``on`` English).

#: Very common Spanish function words (no non-Basque letter of their own).
_SPANISH_STOPWORDS = {
    "el", "la", "los", "las", "del", "por", "para", "con", "una", "que",
    "más", "muy", "pero", "como", "este", "esta", "de", "en", "y",
}

#: Very common French function words.
_FRENCH_STOPWORDS = {
    "le", "les", "des", "du", "et", "un", "une", "dans", "pour", "avec",
    "sur", "pas", "plus", "très", "mais", "cette", "au", "aux",
}

#: Very common English function/register words (tech, music, media).
_ENGLISH_STOPWORDS = {
    "the", "of", "and", "to", "in", "is", "it", "for", "with", "this",
    "that", "on", "at", "as", "by", "live", "new", "best", "feat", "remix",
    "online", "web", "app", "software", "hardware", "streaming", "stream",
    "download", "upload", "email", "startup", "feedback", "password",
    "weekend", "rock", "pop", "jazz", "band", "single", "album",
}

#: Union of all contact stopwords, for the language-agnostic contact test.
_CONTACT_STOPWORDS = _SPANISH_STOPWORDS | _FRENCH_STOPWORDS | _ENGLISH_STOPWORDS


def _strip(token: str) -> str:
    """Lower-case a token and strip surrounding punctuation."""
    return token.strip("".join(
        c for c in token if not (c.isalpha() or c == "-"))).lower()


def _has_english_signal(core: str) -> bool:
    """Whether *core* looks English. ``w`` counts unless a French letter is present."""
    if core in _ENGLISH_STOPWORDS:
        return True
    if any(dg in core for dg in _ENGLISH_DIGRAPHS):
        return True
    return "w" in core and not any(ch in _FRENCH_LETTERS for ch in core)


def is_contact_word(token: str) -> bool:
    """Whether *token* looks like contact-language text; a Basque keep word never does."""
    core = _strip(token)
    if not core:
        return False
    if is_keep_word(core):
        return False
    if any(ch in _NON_BASQUE_LETTERS for ch in core):
        return True
    if _has_english_signal(core):
        return True
    return core in _CONTACT_STOPWORDS


def contact_language(token: str, default_side: str = "es") -> str:
    """Classify a token that :func:`is_contact_word` flagged as ``"en"``, ``"fr"`` or ``"es"``.

    English signals come first; a token with no signal gets ``default_side``.
    """
    core = _strip(token)
    if _has_english_signal(core):
        return "en"
    if any(ch in _FRENCH_LETTERS for ch in core) or core in _FRENCH_STOPWORDS:
        return "fr"
    if any(ch in _SPANISH_LETTERS for ch in core) or core in _SPANISH_STOPWORDS:
        return "es"
    return default_side


#: Combining/length marks dropped before projection (nasal tilde, stress,
#: liaison, length).
_DROP = ("̃", "ˈ", "ˌ", "‿", "ː", "ˑ")

#: Phones shared by every contact language: the extra Romance/English vowels and
#: the voiced obstruents Basque lacks.
_NATIVIZE_COMMON = {
    "v": "b",    # /v/ → /b/ (Basque has no /v/)
    "z": "s̻",   # voiced sibilant → laminal (Basque has no voiced sibilant)
    "ʒ": "ʃ",    # postalveolar fricative devoiced
    "ɔ": "o", "ɛ": "e", "ɑ": "a", "ə": "e",
    "ø": "e", "œ": "e",
    "ɥ": "j",
}

#: Romance-specific projection (Spanish + French).
_NATIVIZE_ROMANCE = {
    **_NATIVIZE_COMMON,
    "θ": "s̻",   # Castilian interdental → laminal sibilant
    "ʝ": "j",    # Spanish yeísmo fricative → glide
    "ɟʝ": "j",   # Spanish affricated /ʝ/ → glide
    "ʁ": "r", "ʀ": "r", "χ": "x",   # French uvulars/velars
    "y": "i",    # French /y/ (Souletin keeps it; overridden per lect)
    # denasalized French nasal vowels (tilde dropped; catch bare marks)
    "æ̃": "e", "ɑ̃": "a", "ɔ̃": "o", "ɛ̃": "e", "œ̃": "e", "õ": "o",
}

#: English-specific projection.
_NATIVIZE_ENGLISH = {
    **_NATIVIZE_COMMON,
    # diphthongs (longest-first matching also handles this)
    "eɪ": "ei", "aɪ": "ai", "ɔɪ": "oi", "aʊ": "au", "oʊ": "o", "əʊ": "o",
    # interdentals → stops (TH-stopping)
    "θ": "t", "ð": "d",
    # glide / rhotic / velar-nasal substitutions
    "w": "u̯", "ʍ": "u̯", "ɫ": "l", "ɹ": "r", "ɻ": "r", "ŋ": "n",
    # affricate: English /dʒ/ → Basque tx /tʃ/
    "dʒ": "tʃ",
    # vowels to the 5-vowel system
    "æ": "a", "ʌ": "a", "ɐ": "a", "ɒ": "o",
    "ɪ": "i", "ʊ": "u", "ɜ": "e", "ɝ": "e",
}


def _nativize(ipa: str, keep_y: bool = False, english: bool = False) -> str:
    """Project contact-language IPA onto the Basque inventory.

    ``keep_y`` keeps ``/y/`` for Souletin (Romance table only).
    """
    table = _NATIVIZE_ENGLISH if english else _NATIVIZE_ROMANCE
    for d in _DROP:
        ipa = ipa.replace(d, "")
    for src in sorted(table, key=len, reverse=True):
        if keep_y and src == "y":
            continue
        ipa = ipa.replace(src, table[src])
    return ipa


#: Shorter words need orthographic corroboration for a foreign verdict.
_MIN_DETECTOR_LEN = 6

#: Margin a foreign verdict needs without an orthographic signal. Native words
#: such as ``andereak``, ``airean`` and ``kideek`` fall between the default
#: margin and this one.
_UNCORROBORATED_MARGIN = 0.35


@functools.lru_cache(maxsize=None)
def _contact_engine(contact: str):
    return G2P(with_default_region(contact))


def transcribe_contact(word: str, contact: str, keep_y: bool = False) -> str:
    """Transcribe a contact *word* and nativize it onto the Basque inventory."""
    ipa = _contact_engine(contact).transcribe(word)
    return _nativize(ipa, keep_y=keep_y, english=(contact == "en"))


def detect_contact_word(token: str) -> bool:
    """Whether *token* is contact-language material, by detector or heuristic."""
    detector = langdetect.get_detector()
    if detector is not None:
        return detector.is_contact(token) or is_contact_word(token)
    return is_contact_word(token)


def route_token(token: str, contact: str,
                default_side: str = "es") -> Optional[str]:
    """The contact language to route *token* through, or ``None`` for Basque."""
    if contact == "none":
        return None
    if contact in ("es", "fr", "en"):
        return contact if detect_contact_word(token) else None

    detector = langdetect.get_detector()
    if detector is not None:
        corroborated = is_contact_word(token)
        lang = detector.detect(
            token, DEFAULT_MARGIN if corroborated else _UNCORROBORATED_MARGIN)[0]
        # The detector over-rates short native words (jan, bada) as foreign.
        if lang != "eu" and (len(_strip(token)) >= _MIN_DETECTOR_LEN
                             or corroborated):
            return lang
        if corroborated:
            return contact_language(token, default_side)
        return None
    if is_contact_word(token):
        return contact_language(token, default_side)
    return None


def split_runs(text: str, contact: str,
               default_side: str = "es") -> List[Tuple[Optional[str], str]]:
    """Split *text* into ``(contact_lang, token)`` pairs; ``None`` marks a Basque token."""
    return [(route_token(token, contact, default_side), token)
            for token in text.split()]
