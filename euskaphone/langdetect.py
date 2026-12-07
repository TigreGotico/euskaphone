"""Word-level language detection for code-switch routing.

Four character Markov models (eu, es, fr, en) score a word. Basque is the
default: a foreign model must beat the Basque model by :data:`DEFAULT_MARGIN`
nats per character before a word leaves Basque. The detector needs
:mod:`markovonnx` and the bundled models; without them callers use the
orthographic heuristic in :mod:`euskaphone.codeswitch`.
"""
from __future__ import annotations

import functools
import gzip
import math
import os
import tempfile
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

#: Languages the detector scores. ``eu`` is the in-language default.
LANGS: List[str] = ["eu", "es", "fr", "en"]

#: Word boundary sentinels, as in the training pipeline.
_BOS, _EOS = "\x02", "\x03"

#: Nats per character by which a foreign model must beat the Basque model.
DEFAULT_MARGIN: float = 0.25

#: Basque closed-class forms and finite forms of the auxiliaries and frequent
#: irregular verbs. They stay Basque whatever the models score, because the
#: training text underrepresents conversational grammar. ``hi`` is absent: it
#: collides with the English greeting.
BASQUE_KEEP = frozenset("""
da dira den dena dute du dut ditut ditu dituzte dizu diot dio zaio zait
zen zuen ziren zituen naiz gara zara zarete dira dago daude nago nengoen
izan izango izaten egin egiten egingo eman eta edo ez ezta bai baina baino
bat batzuk hau hori hura horiek hauek berau bera beraiz zein non nor zer nola
noiz nondik nora zergatik zenbat zeren hemen hor han bertan gaur bihar atzo
orain gero lehen oso asko gutxi ere are gehiago dagoeneko honela horrela
guztia guztiak denak elkar norbait zerbait inor ezer beti inoiz batzuetan
kaixo agur eskerrik mesedez barkatu bai ez
nire zure bere gure zuen haien niri zuri hari guri honi horri
haiz zaizu zaigu zaizue zaie duzu dugu duzue dituzu ditugu dituzue
nau gaitu zaitu naute gaituzte zaituzte zaituztet nuen zenuen genuen
zenuten zuten diozu diogu diozue diote dit didazu digu didazue didate
dizut dizugu dizuet nion zenion zion genion zenioten zioten zidan zizun
zigun zidaten ziguten nizun hago gaude zaude zaudete hengoen zegoen
geunden zeunden zeundeten zeuden noa hoa doa goaz zoaz zoazte doaz joan
joaten joango nator hator dator gatoz zatoz zatozte datoz eginda eginik
egitea egiteko nabil habil dabil gabiltza zabiltza dabiltza daramat
daramazu darama daramate behar nahi ahal ari ohi omen ote bide honek
horrek hark hauei horiei haiei honen horren haren hauen horien haietan
honetan horretan hartan hauetan horietan hala ni gu zu zuek nik hik guk
zuk zuei neu heu geu zeu geuk zeuk hire beren neure heure geure zeure
noren zertan zertaz nortzuk zeintzuk edota beraz halere hain hainbeste
gainera ordea alegia baizik gainean azpian aurrean atzean ondoan artean
barruan kanpoan aldean inguruan arte gabe bidez buruz kontra ordez aurka
alde ostean aldera berriz agian akaso apika noski ba ezin inon deus
nonbait noizbait aupa egun on arratsalde gabon
""".split())

#: Where the bundled JSON models live.
_MODEL_DIR = Path(__file__).parent / "data" / "langdetect"


def _load_gz(markov_chain_cls, path: Path):
    """Load a gzip markovonnx model; ``load`` takes a file path."""
    with gzip.open(path, "rb") as fh:
        data = fh.read()
    with tempfile.NamedTemporaryFile("wb", suffix=".json", delete=False) as tmp:
        tmp.write(data)
    try:
        return markov_chain_cls.load(tmp.name)
    finally:
        os.unlink(tmp.name)


def _normalize(word: str) -> str:
    """NFC, lowercase, letters only (as in training)."""
    word = unicodedata.normalize("NFC", word).lower()
    return "".join(ch for ch in word if ch.isalpha())


def is_keep_word(word: str) -> bool:
    """Whether *word* is a Basque wordform on :data:`BASQUE_KEEP`."""
    core = _normalize(word)
    return bool(core) and core in BASQUE_KEEP


def _wrap(word: str) -> List[str]:
    return [_BOS] + list(word) + [_EOS]


class MarkovLangDetector:
    """Scores a word under one character Markov model per language."""

    def __init__(self, models: Dict[str, "object"]):
        self._models = models

    @classmethod
    def from_dir(cls, model_dir: Path = _MODEL_DIR) -> Optional["MarkovLangDetector"]:
        """Load the bundled ``<lang>.json.gz`` (or ``.json``) models, or return
        ``None`` when markovonnx or a model file is missing."""
        try:
            from markovonnx import MarkovChain
        except Exception:  # a broken onnxruntime raises OSError or RuntimeError
            return None
        models = {}
        for lang in LANGS:
            gz = model_dir / f"{lang}.json.gz"
            plain = model_dir / f"{lang}.json"
            try:
                if gz.is_file():
                    models[lang] = _load_gz(MarkovChain, gz)
                elif plain.is_file():
                    models[lang] = MarkovChain.load(str(plain))
                else:
                    return None
            except Exception:  # a damaged model must fall back; markovonnx and gzip raise many types
                return None
        return cls(models)

    def score(self, word: str) -> Dict[str, float]:
        """Length-normalized log-perplexity per language (lower = better fit)."""
        seq = _wrap(_normalize(word))
        out: Dict[str, float] = {}
        for lang, mc in self._models.items():
            ppx = mc.perplexity([seq])
            out[lang] = math.log(max(ppx, 1e-30))
        return out

    def detect(self, word: str, margin: float = DEFAULT_MARGIN
               ) -> Tuple[str, Dict[str, float]]:
        """Return ``(lang, scores)``; a foreign language wins only by ``margin``."""
        core = _normalize(word)
        if not core:
            return "eu", {}
        if core in BASQUE_KEEP:
            return "eu", {}
        scores = self.score(word)
        best = min(scores, key=scores.get)
        if best == "eu":
            return "eu", scores
        if (scores["eu"] - scores[best]) < margin:
            return "eu", scores
        return best, scores

    def is_contact(self, word: str, margin: float = DEFAULT_MARGIN) -> bool:
        """Whether *word* is embedded contact-language material (not Basque)."""
        return self.detect(word, margin)[0] != "eu"


@functools.lru_cache(maxsize=1)
def get_detector() -> Optional[MarkovLangDetector]:
    """The cached bundled detector, or ``None`` if unavailable."""
    return MarkovLangDetector.from_dir()
