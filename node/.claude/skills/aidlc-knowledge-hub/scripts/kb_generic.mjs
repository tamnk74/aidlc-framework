#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-knowledge-hub/scripts/kb_generic.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as repo_pages from "../../aidlc-repo-knowledge/scripts/repo_pages.mjs";
/*Generated knowledge-hub pages for any repository (`[knowledge] profile = "generic"` in aidlc/config.toml).

The readers live in the aidlc-repo-knowledge skill (`repo_scan.mjs` for the code, `db_schema.mjs` for
database snapshots in `<hub>/sources/db/`); `repo_pages.mjs` renders them in this hub's page format.
Use it for a project that has no tailored profile; a project with its own `kb_<name>.mjs` keeps it. */

export function generators(kb) {
  return repo_pages.generators(kb);
}
