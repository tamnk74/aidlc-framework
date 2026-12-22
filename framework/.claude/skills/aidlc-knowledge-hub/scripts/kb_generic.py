"""Generated knowledge-hub pages for any repository (`[knowledge] profile = "generic"` in aidlc/config.toml).

The readers live in the aidlc-repo-knowledge skill (`repo_scan.py` for the code, `db_schema.py` for
database snapshots in `<hub>/sources/db/`); `repo_pages.py` renders them in this hub's page format.
Use it for a project that has no tailored profile; a project with its own `kb_<name>.py` keeps it.
"""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-repo-knowledge", "scripts"))
import repo_pages


def generators(kb):
    return repo_pages.generators(kb)
