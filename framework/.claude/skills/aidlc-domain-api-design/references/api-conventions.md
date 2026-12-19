# API conventions (defaults; the architecture document overrides)

- Resources are plural nouns: `/orders`, `/orders/{orderId}`; actions that are not CRUD use a sub-resource or verb endpoint: `POST /orders/{id}/cancel`.
- IDs are opaque strings; timestamps ISO 8601 UTC; money as integer minor units plus currency code.
- Pagination: `limit` and `cursor` query params; response `{ items, nextCursor }`.
- Errors: one schema `Error { code, message, details[] }` returned with proper status: 400 validation, 401, 403, 404, 409 conflict, 429, 5xx.
- Unsafe retried operations accept `Idempotency-Key` header.
- Every operation: `operationId`, `summary`, `x-story`, security, success and error responses.

Skeleton:
```yaml
openapi: 3.0.3
info: { title: Orders API, version: 0.1.0 }
paths:
  /orders:
    get:
      operationId: listOrders
      summary: List my orders
      x-story: US-001
      responses:
        "200": { description: OK }
        "401": { $ref: "#/components/responses/Unauthorized" }
components:
  responses:
    Unauthorized: { description: Not authenticated }
```
