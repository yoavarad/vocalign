# Related work: singable song translation (English to Hebrew)

First pass, 2026-12-05, from web search summaries. Second pass, also 2026-12-05: GagaST, Songs Across Borders, MAVL, the evaluation framework, the K-pop paper, Phonikud, ReNikud and (on 2026-12-06) Chiu et al. 2026 have now been read in full. Notes, metric formulas and baselines are in [`papers.md`](papers.md). The other entries are still from summaries only.

## Singable lyric translation and generation

| Paper | Relevance |
|---|---|
| [Automatic Song Translation for Tonal Languages](https://aclanthology.org/2022.findings-acl.60.pdf) (ACL Findings 2022) | Decoding-time melody constraints (GagaST, English to Mandarin). Reports a trade-off between melody alignment and BLEU. |
| [Songs Across Borders](https://arxiv.org/abs/2305.16816) (2023) | Prompt tokens control syllable length, end rhyme, word boundaries (English to Chinese). Five criteria: singability, rhythm, rhyme, naturalness, sense. |
| [MAVL](https://arxiv.org/pdf/2505.18614) (2025) | Multilingual lyrics benchmark; syllable-constrained LLM pipeline with iterative refinement. |
| [Computational evaluation framework for singable lyric translation](https://arxiv.org/pdf/2308.13715) (2023) | Metrics such as syllable count distance and phoneme repetition. |
| [K-pop lyric translation](https://arxiv.org/pdf/2309.11093) (2023) | Dataset and analysis of human lyric translations. |
| [LOAF-M2L](https://arxiv.org/pdf/2307.02146) (2023) | Melody-to-lyric generation; stressed syllables on prominent notes. |
| [Unsupervised melody-to-lyric generation](https://assets.amazon.science/13/0e/367e3dd44909abca8c79e5262924/unsupervised-melody-to-lyric-generation.pdf) | Melody compiled into decoding constraints, no aligned data needed. |
| [Sing it, Narrate it](https://arxiv.org/abs/2410.22066) (Findings of EMNLP 2024) | Musical lyrics translation; MAVL takes its β=2 penalty for too many syllables from this paper. Not read yet. |
| [Translate the Beauty in Songs](https://arxiv.org/abs/2303.15705) (2023) | Joint melody alignment and lyric translation. Not read yet. |
| [IPA-Verified Singable Lyrics Translation with LLM Agents](https://aclanthology.org/2026.findings-emnlp.1174/) (Findings of EMNLP 2026) | LLM agents check syllable counts and rhyme with IPA tools, then revise. The main evaluation is English to Chinese (n=100); Spanish and Japanese are small transfer tests (n=30 each). The closest precedent for our approach 1. Read in full; see `papers.md`. |

## Hebrew phonology tooling

| Resource | Relevance |
|---|---|
| [Phonikud](https://github.com/thewh1teagle/phonikud) ([paper](https://arxiv.org/abs/2506.12311)) | Open Hebrew grapheme-to-phoneme with stress prediction. Formal register. |
| [ReNikud](https://arxiv.org/pdf/2606.20179) (2026) | Audio-supervised Hebrew grapheme-to-phoneme; compares against Phonikud. |

## Audio and alignment (later phases)

| Paper | Relevance |
|---|---|
| [PolySinger](https://arxiv.org/pdf/2407.14399) | Singing-to-singing translation pipeline, English to Japanese. |
| [SongTrans](https://arxiv.org/pdf/2409.14619) | Joint lyric and note transcription and alignment. |

## Open gaps

Searched 2026-12-05. The queries used and the results are in `papers.md`, section "Open gaps".

- **Hebrew singable translation:** none found, either computational or in translation studies, including Hebrew-language and Israeli-university web queries. This is not yet confirmed for a benchmark claim: OpenAlex, RAMBI and the Israeli university repositories have not been searched.
- **Hebrew singing datasets:** none found; there are only Hebrew speech corpora and a text-only lyrics set.
- **Hebrew forced alignment:** MMS_FA needs romanized text, and Hebrew support is not confirmed. It is not needed in phase A, because phase A aligns the English lyrics.
- **Nakdimon and DictaBERT:** verified as Phonikud baselines. Both are weaker on G2P because they predict no stress.
- **OPUS-MT he-en:** exists (CC-BY-4.0, about 0.2B parameters); the scores are from the model card, not a paper.
- **ROSVOT and SOME (note extraction), Beat This! (beat tracking):** they exist; their details come from search summaries only.
- **Still open:** Hebrew right-to-left display in karaoke players. This needs the render test, not a search.
