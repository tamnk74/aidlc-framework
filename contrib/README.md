# Kestrel originals

The Kestrel project's own versions of five framework files, kept for reference. They read Kestrel's
log lines, `routes.ts` and `USAGE` block, so they are not part of the generic core or the installed `kestrel`
profile (an installed copy of any of them would replace the generic checker and break its tests).

`smoke.py`, `log_scan.py`, `doc_drift.py`, `aidlc_curate.py` and their tests `test_kestrel_scripts.py`.

The generic versions do the same jobs from `aidlc/config.toml` (`[smoke]`, `[logs]`, `[docs]`); a Kestrel
project sets those tables instead of overriding the scripts. Nothing here is installed.
