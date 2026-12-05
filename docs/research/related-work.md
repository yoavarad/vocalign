# Related work: singable song translation (English to Hebrew)

First pass, 2026-12-05. Based on web search summaries only; no paper has been read in full yet. Verify numbers against the papers before relying on them.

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

- Not yet searched or verified: other Hebrew diacritization models (for example Nakdimon), local Hebrew-to-English translation (for example OPUS-MT), singing note extraction (for example ROSVOT, SOME), beat tracking, and aligners for separated vocals (for example the MMS forced aligner).
- Hebrew right-to-left display in karaoke players is unverified.

- The first search pass found no Hebrew singable-translation work. Needs a targeted search, including Israeli theses and translation studies (for example Low's "Pentathlon Principle").
- Hebrew forced alignment and Hebrew singing datasets not yet searched.
