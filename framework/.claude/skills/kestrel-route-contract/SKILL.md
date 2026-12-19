---
name: kestrel-route-contract
description: Kestrel's API and data contract rules for AI-DLC Phase 2 (Ideate), used with aidlc-domain-api-design before any code exists. Specify every new or changed HTTP route of Kestrel in the unit's openapi.yaml with its kind (read, change, action, stream), the zod request schema, the response type in src/shared, the stable error codes from src/server/errors.ts, one sample request and response, and, for a change, its guard (guardWrite, guardDelete, guardCloudWrite), the typed confirm field, read-only and production behaviour and Google scope; then check the contract against the code and Kestrel's safety contract with a script. Use whenever a Kestrel feature adds or changes a route, an endpoint, a request or response shape, a stream or an error code, or the user asks for the API contract, OpenAPI, the data contract or "what will the server expose", even if they only say "design the endpoint".
---

# Kestrel route contract (Phase 2: Ideate)

`aidlc-domain-api-design` writes a unit's `api.md` and `openapi.yaml`. This skill adds what a Kestrel
contract must also say, because in Kestrel the contract is where the safety rules are first visible:
a route that writes without a guard, asks for no typed name, or invents a third Google Cloud write is
a design defect, and it is far cheaper to reject it here than in code review. A person reviews the
contract before any implementation starts (Gate G2).

Owner: the Architect (`.claude/agents/aidlc-architect-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`. Safety rules: `.claude/CLAUDE.md` →
Forbidden and Mandated.

## Read first

- `aidlc/knowledge/generated/api.md`: every route today, with its kind. Reuse a route's shape and
  naming before inventing one; `src/server/http/routes.ts` for how a route parses input with `zod`.
- `src/shared/types.ts`: response types the UI already understands.
- `src/server/errors.ts` and `aidlc/knowledge/generated/` error codes: reuse a code before adding one.
- `construction/design-note.md`: the chosen options (D-n) the contract implements.

## The Kestrel fields on each operation

Write them in `construction/<unit>/openapi.yaml`, next to `operationId`, `summary` and `x-story`:

| Field | Values | Rule |
|---|---|---|
| `x-kestrel-kind` | `read`, `change`, `action`, `stream` | `read` and `stream` are GET. `change` changes a cluster or Google Cloud; `action` changes only local state (pins, notes) |
| `x-kestrel-change` | `new`, `changed` | `new` for a route routes.ts does not have; `changed` for one it has |
| `x-kestrel-zod` | the schema's name, e.g. `resizeBody` | every operation with a body or query parameters; validated at the route boundary |
| `x-kestrel-response` | a type in `src/shared/types.ts`, or `new: <Name>` | the response body type |
| `x-kestrel-errors` | list of codes, e.g. `[INVALID_INPUT, NOT_FOUND]` | codes from `src/server/errors.ts`; a new code goes in `x-kestrel-new-errors` with its message |
| `x-kestrel-guard` | `guardWrite`, `guardDelete`, `guardCloudWrite`, `none` | `change` needs a guard; `none` only for read, stream, action |
| `x-kestrel-production` | `refused`, `allowed-with-warning` | for `change`. Allowed only for the six README exceptions, each behind a warning and the typed name |
| `x-kestrel-google` | `read-only`, `write: cloud-run-traffic`, `write: gke-node-pool-size` | for a route that calls Google Cloud. Any other write needs the person's explicit decision |

Every `change` operation has a required `confirm` string in its request body (the object's name typed
by the user, validated server-side), and lists `WRITES_DISABLED`, `CONFIRMATION_MISMATCH` and, unless
production is allowed, `PRODUCTION_READ_ONLY` (`DELETES_DISABLED` for a delete) in its errors. Every
operation carries one `example` for its request (when it has a body) and one for its success response,
with fake names (`demo-ns`, `<project>`), never a Secret's value.

## Workflow

1. Run `aidlc-domain-api-design` for the unit (domain model, data model, `api.md`, `openapi.yaml`), and
   add the fields above to every operation as you write it.
2. Check the contract:
   ```bash
   python3 .claude/skills/kestrel-route-contract/scripts/route_contract_check.py aidlc/specs/NNN-slug/construction/<unit>/openapi.yaml
   python3 .claude/skills/aidlc-domain-api-design/scripts/openapi_check.py aidlc/specs/NNN-slug/construction/<unit>/openapi.yaml --stories aidlc/specs/NNN-slug/inception/user-stories.md
   ```
   `route_contract_check.py` FAILS on: a path outside `/api/`; a `read` or `stream` that is not GET; a
   missing or unknown Kestrel field; a `change` with guard `none`, without a required `confirm`, or
   without the guard's error codes; a `guardDelete` on anything but pods or deployments; a Google write
   other than the two that exist; an error code that is neither in `src/server` nor in
   `x-kestrel-new-errors`; `new` for a route that exists, or `changed` for one that does not; no
   request or response example. It WARNS on `allowed-with-warning` (check the six README exceptions by
   hand), a response field named like a Secret value (`data`, `stringData`, `value`, `token`) on a
   secret route, and a `new:` response type.
3. A contract that breaks a Forbidden rule, or changes a Tier 3 path, also needs `aidlc-threat-model`
   and a line-by-line review at G3. A new Google Cloud write is not designed here at all: stop and ask
   the person for the decision, and record it as an ADR if they make it.
4. Present the operations table (method, path, kind, guard, production, story) for review. The
   contract is frozen at G2; afterwards, changes go through `aidlc-change-request` (R3).

After the code lands, `kb_build.py build` regenerates `aidlc/knowledge/generated/api.md`; the new
route must appear there with the kind the contract said.
