# SCR-001: <Screen name>
Unit: UOW-1 | Priority: Must | Breakpoints: 390, 1440 | data-screen="SCR-001"

## Purpose
<one sentence: what the user accomplishes here>

## Entry and exit
Enters from: ... | Leads to: ... (SCR-002 on success; stays with error on failure)

## Stories and acceptance criteria
### US-001 <title>
| AC | Criterion | Realized by |
| US-001.1 | Given a signed-in user, when they open Orders, then the last 20 orders are listed newest first | Orders table, default state |
| US-001.2 | Given no orders, when the page loads, then a prompt to create the first order is shown | Empty state |

## Layout regions
Header | Main (filters, results) | Footer. Priority order on mobile: ...

## Components
| Component | Variant | Notes |
| Button | Type=Primary | "Create order" |
| Table | Density=Comfortable | columns: Order #, Date, Status, Total |

## Content
Heading: "Your orders" | Empty: "No orders yet. Create your first order to get started." | Error: "We couldn't load your orders. Try again."
Realistic data samples: ...

## States
Default | Loading (skeleton rows) | Empty | Error (retry) | Long content (40-char names truncate with tooltip)

## Interactions
| Action | At once | When it worked | When it failed | Undo |
|---|---|---|---|---|
| Cancel order | button shows progress, row dims | status changes to Cancelled, "Order 1042 cancelled" | row returns, "Not cancelled: it already shipped." with a link to returns | 10 seconds, in the message |
Keyboard, when it is more than Tab and Enter: ...
In the URL: filter, page, open order

## Validation and rules
...

## Responsive and accessibility
390px: table becomes cards. Focus order ... ; status not conveyed by color alone; async errors announced (aria-live).

## Open questions
| # | Question | Owner | Blocks |