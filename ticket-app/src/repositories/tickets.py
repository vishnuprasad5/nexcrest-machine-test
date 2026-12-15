import json
from datetime import UTC, datetime

from ..models.ticket import Ticket


def parse_ticket(row):
    data = dict(row)
    data["ai_sources"] = json.loads(data["ai_sources"])
    return Ticket.model_validate(data)


def find_visible(db, user, ticket_id=None, status=None, device_type=None):
    filters = {"id": ticket_id, "status": status, "device_type": device_type}
    if user.role == "staff":
        filters["assigned_to"] = user.id
    filters = {field: value for field, value in filters.items() if value is not None}
    condition = " AND ".join(f"{field} = ?" for field in filters) or "1 = 1"
    rows = db.execute(
        f"SELECT * FROM tickets WHERE {condition} ORDER BY id DESC", tuple(filters.values())
    )
    return [parse_ticket(row) for row in rows]


def create(db, payload, fields):
    now = datetime.now(UTC).isoformat()
    cursor = db.execute(
        """INSERT INTO tickets (
               customer_name, customer_phone, raw_complaint, device_type,
               issue_summary, priority, created_at, updated_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (payload.customer_name, payload.customer_phone, payload.complaint,
         fields.device_type, fields.issue_summary, fields.priority, now, now),
    )
    return get(db, cursor.lastrowid)


def get(db, ticket_id):
    return parse_ticket(db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())


def update(db, ticket, changes):
    changes["updated_at"] = datetime.now(UTC).isoformat()
    columns = ", ".join(f"{field} = ?" for field in changes)
    cursor = db.execute(
        f"UPDATE tickets SET {columns} WHERE id = ? AND status = ? AND assigned_to IS ?",
        (*changes.values(), ticket.id, ticket.status, ticket.assigned_to),
    )
    return get(db, ticket.id) if cursor.rowcount else None
