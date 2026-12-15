# Ticket API implementation plan

The assessment allocates 45 minutes and 20 marks to the ticket API, access control, and lifecycle. The goal is to create, assign, start, and close one ticket while keeping the same ID. Use the FastAPI project already in the repository, SQLite for persistence, and Swagger UI for the demo.

## 1. Folder layout

Keep the application folders directly under `src/`.

```text
src/
├── __init__.py
├── main.py                   # Create the FastAPI app and register routers
├── config.py                 # Database location, token settings, complaint limit
├── db.py                     # SQLite connection and transaction management
├── security.py               # Password hashing and token creation/validation
├── dependencies.py           # Give routes a DB connection and authenticated user
├── seed.py                   # Create the admin and two staff accounts
├── routes/
│   ├── auth.py               # Login
│   ├── tickets.py            # Ticket endpoints and HTTP responses
│   └── predictions.py        # Authenticated device prediction endpoint
├── schemas/
│   └── tickets.py            # Ticket requests, filters, and enums
├── models/
│   ├── user.py               # User model
│   └── ticket.py             # Ticket model and assignment relation
├── repositories/
│   ├── users.py              # User and session database operations
│   └── tickets.py            # Ticket lookups, filtered lists, and writes
└── services/
    ├── tickets.py            # Access rules, assignment, and status transitions
    └── predictions.py        # Load the saved ML pipeline
tests/
└── test_ticket_api.py        # Repeatable API checks
```

The ticket router is the entry point for ticket creation and suggestions. Add extraction and guidance modules under `src/services/` during the RAG milestone.

**Example request flow for starting a ticket**

1. `routes/tickets.py` receives `PATCH /tickets/{id}/status`. The request schema validates the status value, and the authentication dependency resolves the caller.
2. `services/tickets.py` loads the ticket through the repository. It checks whether the caller can update the ticket and whether the ticket is open and assigned.
3. `repositories/tickets.py` persists the transition against the expected current state. The route returns the updated ticket, or the appropriate HTTP error if a check fails.

## 2. Data to store

| Record | Fields and rules |
|---|---|
| User | ID, unique username, password hash, role (`admin` or `staff`). Seed one admin and two staff accounts. Make the seed repeatable without creating duplicates. |
| Ticket identity and customer | `id`, `customer_name`, `customer_phone`, `raw_complaint`. Keep phone numbers as text to preserve prefixes and leading zeroes. Store the submitted complaint unchanged, even if you trim a copy for validation. |
| Ticket classification | `device_type` (`mobile`, `laptop`, `printer`), `issue_summary`, `priority` (`low`, `medium`, `high`). Generate these on the server. |
| Assignment and lifecycle | `status` starts at `open`. `assigned_to` is a nullable user ID. `resolution_note` is initially empty and required at closure. |
| Guidance and timestamps | `ai_suggestion` is initially empty. `ai_sources` starts as an empty list and remains a list of filenames in API responses. Set `created_at` and `updated_at` on creation, then refresh `updated_at` on successful mutations. Use UTC. |

Use separate request and response models. Accept only the fields needed for each operation. In particular, ticket creation accepts `customer_name`, `customer_phone`, and `complaint`.

## 3. Authentication and permissions

Use `POST /auth/token` to verify the submitted password against its scrypt hash and issue a random bearer token valid for one hour. Store the token hash and expiration in SQLite. The seed command prompts for passwords and stores only their hashes. A shared FastAPI dependency validates the token and loads the current user. Return **401** for missing, invalid, or expired credentials.

| Endpoint | Admin | Staff | Behaviour |
|---|---|---|---|
| `POST /tickets` | Yes | 403 | Validate input, derive classification fields, save an open ticket, and return 201 with the ticket. |
| `GET /tickets` | All tickets | Assigned tickets only | Support optional `status` and `device_type` filters. Apply ownership and filters together in the query. Invalid filter values return 422. |
| `GET /tickets/{id}` | Any ticket | Assigned tickets only | Return full ticket details. Use 404 for a missing or inaccessible ticket. |
| `PATCH /tickets/{id}/assign` | Yes | 403 | Accept a staff user ID as `assigned_to`. Use 404 for an unknown user and 422 if the existing user is an admin. |
| `POST /tickets/{id}/suggest` | Any ticket | Assigned tickets only | Check access before calling retrieval or generation. Save and return the guidance and source filenames on the same ticket. |
| `PATCH /tickets/{id}/status` | Any ticket | Assigned tickets only | Validate the transition and any required resolution note before saving. |
| `POST /predict-device` | Yes | Yes | Accept `complaint` and return `predicted_device` from the saved ML pipeline. Add this during the ML milestone. |

Reuse the same ticket lookup and ownership check for detail, suggestion, and status routes. Check the admin role before creating or assigning tickets. Staff cannot access unassigned tickets.

## 4. Validation and lifecycle

- Reject missing or whitespace-only contact fields and complaints. Use a documented **2,000-character complaint limit** as a project choice. Validate whitespace without changing what you store in `raw_complaint`.
- Allow only **open → in_progress → closed**. Require an assigned staff member before starting and a non-blank `resolution_note` before closing. Reject skips, reversals, repeated transitions, and any status change after closure with 422 and a clear message.
- Validate assignment, ownership, and transition rules before writing. Make each successful mutation a single database transaction. Check the current state when updating so concurrent requests cannot apply a transition to stale state.
- Use the same ticket record throughout. A failed validation leaves its status, assignment, and timestamps intact.

## 5. Implementation order

| Time | Build | Check before moving on |
|---|---|---|
| 0–10 min | Create the SQLite tables, request and response models, and repeatable account seeding. | Restart and verify one admin and two staff accounts exist. |
| 10–20 min | Add login, token validation, and the shared role and ownership checks. | An unauthenticated request gets 401. You can log in as all three users. |
| 20–32 min | Add create, list, detail, and assign. Start creation with a temporary rule-based extractor so the lifecycle can be exercised. | An admin can create and assign one ticket. The assigned staff member sees it, and the other staff member gets 404. |
| 32–42 min | Add lifecycle updates and request validation. | An assigned staff member can start and close the ticket with a note. Invalid transitions leave it unchanged. |
| 42–45 min | Run the same-ID workflow in Swagger and commit the milestone. | Record the ID and verify that a filtered list reflects the final state. |

During the AI milestone, connect the create endpoint to validated LLM extraction. Apply the priority rules from `service_policy.txt`, retry malformed output once, and expose fallback through `ai_mode` and `warning`. Reject unsupported devices and ask for clarification when the complaint is unclear before creating any record. Add the suggestion route once retrieval is ready. When no relevant evidence exists, persist and return the exact message `No answer found in knowledge base` with an empty source list.

## 6. Acceptance checks

- Anonymous or invalid-token ticket request returns 401 with no ticket data.
- Admin can create, assign, request a suggestion, start, and close a single ticket. Each operation refers to the same ID.
- The assigned staff account can read, request a suggestion, and update status. The second staff account gets 404 for all three operations.
- Staff create and assignment attempts return 403. Assignment stays unchanged.
- Missing ticket IDs return 404. An invalid filter, blank complaint, or missing contact field returns 422.
- Starting before assignment, closing directly from open, and closing without a resolution note each return 422 and preserve the ticket.
- Combined list filters respect staff ownership. Reloading a ticket after restart shows its saved state and source list.

Assessment reference: Section 1 of the NexCrest AI/ML Trainer Machine Test defines the API and required fields. Section 2 covers extraction and suggestions, and Section 4 lists failure cases.
