# Benchmarks

<!-- agent-hint
covers: which gold sets measure euskaphone, the figures they give and the commands that reproduce them
source: scripts/benchmark.py, scripts/respell_gains.py
generated: no
verify: .venv/bin/python scripts/benchmark.py 2>/dev/null | awk '/PER=0.0000/{split($2,a,"=");n+=a[2]} END{print n}' | diff - <(grep -oP '\d+(?=-row Basque gold)' docs/benchmarks.md)
see: lexicons.md, architecture.md
-->

Run: `python scripts/benchmark.py [--wikipron PATH] [--hitz] [--hitz-overlay] [--contact C]`.
`--contact` sets the code-switch policy for the WikiPron and HiTZ runs. The
default is `none`, the library default.
Every documented figure is a full-set run. `--sample N` scores a
fixed-seed subset instead, for a quick check.

The benchmarks run against the **pure lattice**: the built-in toponym
lexicon is turned off (`EuskaPhonemizer(toponyms=False)`) so every figure
stays a lattice-only floor, not a lexicon-inflated number.

euskaphone drives the shared orthography2ipa lattice, so every figure
measures that lattice, labelled by what it can and cannot claim.

## 1. orthography2ipa eu gold, regression fixture (NOT accuracy)

The 166-row Basque gold orthography2ipa ships (26 sentences for `eu`, 20 for
each of the other seven lects) was
made by the same lattice euskaphone drives, so a pure-lattice transcription
reproduces it exactly.

```
eu, eu-biscayan, … , eu-x-zuberera    PER = 0.0000  (all eight)
```

This proves euskaphone has not perturbed the shared lattice. It says
nothing about closeness to human speech. An engine-pinned gold is
circular.

## 2. WikiPron `eus_latn` (broad), independent word gold

[WikiPron](https://github.com/CUNY-CL/wikipron) holds Wiktionary-derived pronunciations, about 20k entries. WikiPron marks no
stress, so stress is stripped from the hypothesis. The run also scores bare
orthography2ipa `eu` on the same words.

```
n = 20115 (full set)
euskaphone contact=none     PER = 0.1146   word accuracy = 0.2802
euskaphone contact=auto     PER = 0.1171   word accuracy = 0.2756
orthography2ipa eu (bare)   PER = 0.1146   word accuracy = 0.2802
```

The raw output of each run is in
[`benchmarks/wikipron-contact-none.txt`](../benchmarks/wikipron-contact-none.txt) and
[`benchmarks/wikipron-contact-auto.txt`](../benchmarks/wikipron-contact-auto.txt).
They come from `python scripts/benchmark.py --wikipron PATH --contact none` and
`--contact auto`, where `PATH` is the WikiPron `eus_latn` broad file of 20,115 entries.
The `auto` row needs the `langdetect` extra: `uv pip install --prerelease=allow "euskaphone[langdetect]"`.
Without the extra, `auto` gives PER 0.1146 and word accuracy 0.2805. No result file holds that run.

WikiPron writes no spirants either, and the scorer does not strip them.
The eu spec writes the spirant allophones `β ð ɣ` of `/b d g/`
(`laβes̻omoroɾik` against WikiPron `labes̻omoroɾik`), and each one counts as
an error. Part of the PER is therefore notation, not accuracy. No result file
holds the score with `β ð ɣ` folded to `b d ɡ`.

`contact="auto"` routes native words with a foreign look to the Spanish,
French or English lattice. On this list it costs more than it gains, so the
default is `none`.

This is the honest floor for the pure lattice with no lexicon: WikiPron is
proper-name- and loan-heavy and lists multiple valid pronunciations per
entry (only one is matched). This is what the lexicon hook exists to
raise.

## 3. HiTZ/EHU `wikipedia_basque_ipa`, independent cross-engine

The [University of the Basque Country (HiTZ) Wikipedia G2P gold](https://huggingface.co/datasets/HiTZ/wikipedia_basque_ipa), 836k
sentences. The two engines use different conventions (HiTZ `ʂ` for the
coronal sibilants, apostrophe stress), so the comparison folds
`{s̺,s̻,ʂ}→s`, `{ts̺,ts̻,tʂ}→ts` and strips stress before scoring.

```
n = 836491 (full set)   PER (folded) = 0.1474
```

This measures agreement between two independent Basque G2P engines on raw
Wikipedia. Much of the residual is genuine convention difference
(spirantization, embedded-Spanish handling), not error.

### The HiTZ overlay split (circularity guard)

The opt-in HiTZ proper-noun overlay lexicon ([`lexicons.md`](lexicons.md))
draws its keys from *this* set, so grading it here would be circular. With
`--hitz-overlay` the harness activates the overlay **and** excludes every
reference row whose text contains an overlay key, then reports the drop:

```
== HiTZ/EHU wikipedia_basque_ipa (… OVERLAY ACTIVE — split) ==
  n = …   PER (folded) = …
  excluded N row(s) containing an overlay key (circularity guard)
```

Enabling the overlay therefore trades a small proper-noun gain for the
loss of those rows as an independent signal, documented, never silent.

## Comparable tools, measured

All three engines are scored on the full WikiPron `eus_latn` broad set
(20,115 words) under one protocol: Levenshtein over IPA segments (base +
combining marks as one unit), stress and boundary marks stripped, per-word
PER averaged over words. The section 2 figures use a different unit
and average (character-level distance, micro-averaged over total
characters), so they differ from the euskaphone row here. Within *this*
table all engines are scored identically.

```
euskaphone     PER = 0.1009   word accuracy = 0.4298
espeak-ng eu   PER = 0.1704   word accuracy = 0.1750
espyak eu      PER = 0.1704   word accuracy = 0.1750
ahotts-g2p     PER = 0.3360   word accuracy = 0.0003
```

- **[ahotts-g2p](https://github.com/TigreGotico/ahotts-g2p)** (from
  AhoTTS, the EHU TTS front end) covers Standard Batua only. Its output
  keeps AhoTTS's own symbol conventions rather than WikiPron-style IPA, so
  a large share of its distance here is notation, not phonology. Read its
  row as "convention mismatch dominates", not as a 3x error rate.
- **espeak-ng** `eu` is single-dialect and rule-thin, with no
  laminal/apical sibilant contrast.
- **[espyak](https://github.com/TigreGotico/espyak)** is a pure-Python
  port of espeak-ng's rule engine. It scores identically to espeak-ng here
  (to four decimals on all 20,115 words), so its row doubles as a parity
  check of the port.

euskaphone's contribution is eight-lect coverage, sourced vigesimal
numerals, and code-switch nativization, over a lattice shared across the
Iberian family.

---
[← Architecture](architecture.md) · [Index](index.md)
