# Paper notes: singable song translation and Hebrew phonology

Read 2026-12-05 for step 0 research. Section 8 (Chiu et al.) was added on 2026-12-06 after review. Each paper was downloaded as a PDF and read in full from extracted text.

Markers:
- **(verified)**: read in the paper itself.
- **(unverified)**: from a search summary, a web page, or a table cell the text extraction garbled. Check before relying on it.

Some tables did not survive text extraction (GagaST Table 2, Songs Across Borders Table 9, K-pop Table 5). Numbers from those tables are given only where the paper's own text repeats them, or where the column order can be recovered without doubt.

---

## 1. GagaST: Automatic Song Translation for Tonal Languages

Guo, Zhang, Zhang, He, Zhang, Xie, Boyd-Graber. Findings of ACL 2022, pp. 729-743. https://aclanthology.org/2022.findings-acl.60.pdf. **Read in full (verified).**

**Task and criteria (verified).** English to Mandarin. The input is a melody aligned to the English syllables. Each source syllable *i* has a list of note pitches *p_i* (in semitones), their durations *d_i* (in quarter notes), and *r_i*, the length of the rest before it. This is close to our slot. The paper names three criteria: preserve meaning, singability (Low 2003: "phonetic compatibility of translated lyrics and music") and intelligibility.

**Method (verified).**
- A transformer (12+12 layers) is pre-trained on WMT news, monolingual lyrics with BART denoising, and 140K non-singable English-to-Mandarin lyric line pairs from lyricstranslate.com.
- Domain tags and a length tag `[LEN$i]` (from Lakew et al. 2019) control output length.
- At decode time, each beam step adds `λ_inter·log S_inter + λ_intra·log S_intra + λ_R·log S_R` to the log-probability (Eq. 4). They chose λ_inter=0.5, λ_intra=1.0 and λ_R=1.5 by watching how BLEU falls on the validation set.
- They map either one target syllable per source syllable ("syllable-to-syllable") or one per note ("note-to-syllable"). A dynamic note-to-syllable mapping is left to future work (footnote 6). That mapping is our bends.

**Scores (verified definitions).**
- S_intra (Eq. 1): 1 if the shape of a multi-note group (level, rising, falling and so on, from a quadratic fit) matches the syllable's tone; otherwise ε.
- S_inter (Eq. 2): 1 if the pitch direction between consecutive syllables *of the same word* matches an allowed tone transition; otherwise ε.
- S_R, the rest score (Eq. 3):
  - 1.0 if there is a rest and punctuation follows y_{i-1};
  - 1.0 if there is no rest;
  - P_seg if there is a rest without punctuation, where P_seg is the probability of a word boundary from the Jieba segmenter;
  - ε otherwise (a rest inside a word).
- Each score is normalised by length: s = Σ S_i / L_i (Eq. 5).
- Length: the number of output lines that are longer or shorter than the target, and their average error ratio Δl_i / L_i.
- Meaning: BLEU against non-singable prose translations.

**Results (verified where stated in text).**
- The text says that full GagaST "almost doubles the pitch contour alignment score" (verified). The Table 2 caption says inter-syllable pitch alignment has the largest effect of the constraints (verified).
- BLEU cost, from Table 2 as far as the garbled cells can be read (**unverified** cell values):

  | Mapping | No constraints | Full GagaST | Inter-syllable only | Rest only | Intra-syllable only |
  |---|---|---|---|---|---|
  | Note-to-syllable | 24.0 | 16.9 | 16.8 | 23.8 | - |
  | Syllable-to-syllable | 22.1 | 15.9 | 15.8 | 21.6 | 21.6 |

  Nearly all of the BLEU loss comes from the inter-syllable tone/pitch constraint, which does not apply to Hebrew. The rest constraint alone costs little: 0.2-0.5 BLEU, and the text says "the REST constraint does not affect the BLEU". So GagaST is weak evidence about what a Hebrew decode-time constraint (syllables, stress, word boundaries) would cost.
- Footnote 8: BLEU does not correlate with human judgement. Three official Disney Mandarin translations score lower BLEU (12.3) than worse automatic ones. (verified)
- Human evaluation (Table 3, verified): 5 music students, 5 songs, first 10 lines each, 1-5 scale, sung from sheet music. Without constraints → with constraints:
  - sense 3.5 → 3.3
  - style 3.4 → 3.4
  - listenability 3.2 → 3.3
  - intelligibility 3.5 → 3.7

**Data (verified).** 50 songs with open sheet music, aligned by hand: 20 for validation (464 lines) and 30 for test (713 lines). The paper states that code and data are at https://github.com/GagaST (not checked).

**What we reuse.**
- The rest score S_R is the soft form of our rule "no word crosses a phrase boundary". We use the hard form.
- Their input representation (pitches, durations, rest before each syllable) is evidence for our slot design.
- Constraint scores added at decode time are the published precedent for our 5b. The meaning cost GagaST measured comes mostly from tone alignment, so it says little about 5b's cost for Hebrew.
- Tone alignment does not apply to Hebrew.

---

## 2. Songs Across Borders: Singable and Controllable Neural Lyric Translation

Ou, Ma, Kan, Wang. ACL 2023, arXiv 2305.16816. **Read in full (verified).**

**Criteria (verified).** Low's (2003) "Pentathlon Principle": singability, rhythm, rhyme, naturalness and sense (their Table 1). They make these into controls:
- rhythm → the number of syllables;
- rhyme → the end-rhyme class;
- singability → "necessary word boundaries";
- naturalness → back-translation of target-side monolingual lyrics;
- sense → large-scale pre-training.

The paper argues against strictly keeping stressed-syllable positions, because stress belongs to stress-timed languages and English to Chinese goes into a syllable-timed one (verified). It suggests that stress-timed target languages can put a stressed syllable on a highlighted note instead (footnote 3, verified).

**Method (verified).**
- mBART-50 is fine-tuned on back-translated monolingual Chinese lyrics (2.7M sentences), then on 102K parallel lyric lines from lyricstranslate.com.
- The controls are prompt tokens:
  - `len_i` for the syllable count, best as an encoder prefix;
  - `rhy_j` for the rhyme class (14 Chinese rhyme classes plus `rhy_0` = none), best as a decoder prefix;
  - `bdr` for word boundaries: one token per syllable, `bdr_1` = a boundary is required after this syllable, `bdr_0` = don't care. Best as an encoder prefix.
- Necessary boundaries come from the music: musical pauses, and positions just before highlighted notes (downbeats, high notes). The aim is that no word spans a pause and that no highlighted note lands on the 2nd or a later syllable of a word.
- In training, boundary prompts are random samples of the reference's real word boundaries.
- **Reverse-order decoding.** Generate the line from the end, so the rhyme word comes first. This is Low's trick of translating the last word first.
- **Paragraph rhyme ranking.** Take the first reverse-decoding step with `rhy_0`, sum the end-word probabilities within each rhyme class, sum over the paragraph's lines and apply softmax. This picks the rhyme class that fits the whole section best.

**Metrics (verified definitions).**
- LA (length accuracy) = share of outputs whose syllable count equals the length constraint.
- RA (rhyme accuracy) = share of outputs whose end word is in the required rhyme class.
- BR (boundary recall) = share of the required boundary positions that are word boundaries in the output (found with the Jieba tokenizer).
- Also SacreBLEU and TER.
- Two test settings:
  - "tgt-const": constraints taken from the reference;
  - "src-const": length and boundaries from the source, rhyme sampled. This is the realistic one.

**Results (verified, Table 2).** Final model vs baseline.

| Setting | BLEU | TER | LA | RA | BR |
|---|---|---|---|---|---|
| tgt-const | 21.71 → 30.69 | 70.04 → 49.72 | 20.54 → 99.85 | 37.49 → 99.00 | 62.28 → 95.52 |
| src-const | - | - | 18.15 → 98.25 | 8.04 → 96.53 | 55.88 → 89.77 |

- Prompt control beats changing beam scores ("biased decoding") on both control and text quality. Word-boundary control (Table 7, tgt-const): BLEU 27.21 with prompts vs 17.19 with biased decoding; LA 99.77 vs 87.14. (verified)
- Biased decoding on rhyme tends to put a rhyming end word that does not fit the rest of the sentence (verified, App. C.3).
- Human evaluation: 5 students with music backgrounds on the same 5 songs as GagaST. The text reports that the Singable Translation Score (STS, an overall rating per paragraph) is 75.0% above the baseline and 20.2% above GagaST. (verified from the text; the Table 9 cells were garbled)
- The ablation text reports:
  - rhyme control adds to overall quality (+0.22) but costs sense (-0.24) and naturalness (-0.31);
  - length control is the base of music-lyric compatibility (+1.57).
- Inter-rater ICC: 0.78 to 0.87 (verified).
- Rating rubric (verified, App. E): "music-lyric compatibility" is scored on syllable alignment plus "word boundary conflicts":
  1. a pause inside a word;
  2. the 2nd or a later syllable of a word on a highlighted note.

  Our design checks the same two things: phrase boundaries and stress clashes.

**What we reuse.**
- BR, as an automatic metric for our phrase-boundary rule.
- Reverse-order thinking about rhyme ("end word first"), as a prompt strategy for our local model.
- Ranking rhyme classes per section, as a way to choose which rhyme sound a section aims for before generating.
- **Caution for 5b:** prompt control needs fine-tuning, which is a non-goal for us. The evidence here is that decode-time biasing hurts fluency. 5b must be compared against 5a with that risk in mind.

Code (stated, not checked): https://github.com/Sonata165/ControllableLyricTranslation.

---

## 3. MAVL: Multilingual Audio-Video Lyrics Dataset for Animated Song Translation (SylAVL-CoT)

Cho, Kim, Lee, Yu. arXiv 2505.18614 (v5, 1 Jun 2026). **Read in full (verified).**

**Data (verified).**
- 228 English animated-film songs with official dubbed singable lyrics: Spanish (201 songs), French (158), Japanese (138), Korean (133).
- Aligned by hand per section and line, with audio and video clips cut by line using stable-ts (Whisper).
- No Hebrew.
- The paper states that code is at k1064190/MAVL and the dataset at NoeName/MAVL (not checked).

**Method (verified).** No fine-tuning. Gemini 2.0 Flash (and 2.5 Flash) is prompted with a chain of thought:
1. split the source line into syllables, using the audio and the given true syllable count;
2. write a target-language syllable list using the video context, keeping the count, trying to keep rhyme, and allowed to paraphrase aggressively;
3. check and refine until the count, flow, rhyme and meaning work;
4. output JSON.

The full prompts are in App. F (Tables 15-17). The plain "syllable-constrained" prompt (Table 16) only gives the true syllable count and says "match as closely as possible". Translation is line by line; the limitations section names section-level translation as future work.

**Metrics (verified definitions).** *c* is the reference syllable count (from the English, or from the official dub) and *c_pred* is the output's count.
- **Syllable Error (Eq. 1):** SE = c − c_pred if c ≥ c_pred; β·(c_pred − c) if c < c_pred. β = 2, following Ye et al. 2024, so too many syllables costs twice as much as too few.
- **Syllable Count Distance (Eq. 2, from Kim et al. 2024):** SCD = ½·(|c − c_pred|/c + |c − c_pred|/c_pred).
- **Error rate:** share of lines whose count differs from the reference.
- **Sense:** cosine similarity of multilingual sentence embeddings between the output and the reference. The paper names the model only as "mpnet-base-v2", not the exact checkpoint. MiniLM and BERTScore appear in App. C.
- **"Naturalness":** Levenshtein distance between the IPA of the output and of the reference. This is a weak proxy, and we do not adopt it.
- Syllables are counted per language with Epitran IPA plus a language-specific syllabifier (Table 21).

**Results (verified, Table 3 "Human Expert" row = official dub vs English).** Even professional singable dubs often do not match the English syllable count:

| | ES | FR | KO | JA |
|---|---|---|---|---|
| Error rate (share of lines with a different count) | 0.587 | 0.455 | 0.353 | 0.607 |
| SCD | 0.115 | 0.098 | 0.141 | 0.096 |

- SylAVL-CoT (Gemini 2.5) reaches error rates of 0.23-0.60 and an SE of 0.66-2.5 against English. This is the lowest among the machine systems. The human-dub row is not a ceiling here: the dubs depart from the English count on purpose. SylAVL's SE is below the dubs' in ES, FR and KO, and above it in JA.
- The chain of thought plus refinement cuts SE sharply compared with a plain constrained prompt. Gemini 2.0 against English, SE 3.585 → 0.976 (ES) and 6.257 → 2.026 (JA) (Table 8, verified). Qwen2.5-72B and GPT-4o gain less.
- Semantic similarity to English falls as the syllable fit improves (ES MPNet: Google 0.905 vs SylAVL 0.760), while similarity to the human dub stays about the same.
- User study (N=10 native speakers per language): SylAVL-CoT has the best overall quality in every language. Singability in Korean: 4.32 vs 3.88 for the human dub (verified, Table 9).
- Cost line, verbatim: "about $400K total for Gemini 2.0 Flash" for about 20,000 API calls. This is very likely a typo in the paper.

**What we reuse.**
- SE with β=2 and the error rate, as syllable metrics.
- The Table 16 prompt as the template for our "plain-prompt baseline" (same model, told the syllable counts, no filter).
- The Table 15 chain of thought as one prompt design for approach 1.
- The "human expert" mismatch rates are evidence for our bends. They also suggest our hard count rule will be stricter than professional practice (see Implications).

---

## 4. A Computational Evaluation Framework for Singable Lyric Translation

Kim, Watanabe, Goto, Nam. ISMIR 2023, arXiv 2308.13715. **Read in full (verified).**

**Data (verified).** 162 songs with singable English, Japanese and Korean versions (109 K-pop, 23 animation, 13 J-pop, 10 theatre), aligned by line and section. They are compared with non-singable lyricstranslate.com translations (3,642 songs). The paper does not say whether this dataset is public.

**Metrics (verified definitions).**
- **Line syllable count distance (Eq. 1):** Dis_syl(X, X̃) = 1/(2n) · Σ_i ( |syl(x_i) − syl(x̃_i)|/syl(x_i) + |syl(x_i) − syl(x̃_i)|/syl(x̃_i) ).
  - Singable translations: 0.09-0.17.
  - Non-singable: 0.20-0.74 (Table 2).
- **Phoneme distinct-2 (Eq. 2):** pho(X_i) = number of unique phoneme bigrams / total phoneme bigrams in section X_i, with `<eos>` added at the end of each line. Lower values mean more repetition. Worked example: "twinkle twinkle little star" → 17/23 = 0.74. Acoustically close vowels are merged first, per language.
- **Phoneme repetition similarity (Eq. 3):** Sim_pho = Spearman correlation between the pho values of corresponding sections in the source and the translation. Singable 0.69-0.97, non-singable 0.48-0.78 (Table 4).
- **Musical structure distance (Eqs. 4-5):**
  - diss(X_i, X_j) = pho(X_i ++ X_j) + |pho(X_i) − pho(X_j)|;
  - Dis_mus = (1/m²) Σ_{i,j} (diss(X_i, X_j) − diss(X̃_i, X̃_j))².
- **Section-wise semantic similarity (Eq. 6):** Sim_sem = Σ_i (n(X_i)/n) · sts(X_i, X̃_i). Here sts is the cosine similarity of sentence embeddings (all-MiniLM-L6-v2, after Google-translating non-English text into English), weighted by the section's share of lines.

**Findings (verified).**
- Singable translations keep meaning by section, not by line. Line-wise similarity is 0.40-0.53 and section-wise 0.54-0.63, against 0.64-0.78 and 0.72-0.81 for non-singable (Table 8).
- Meaning often moves between lines.
- Japanese and Korean use grammatical-ending repetition where English uses rhyme.
- A section's level of phoneme repetition carries over into a singable translation.
- The paper notes that melodies are commonly tweaked to fit small changes in syllable count.

**What we reuse.**
- Dis_syl as our "syllable-count distance".
- Sim_sem (section-weighted) as the base of the story score. It supports the design's choice to judge story per section and to let meaning move between lines.
- Sim_pho, possibly, as a rough automatic hint for "vibe" (repetition level per section) in the research track.

---

## 5. K-pop Lyric Translation: Dataset, Analysis, and Neural-Modelling

Kim, Jung, Jeong, Nam. LREC-COLING 2024, arXiv 2309.11093 (v4). **Read in full (verified).**

**Data (verified).**
- 1,000 songs (886 K-pop, 62 animation, 34 theatre) with singable Korean and English versions, aligned by hand per line and section.
- 65.2% of the English versions are unofficial singable translations by YouTubers.
- The paper states that the dataset is at github.com/havenpersona/lt_dataset; lyrics are provided by API or URL, not as text.
- Automatic alignment by syllable count fails because melodies are routinely changed to fit different counts, and because non-word sounds ("yeah" vs "yeah yeah") differ between versions.

**Analysis (verified).**
- In K-pop, 30.2% of lines are entirely English and 20.7% are mixed.
- Lines kept in English inflate line-wise similarity. Without them, line-wise similarity falls to 0.30 while section-wise similarity stays at 0.56.
- Phoneme repetition, measured as Pho_deg = mean pho over sections and Pho_var = standard deviation of pho over sections, carries over from original to translation (Table 3).

**Method and results (verified).**
- Marian transformer, trained in three steps: 500K general pairs, then 10K machine-translated lyrics, then fine-tuning on the singable dataset.
- `<SYL_s>` tokens give target syllable counts. There are line-wise and section-wise variants.
- The text states that fine-tuning on singable data cuts SCD from 0.45 to 0.23 and error rate from 0.78 to 0.73 (section-wise, no `<SYL>`). `<SYL>` tokens cut them further.
- Section-wise semantic similarity (Sem_sec, the same formula as Sim_sem) falls as syllable fit improves.
- An NSP score (fine-tuned BERT next-sentence prediction over consecutive output lines) is higher for section-wise models. Translating a whole section at once gives more coherent lines.
- Error rates stay high even with `<SYL>`, because English token counts do not map to syllables reliably.
- Specific Table 5 cells are **(unverified)** (garbled extraction).

**What we reuse.**
- SCD and the error rate (the same as Kim 2023 and MAVL).
- The NSP-style coherence check, as an optional research-track metric.
- Support for the design's section-level translator interface (whole-section drafts).
- Support for "kept text": untranslated words and non-word singing are common in real singable translations.

---

## 6. Phonikud: Hebrew grapheme-to-phoneme (G2P) for TTS

Kolani, Melichov, Calev, Alper. arXiv 2506.12311 (revised version, which cites 2026 models). **Read in full (verified).**

**Method (verified).**
1. A frozen DictaBERT-large-char-menaked diacritizer (about 300M parameters) plus a small trained MLP head. The head predicts three extra marks:
   - non-final stress (a superscript angle);
   - **vocal shva** pronounced /e/ (a subscript line);
   - the end of a prefix such as ve- or ha- (a vertical bar).
2. A rule-based finite-state step with dictionary lookup turns the marked text into IPA, with a stress mark before the stressed vowel.

Training labels: 5M lines of IsraParlTweet labelled automatically with Dicta's morphology API. The 1K most frequent word types were corrected by hand.

**Benchmark (verified, Table 1).** ILSpeech, about 2 h of studio Hebrew speech from 2 speakers with expert IPA. 100-sample subset.

| System | WER | WER ignoring stress | CER | Exact match |
|---|---|---|---|---|
| Phonikud | 17.4 | 12.2 | 3.8 | 17.0 |
| DictaBERT (default stress) | 39.5 | 25.6 | 8.3 | 2.0 |
| Nakdimon (default stress) | 40.5 | 27.2 | 8.7 | 2.0 |
| Gemini 3.1 Pro | 13.9 | 11.8 | 2.8 | 16.0 |
| Claude Opus 4.6 | 25.3 | 19.0 | 5.1 | 10.0 |

eSpeak NG and CharsiuG2P are nearly unusable for Hebrew (100% WER).

Stress in TTS output on 250 sentences with tricky stress: word error 3.2% with Phonikud vs 6.6% for Robo-Shaul (Table 3, verified).

**Limitations stated in the paper (verified).** It inherits the formal written register from the diacritizer. Example: formal /sigrˈi/ vs informal /sgerˈi/ for סגרי.

**Our inference (not stated in the paper).** The paper describes no syllable-boundary output, and its pipeline produces one IPA reading per input. **The design needs every allowed syllabification**, so the phonology part must build the optional ones itself, for example from shva and hataf positions.

**Tool facts (unverified; from the GitHub README, not the paper).**
- License: CC BY 4.0.
- Install: `pip install phonikud phonikud-onnx`, with an int8 ONNX model.
- API: `Phonikud(...).add_diacritics(text)` then `phonikud.phonemize(...)`.

**What we reuse.** A candidate for the Hebrew phonology part. It is small and runs on the CPU next to the generator on the GPU. The marked nikud (stress, vocal shva, prefix bar) gives the information for syllables, stress position, and which syllables are optional.

---

## 7. ReNikud: Audio-Supervised Hebrew Grapheme-to-Phoneme Conversion

Melichov, Kolani, Alper. arXiv 2606.20179 (IEEE SLT 2026 per the project page). **Read in full (verified).**

**Method (verified).**
- Pseudo-labels come from about 1.7K hours of Knesset audio, run through two ASR models: the ivrit.ai Whisper-large-v3-turbo for Hebrew text, and a Whisper fine-tuned to output IPA (2.4% CER on ILSpeech test).
- A finite-state aligner maps each Hebrew letter to a (consonant, vowel, stress) triplet. Word-final ח with patah gnuva gets a special /aχ/ vowel. Silent letters get ∅. This yields 1.52M aligned sentences.
- A "pseudo-vocalization" model: a DictaBERT-large-char encoder with three per-letter heads:
  - consonant: 25 or ∅;
  - vowel: 5, ∅ or /aχ/;
  - stress: yes or no.
- Constrained decoding:
  - each letter can only take its possible consonants;
  - **exactly one stress per word**.

**Benchmark: MILIM (verified).**
- 11 categories, about 150 sentences each: gender, homographs, slang, colloquial, rare phonemes, foreign, acronyms, penultimate stress, minimal stress pairs, names, plus the ILSpeech test set.
- 3,110 target words.
- Part of it was written with Gemini 3.1 Pro and checked by hand.
- Results, ReNikud vs Phonikud (WER / CER %, Table III):

| | ReNikud | Phonikud |
|---|---|---|
| Overall (macro) | 34.9 / 9.8 | 52.0 / 16.0 |
| Micro | 24.3 / 6.6 | 35.6 / 10.6 |
| Penultimate stress | 19.9 / 3.6 | 42.4 / 9.1 |
| Colloquial | 53.6 / 9.3 | 91.4 / 20.8 |
| Slang | 37.8 / 11.2 | 59.0 / 20.6 |
| Minimal stress pairs | 27.3 / 10.4 | 30.7 / 11.1 |
| ILSpeech test | 11.6 / 3.0 | 16.2 / 4.1 |

- ReNikud gives the spoken forms: וּמשפחה → /vemiʃpaχˈa/ where Phonikud and Gemini give the formal /umiʃpaxˈa/. The paper explains that diacritics reflect formal rules: וּבדרך is formally /uvadˈeʁeχ/ but spoken /vebadˈeʁeχ/.
- A native-speaker check (9 raters, 150 pairs) prefers the informal variants: CMOS +0.87, p < 0.001.

**Limitations (verified).**
- ASR label noise.
- The aligner drops strongly informal forms (for example אכתוב said as /jixtov/).
- The training audio is parliamentary speech.

**Release (unverified).** The project page links code at github.com/thewh1teagle/renikud and pseudo-labelled data on Hugging Face. Whether model weights are released, and under what license, was not stated on the page.

**What we reuse.** The other candidate for the Hebrew phonology part, and probably a better fit for our default register (modern everyday lyric):
- it predicts spoken forms (ve- rather than u-);
- it handles penultimate stress, which matters for stress clashes;
- it has one stress per word by construction.

Like Phonikud, it gives one reading. This is our inference from the architecture, which has one argmax per head; the paper does not discuss it. Optional syllables (a vocal shva sung or dropped) are not listed and must be built by us. The choice between the two tools belongs to the sound-tool step, where both should be run on our ~50 hand-checked lines.

---

## 8. IPA-Verified Singable Lyrics Translation with LLM Agents ("BLT Skills")

Chiu, Cheng, Lee (National Taiwan University). Findings of EMNLP 2026, pp. 24826-24841. https://aclanthology.org/2026.findings-emnlp.1174.pdf. **Read in full (verified),** except the last pages of the appendix (qualitative examples and cost tables), which I skimmed only.

**Method (verified).** A Claude orchestrator (Haiku 4.5, Sonnet 5 or Opus 5, run through the Claude Code CLI) uses "Agent Skills": SKILL.md instructions plus deterministic Python scripts for syllable counting, IPA, rhyme scheme, syllable pattern and validation.
1. The agent extracts the constraints from the source with the scripts: per-line syllable counts, the rhyme scheme, and per-word syllable patterns.
2. It translates all lines, checking with the counter as it goes.
3. It refines line by line until the count is exact, with up to 10 tries, keeping the closest attempt.
4. A final validator checks counts and the rhyme scheme. Lines that break the scheme are rewritten with their counts kept.

Other details:
- Syllables are counted as IPA vowel nuclei from eSpeak-NG via Phonemizer; diphthongs count as one. For Chinese, one Han character is one syllable.
- Rhyme ending: the IPA from the last vowel nucleus to the end of the line. Two lines rhyme if their endings are exactly equal.
- The syllable pattern is used only as soft guidance and is not scored.
- The paper states the code is open (Apache-2.0) at github.com/guan404ming/blt-skills (not checked).

**Evaluation (verified).**
- **Main evaluation: English to Chinese.** 100 windows of 5 consecutive lines from the public test split of Songs Across Borders' corpus. Windows do not respect song or stanza boundaries.
- **Small transfer tests:** English to Spanish and English to Japanese, n=30 each, Haiku only. Japanese is counted in morae.
- Conditions:
  - Vanilla: a plain prompt, no tools;
  - Prompt-only: the same workflow with every tool denied, so the LLM counts syllables itself;
  - BLT: the full pipeline;
  - CLT: the supervised Songs Across Borders model, given the same targets.

**Metrics (verified definitions).** s and s′ are the source and translation syllable-count sequences.
- **SER** = Lev(s, s′) / max(|s|, |s′|), an edit distance over the sequence of per-line counts. It also catches dropped or added lines.
- **SCRE** = (1/n) Σ_i |s_i − s′_i| / s_i.
- **ARI:** the Adjusted Rand Index between the source and translation rhyme schemes, each treated as a clustering of lines. 1 = the same grouping; 0 = chance. It does not depend on label names, so AABB vs BBAA scores 1.
- **CCVO distance:** from Štěpánková & Rosa 2025, used as an external check of singability. It is a normalised Levenshtein distance over per-syllable consonant-cluster and vowel-openness labels.

**Results (verified, Table 3, English to Chinese, completed items).**

| System | SER | SCRE | ARI |
|---|---|---|---|
| Vanilla | 0.79-0.80 | - | 0.26-0.34 |
| Prompt-only (Haiku) | 0.234 | - | 0.518 |
| BLT (Haiku / Sonnet / Opus) | 0.008 / 0.008 / 0.000 | - | 0.990 / 0.996 / 1.000 |
| CLT | 0.284 | 0.033 | 0.422 |

- Some items produced no output (API content filter, or the model declining copyrighted lyrics). Scoring those as failures, BLT's SER is 0.018-0.110.
- Ablations:
  - with the deterministic counter alone, SER is 0.006;
  - hiding the rhyme scheme drops ARI to 0.250.
- Semantic cost relative to Vanilla: 0.022-0.064 COMET.
- Human A/B test: 6 raters, 10 items. BLT is preferred in 93% of judgments. Singability MOS 4.38 vs 3.00 for Vanilla.
- Transfer tests: Spanish SER 0.000 and ARI 1.0; Japanese SER 0.013 and ARI 0.615.
- No Hebrew.

**What we reuse.**
- This is the closest published precedent for approach 1 (cloud LLM generates, our code checks and re-asks). Its finding that LLMs cannot count syllables in the prompt supports the design: our checker is code.
- **ARI as a candidate rhyme metric.** It measures whether the Hebrew keeps the English rhyme grouping. It complements our graded rhyme score and dropped-rhyme count.
- SER/SCRE as further syllable metrics.
- eSpeak-NG is not usable for our syllable counts: Phonikud reports 100% WER for eSpeak NG on Hebrew. A Hebrew port would need our phonology part as the counter.

---

## Open gaps: searches and results

All searches were run 2026-12-05 through the web search tool. They show what was found, not that nothing exists.

| Gap | Searches used | Result |
|---|---|---|
| **Hebrew singable translation, computational** | "singable translation English to Hebrew songs automatic lyrics translation"; "lyrics translation Hebrew melody constrained generation LLM syllable stress" | **No Hebrew work found.** All hits were English↔Chinese, Korean, Japanese, Spanish or French. None of the seven papers above covers Hebrew. The search did turn up two new related works (see "Not read yet"). |
| **Hebrew song translation, translation studies (incl. Israeli)** | "Hebrew song translation translation studies singability musicals Israel"; "\"into Hebrew\" song lyrics translation article journal rhyme rhythm translator analysis" (extended); the Hebrew-language query "תרגום שירים לעברית מחקר זמירות התאמה למנגינה תרגום מושר" (song translation into Hebrew, research, fitting to melody, sung translation); "Hebrew dubbing Disney songs translation analysis thesis Bar-Ilan OR Tel Aviv University singable" | **No peer-reviewed study on singable translation into Hebrew found.** Hits: journalism on Hebrew stage versions (Sound of Music, Les Misérables, School of Rock, Frozen voices). One Jewish Chronicle profile in which a translator is reported to say Hebrew has very few one-syllable words, so a short English line can need about double the syllables (**unverified**, search summary only). Hebrew-language musicology on word and melody in Israeli song (Hebrew University; Zmora-Cohen 1982), not about translation. Dubbing-singability theses for Arabic, Greek, Finnish, Persian and Italian, but none for Hebrew. Low's Pentathlon is applied to many languages (Songs Across Borders lists Afrikaans, Spanish, Cantonese and others), but not Hebrew in what was found. |
| Hebrew singing datasets | "Hebrew singing voice dataset lyrics alignment corpus" | None found. There is a text-only Hebrew lyrics set on Hugging Face (dmorrigan/Hebrew_lyrics_40k, access-gated, **unverified**) and Hebrew speech corpora (ivrit.ai, HebDB, ILSpeech), but no singing. |
| Hebrew forced alignment | "MMS forced aligner Hebrew support torchaudio uroman romanization heb" | Not confirmed for Hebrew. torchaudio's MMS_FA needs romanized text (uroman), and the API is deprecated from torchaudio 2.8 (**unverified**, search summary of the tutorial). **Note:** phase A aligns the *English* lyrics to the English vocals, so Hebrew alignment is only needed in phase B. |
| Other Hebrew diacritizers | Covered by the Phonikud paper | Nakdimon (Gershuni & Pinter, NAACL Findings 2022) and DictaBERT are verified as baselines in Phonikud Table 1. Both are worse than Phonikud on G2P because they lack stress. |
| Local Hebrew-to-English translation | Hugging Face card for Helsinki-NLP/opus-mt-tc-big-he-en (fetched) | It exists: CC-BY-4.0, transformer-big, about 0.2B parameters, released 2022-03-13; BLEU 53.8 on Tatoeba and 44.1 on FLORES-101 devtest (**unverified**, read through a page summary, not in a paper). Small enough to run on the CPU for back-translation. |
| Singing note extraction | "ROSVOT singing voice note transcription; SOME singing-oriented MIDI extractor" | ROSVOT (arXiv 2405.09940, github RickyL-2000/ROSVOT) and SOME (github openvpi/SOME, MIT, beta) both exist (**unverified**, search summary). |
| Beat tracking | "beat tracking downbeat open source 2025 beat_this madmom comparison" | Beat This! (ISMIR 2024, PyPI `beat-this`) is described as state of the art. madmom's DBN may be licensed for non-commercial use only (**unverified**, search summary). |
| Hebrew right-to-left display in karaoke players | Not searched | This needs the render test in build order step 0, not a literature search. |

**Hebrew gap: none found; not yet confirmed for a benchmark claim.** The searches above found no computational or translation-studies work on singable translation into Hebrew, and no Hebrew singing dataset. Before claiming the gap in a paper or benchmark, search these sources, which were not searched:
- OpenAlex (or another scholarly index);
- RAMBI (the index of articles on Jewish studies);
- Israeli university repositories and theses (Hebrew University, Tel Aviv, Bar-Ilan, Haifa, Ben-Gurion);
- Hebrew-language journals.

### Not read yet (found in references or searches)

- Ye, Li, Xu 2024, "Sing it, Narrate it: Quality Musical Lyrics Translation", Findings of EMNLP 2024 (arXiv 2410.22066). MAVL takes its β=2 penalty for too many syllables from this paper. Worth reading.
- Li et al. 2023, "Translate the Beauty in Songs: Jointly Learning to Align Melody and Translate Lyrics" (arXiv 2303.15705).
- An EACL 2026 student-workshop paper (preview.aclanthology.org, 2026.eacl-srw.42). Chiu et al. cite it as Liu, Sakai, Watanabe 2026, "Towards singable lyrics translation using large language models": zero-shot prompting strategies, including verification-guided and multi-round refinement, with the LLM counting syllables itself. Chiu et al. also report that Liu et al. find CCVO distance the strongest automatic predictor of human MOS (r=0.84). Not read.
- Low 2003 "Singable translations of songs", Low 2005 "The pentathlon approach", Low 2008 "Translating songs that rhyme", and Franzon 2008. These are the theory sources all the papers cite; none was read here.
- LOAF-M2L and the Amazon unsupervised melody-to-lyric paper (listed in `related-work.md`). Not in this task's reading list.

---

## Metrics we adopt

These are the metrics the design's research track records for every run. Where a paper defines a formula, we use the formula as is. Its inputs follow our song model, as stated in each row.

| Metric | Formula | Source |
|---|---|---|
| **Syllable-count distance** | Dis_syl = 1/(2n) · Σ_i ( \|c_i − ŝ_i\|/c_i + \|c_i − ŝ_i\|/ŝ_i ), where ŝ_i is the Hebrew syllable count of the form to sing in line i. Also report: **error rate** = share of lines with ŝ_i ≠ c_i; **SE** = mean over lines of (c_i − ŝ_i if c_i ≥ ŝ_i, else 2·(ŝ_i − c_i)). Report every one of these in **two labelled versions**: **(a) "vs English"**, with c_i = the English syllable count of line i before bends (the number of slots). This is comparable to the published numbers, which all compare against the source count. **(b) "vs target after bends"**, with c_i = the slot count after the line's bends. This is zero on every line that meets the count rule, so in practice it measures only the flagged lines. The gap between (a) and (b) shows how much the bends do. | Kim 2023 Eq. 1; Kim 2024 Eq. 4; MAVL Eqs. 1-2 (β=2 from Ye 2024) |
| **Stress clash rate** | No published formula; this one is ours, following the design's stress rule (docs/specs, "Fit (hard rules)").<br>**Neutral:** one-syllable function words, and prefixes such as *ve-* and *ha-*. They need no stress and cause no clash. That is the only exemption, so multi-syllable function words are judged too. A prefix syllable is left out of its host word's syllables.<br>**Counts as stressed:** a one-syllable content word. It cannot clash with itself.<br>**Clash:** a word clashes when one of its unstressed syllables sits on a stronger slot than its stressed syllable. If that stronger slot is *strong*, it is a hard-rule failure; if *normal*, a penalty.<br>**Rate:** clashing words / judged words, where judged words = all words except the neutral ones (one-syllable content words included). The design gives no denominator; this one is our choice. Report strong-slot and normal-slot clashes separately.<br>Songs Across Borders' "highlighted note on the 2nd or later syllable of a word" is the nearest published check. | Design; compare Songs Across Borders rubric |
| **Phrase-boundary recall** (extra) | BR = share of required boundaries (phrase ends) where the Hebrew has a word boundary. Our hard rule needs BR = 1 per line, so this is reported only for candidates and baselines. | Songs Across Borders §4.2 |
| **Rhyme grades** | No published formula; ours. Per English rhyme pair, grade the Hebrew line endings rich, plain, weak or none, using the CONTEXT.md definitions and comparing phonemes (IPA from the sound tool), not letters. Report counts per grade. | Design; Songs Across Borders RA is a binary relative |
| **Dropped rhymes** | Ours. Dropped rhyme groups / English rhyme groups. | Design |
| **Story score** | Section-weighted semantic similarity Sim_sem = Σ_i (n(X_i)/n) · cos(e(X_i), e(back-translation(X̃_i))). Here e is an English sentence-embedding model and the Hebrew section is back-translated locally. **The embedding model is undecided.** Kim 2023 and the K-pop paper used all-MiniLM-L6-v2, which is the default to compare against. Because similarity misses negation, the design also requires a contradiction check, which no paper defines. | Kim 2023 Eq. 6; K-pop Eq. 2 |
| **Rhyme-scheme ARI** (candidate) | ARI between the English rhyme grouping and the Hebrew one: lines are grouped by which lines they rhyme with, and the two groupings are compared, adjusted for chance. 1 = the same grouping, 0 = chance. A Hebrew pair counts as rhyming at our "plain" grade or better (our choice). This complements the rhyme grades and dropped rhymes by catching rhymes that land in the wrong group. | Chiu et al. 2026 Eq. 5 |
| **Bend count** | Ours. Number of bends per line and per song, by type. | Design |
| **Candidate pass rate** | Ours. Candidates that pass all hard rules / candidates generated. | Design |
| **Flagged lines** | Ours. Count and share of flagged lines. | Design |
| **Run time** | Ours. Wall-clock time per song and per section. | Design |

Optional research-track hints, not in the design list:
- Sim_pho, the Spearman correlation of phoneme distinct-2 per section (Kim 2023 Eq. 3), as a rough "repetition kept" signal for vibe.
- An NSP coherence score (K-pop paper) for whole-section drafts.

We do not adopt BLEU or TER. GagaST shows that BLEU does not track human judgement for song translation, and we have no reference translations. We also do not adopt IPA Levenshtein distance as "naturalness" (MAVL).

## Baselines available

None of these systems was evaluated on Hebrew, and none can be retrained under our non-goals. What can be reused:

| Baseline | Status | Use for us |
|---|---|---|
| **Plain syllable-count prompt** (MAVL Table 16) | Prompt text in the paper (verified) | Our "plain-prompt baseline": the same local model is given the syllable count of each line, with no filter. |
| **SylAVL-CoT prompt** (MAVL Table 15, text-only version Table 17) | Prompt text in the paper (verified) | One prompt design for approach 1, and a variant to try for 5a. |
| **IPA-verified agent "BLT"** (Chiu et al., EMNLP 2026) | Read in full (verified); code stated at github.com/guan404ming/blt-skills, Apache-2.0 (not checked); English to Chinese, with small Spanish and Japanese tests; eSpeak-NG counting | Closest precedent for approach 1. To use it for Hebrew, its counter and rhyme skills would be replaced with our phonology and scorer. Approach 1 is not novel as a method; any novelty is Hebrew plus stress and bends. |
| GagaST decode-time constraints | Code stated at github.com/GagaST (not checked); English-Chinese, tone-based | Conceptual precedent for 5b; not runnable for Hebrew. |
| Songs Across Borders prompt control | Code stated (not checked); needs fine-tuning of mBART | Not usable (fine-tuning is a non-goal); its reverse-order and rhyme-ranking ideas can be tried as prompting. |
| K-pop Marian model | Dataset stated public; Korean↔English | Not usable for Hebrew. |
| Human reference | Existing published Hebrew covers (design) | The only human baseline found for Hebrew; no aligned dataset was found. |

## Implications for the design

These are not contradictions, but points the design should note:

1. **Professional singable translations often miss the exact syllable count.** Official dubs differ from the English count in 35-61% of lines (MAVL), and singable Dis_syl is 0.09-0.17, not 0 (Kim 2023). Our hard rule (count matches after bends) relies on bends to cover this. If the allowed bends are too narrow, the candidate pass rate will be very low. This is already listed as an open risk.
2. **Meaning by section is backed by data.** Kim 2023 and the K-pop paper both show that singable translations keep meaning per section, not per line. This supports the story-per-section rule and the section-level translator interface.
3. **Decode-time constraints can cost fluency, but the evidence for Hebrew is thin.**
   - The main evidence is Songs Across Borders: biased decoding on word boundaries and rhyme was worse than trained prompt control, both in how well the constraint was met and in BLEU. But that comparison is against a fine-tuned alternative we cannot use, not against generate-and-filter.
   - GagaST's BLEU loss comes almost entirely from Mandarin tone alignment. Its rest constraint, the nearest to our phrase-boundary rule, cost almost nothing.
   - So there is no published evidence on how 5b compares with 5a. The fair 5a-vs-5b comparison in the research track is the right test, and it could go either way.
4. **Our sound-tool candidates output one reading.** Neither Phonikud nor ReNikud lists alternative syllabifications, but the design's phonology part must return every allowed one (optional shva and hataf). This logic is ours to build. ReNikud's spoken-form output fits the default register better; Phonikud is formal by its own account.
5. **Hebrew forced alignment is not needed in phase A,** because alignment is of the English lyrics to the English vocals.
