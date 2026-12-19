# Test patterns

**Criterion to test mapping**
```
AC: US-001.2  Given a taken slot, when a user books it, then an error says the slot is unavailable
Test (pytest):
def test_US_001_2_booking_taken_slot_returns_conflict(client, taken_slot):
    resp = client.post("/bookings", json={"slotId": taken_slot.id})
    assert resp.status_code == 409
    assert resp.json()["code"] == "SLOT_UNAVAILABLE"
```
```ts
// vitest / jest
it("US-001.2 shows unavailable error when slot is taken", async () => {
  render(<BookingForm slot={takenSlot} />);
  await user.click(screen.getByRole("button", { name: "Book" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("This slot is no longer available");
});
```
```java
@Test @DisplayName("US-001.2 returns 409 when slot is taken")
void bookingTakenSlot() { ... }
```

**Levels**
| Proves | Level | Notes |
|---|---|---|
| Rule/invariant | Unit | fast, many |
| Operation contract | API/integration | real DB or in-memory equivalent; check schema vs openapi.yaml |
| Screen state | Component/UI | query by role/label; one test per state in the spec |
| Journey | E2E | few, only for key flows |
| NFR | Perf smoke, axe a11y, security | thresholds from the NFR |

**Test data**: builders or factories with sensible defaults; name the one field that matters in each test.

**Checklist per task**: happy path, each negative-path criterion, authorization (allowed and forbidden role), validation errors, empty and boundary values, idempotency for retried writes if the contract says so.
