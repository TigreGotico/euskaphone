"""A tag whose language is not Basque raises ValueError instead of reading as Batua."""
import pytest

from euskaphone import EuskaPhonemizer, is_supported, resolve_lect


@pytest.mark.parametrize("tag", ["fr", "es-ES", "ja", "en-GB", "ar", "xx-zz", ""])
def test_a_tag_that_is_not_basque_raises(tag):
    with pytest.raises(ValueError, match="not a Basque tag"):
        resolve_lect(tag)
    assert not is_supported(tag)


def test_the_phonemizer_raises_for_a_tag_that_is_not_basque():
    with pytest.raises(ValueError, match="not a Basque tag"):
        EuskaPhonemizer(toponyms=False).phonemize_sentence("Kaixo", dialect="fr")


@pytest.mark.parametrize("tag,lect", [
    ("eu", "eu"),
    ("batua", "eu"),
    ("eu-ES", "eu"),
    ("eu-x-unknown", "eu"),
    ("souletin", "eu-x-zuberera"),
    ("vizcaino", "eu-biscayan"),
    ("eu-x-bizkaiera", "eu-biscayan"),
    ("eu-x-lapurtera", "eu-x-lapurdi"),
    ("eu-FR-x-zuberera", "eu-x-zuberera"),
    ("eu-x-nafarra-garaia", "eu-x-nafarra-garaia"),
    ("eu-x-roncal", "eu-x-roncal"),
])
def test_a_basque_tag_keeps_its_lect(tag, lect):
    assert resolve_lect(tag) == lect
    assert is_supported(tag)


def test_basque_output_is_unchanged():
    assert EuskaPhonemizer(toponyms=False).phonemize_sentence("Kaixo mundua") == "kai̯ˈʃo munˈdua"
