# TicketDesk

A small, complete support-ticket desk built with Flask and SQLite. Agents log
in, see a dashboard of headline counts, work tickets through reply threads,
assign them to teammates, and watch SLA deadlines so nothing quietly goes
overdue.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## Features

- Dashboard with headline stats that reconcile: total = active + resolved/closed,
  and overdue/unassigned count active tickets only
- Tickets with priorities (urgent/high/medium/low), categories, and statuses
  (open, in progress, waiting, resolved, closed)
- SLA due times by priority — urgent 4 hours, high 24 hours, medium 72 hours,
  low 168 hours from creation — with overdue flagging on the dashboard, list,
  detail page, CSV export and API
- Reply threads with public replies and internal notes
- Assignment to agents, including unassigning
- Per-ticket activity/history log (created, assigned, replied, updated)
- Search and filters: text, status, priority, category, assignee, overdue only,
  plus sorting by newest, SLA due, or recently updated
- Category and agent overview pages with active/total counts
- JSON API mirroring the core data (see below)
- CSV export that respects the current filters
- Demo data seeded on first run (14 tickets, 5 categories, 5 users)
- Clean responsive templates with no external CDN dependence; favicon included

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Then open http://127.0.0.1:5000

### Demo login

- Username: `admin`
- Password: `demo1234`

The seeded agents (`maya`, `omar`, `priya`, `sam`) use the same demo password.
Change these before any real deployment.

The database is created automatically at `instance/ticketdesk.db` and seeded
only when empty. Set `TICKETDESK_DB` to use a different SQLite file,
`SECRET_KEY` for the session secret, and `PORT`/`HOST` to change where it
listens.

## JSON API

All endpoints except `/api/health` require a logged-in session.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service check |
| GET | `/api/tickets` | List tickets; accepts the same filters as the web list |
| POST | `/api/tickets` | Create a ticket from JSON |
| GET | `/api/tickets/<id>` | Ticket detail with replies and activity |
| PATCH | `/api/tickets/<id>` | Update editable ticket fields |
| POST | `/api/tickets/<id>/replies` | Add a reply (`is_internal` for a note) |
| GET | `/api/stats` | Dashboard headline counts |
| GET | `/api/categories` | Categories |
| GET | `/api/agents` | Agents (no password data) |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

The suite covers SLA/domain rules, login and CSRF, the dashboard numbers,
creating and editing tickets, replies, assignment, history, filters and
search, CSV export, and the JSON API.

## Honest limits

- Single-workspace demo: no multi-tenancy, roles beyond admin/agent labels,
  email notifications, attachments, or customer portal.
- API authentication uses the web session cookie; there are no API tokens.
- SLA clocks run in UTC calendar hours; business-hours calendars and
  pause-on-waiting are not implemented.
- Seeded demo accounts share one documented password, for local use only.
- Verified with the automated test suite and server-side page requests;
  no browser visual check was done.
