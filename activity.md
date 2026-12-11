# Activity

- 2026-12-05: Step 0.1 paper notes done and reviewed (#3, PR #9).
- 2026-12-08: Step 0.3 sound tool results written and reviewed (#5). User decided: ReNikud for syllables and stress; 95% bar for each accepted (optional-syllable bar still a placeholder).
- 2026-12-08: Step 0.4 karaoke format chosen (#6): ASS with `\k` and `Encoding: -1` in mpv; user accepted. foobar2000 and UltraStar Deluxe not tested.
- 2026-12-08: Step 0.5 test tooling (evaluate.py) written and reviewed; part of #7. No measurement on a real song yet.
- 2026-12-08: JamendoLyrics word-onset check (20 English songs) run and reviewed; independent check for #7, which stays open.
- 2026-12-08: Syllable label suggester built and reviewed (#11). Practice song: 417 labels, 140 marked "?". Labels not yet checked by ear or imported into Audacity.
- 2026-12-08: Step 0.2 local models compared and rated (#4). User accepted DictaLM 2.0 7B Q4_K_M, on weak evidence (natural 6/10 against 3/10, p = 0.37). Hand-counted syllable hits after recount: 7B 0/10, 1.7B 1/10 (first counts 0/10 each); rows 4 and 9 unresolved.
- 2026-12-11: Step 0.5 audio alignment measured on the practice song (#7). User corrected all 417 labels in about 50 minutes (34 changed). Median 20 ms, p90 185 ms; every section passes the 150 ms limit (optimistic: labels are corrected suggestions). Separation good and pitch about 90 % right, both by ear. Repeat flag at about 3:31 checked by the user: no missing line. Step 0 done (PR #18).
- 2026-12-11: Stage 01 specs for step 1 (song model, Hebrew phonology, scorer) written; spec verify passes all 10 reviewers, 75 manifests (#23, PR #24).
- 2026-12-11: Step 1 package scaffold (uv, ruff, ty, pytest, CI) (#32).
- 2026-12-11: Phonology core: SoundTool seam, line normalization, one call per line with punctuation retry, syllable split, could-not-read words (#35).
- 2026-12-11: Song model entities, validity and bend rules with full problem list, override lookup (#33).
- 2026-12-11: Phonology forms: overrides with line scope, furtive-patah and vocal-shva optional forms, prefix rule, rhyme sound (#36).
- 2026-12-11: ReNikud SoundTool adapter on CPU (model from VOCALIGN_RENIKUD_MODEL, loaded once), PhonologyUnavailable with setup step, tool factory, opt-in real-model test: mean 0.017 s, P95 0.024 s per line (#37).
- 2026-12-11: SongModelStore: load song and draft files, draft checks with full problem list (#34).
- 2026-12-11: Scorer presets (song-feel shipped as package data, PresetInvalid) and form-combination search order with 256 limit and truncation flag (#48).
- 2026-12-11: CI auto-merges main into open PRs that conflict only on activity.md (union merge) (#59).
- 2026-12-11: CI sync-activity merges main into every open PR behind it (drops union-blind conflict check), checkout v6 (#61).
