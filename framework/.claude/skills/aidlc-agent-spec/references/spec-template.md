# Spec: UOW-1 <unit title>
Status: Draft

## Goal

The user can <do what>, so that <value>. Stories: US-001, US-002.

## Context

| Read | Why |
|---|---|
| `src/orders/refunds.ts` | the existing refund writer and its guard |
| `construction/design-note.md` D-1, D-2 | the chosen approach |

## Files

| File | Action | What changes |
|---|---|---|
| `src/server/gcp/pools.ts` | create | reads node pool sizes for the view (D-1) |
| `src/server/gcp/pools.test.ts` | create | unit tests for US-001.1, US-001.2 |
| `src/http/orders.ts` | change | add `getOrderRefunds` (GET /api/orders/...) |
| `src/web/NodePoolsView.tsx` | create | the view |
| `README.md` | change | the new view in "Views" |

## Interfaces

- `getOrderRefunds` (contract `construction/UOW-1/openapi.yaml`): GET `/api/orders/{orderId}/refunds` → `Refund[]`
- `export function listPools(client: GcpClient, project: string): Promise<NodePool[]>` (D-1)
- `<NodePoolsView context={string} />`

## Acceptance criteria

| ID | Criterion | Test cases | Level |
|---|---|---|---|
| US-001.1 | Given ..., when ..., then ... | TC-001 | unit |
| US-001.2 | Given ..., when ..., then ... | TC-002, TC-003 | e2e |

## Safety rules

- Reads use the read-only Google scope (Mandated).

## Out of scope

- Changing a node pool's size (an existing route; not touched).
- Any new dependency.

## Done when

- `./init.sh` passes; `pnpm e2e` passes (the browser flow changes).
- In the running app (`pnpm start --no-open`), the view lists the pools of the fake project.

## Open questions

None.
