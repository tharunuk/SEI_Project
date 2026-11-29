# SEI Client Management System — South Eastern Interiors UK

A production-oriented, Zoho-inspired **14-module Commercial Fit-Out CRM & AI Operations Platform** built for **South Eastern Interiors UK (SEI)** in Wembley, London (`https://www.seiuk.com/`, target domain `crm.seiuk.com`).

---

## Core Business Lifecycle

`Enquiry → Lead Qualification → Client Follow-up → Site Meeting → Estimating (BOQ) → Quotation → Contract Won → Project Handover`

### 14 Left-Navigation Modules
1. **Dashboard** (`/`): Live pipeline value, Gate 1 pending alerts, gross margin metrics, 5-department activity stream, and sales nudges.
2. **Enquiries** (`/enquiries/`): Lead intake, filtering, CSV export, and one-click conversion into Client + Contact + Opportunity + Gates 1–3.
3. **Clients** (`/clients/`): Commercial brand accounts, sector filtering, and 3-column Zoho-style account dossiers.
4. **Contacts** (`/contacts/`): Stakeholder directory linked to client accounts.
5. **Opportunities (Kanban)** (`/pipeline/`): 10-stage commercial fit-out pipeline with enforced Gate 1–3 quality shields.
6. **Follow-ups & Tasks** (`/tasks/`): Today, Overdue, Pending, and Completed views with one-click AJAX completion.
7. **Meetings & Notes** (`/meetings/`): Site survey & client meeting register with agenda, notes, and action items.
8. **Estimates (BOQ)** (`/estimates/`): 5-element commercial fit-out Bill of Quantities (`Demolition`, `Wembley Joinery`, `MEP`, `Finishes`, `Preliminaries`) with contingency & margin controls.
9. **Quotations** (`/quotations/`): Formal quotation register generated from approved estimates with print/PDF layout.
10. **Schedules of Works** (`/schedules/`): 5-phase Work Breakdown Structure (WBS) tracking trades and completion progress.
11. **Documents** (`/documents/`): Categorized document vault (`Drawings`, `Tenders`, `Quotations`, `Contracts`, `Surveys`, `Site Photos`).
12. **Reports & Analytics** (`/reports/`): Enquiry funnel, source breakdown, win/loss metrics, and CSV exports.
13. **Notifications** (`/notifications/`): In-app notification centre with unread counters and Mark All Read.
14. **Settings & Admin** (`/settings/`): Gate enforcement controls, user roles, AI Provider config, Microsoft Graph OAuth 2.0 setup, and Audit Log.

---

## Local Development (SQLite — Zero Config)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Apply database migrations
python manage.py migrate

# 3. Seed sample commercial fit-out records & evaluation account
python manage.py seed_crm
python manage.py shell -c "exec(open('crm/management/commands/seed_activities.py').read())"

# 4. Run development server
python manage.py runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/` and sign in with the evaluation credentials (`Test` / `Test123`) or register a client portal account at `/signup/`.

---

## Production Deployment (Docker + PostgreSQL)

1. Copy `.env.example` to `.env` and set `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS`, and integration keys.
2. Start PostgreSQL 16 and the Django/Gunicorn web service:
   ```bash
   docker compose up -d --build
   ```

---

## Integrations & AI Configuration

- **AI Provider (`AI_PROVIDER` in `.env` or Settings UI):**
  - `BUILTIN` (default): Offline rules-based `SEIAIEngine` using live CRM queries (zero API key required).
  - `OPENAI`: Set `OPENAI_API_KEY` in `.env`.
  - `AZURE_OPENAI`: Set `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT` (e.g. UK South), and `AZURE_OPENAI_DEPLOYMENT`.
- **Microsoft 365 / Outlook & Calendar (OAuth 2.0):**
  - Register an Azure Entra ID app with `User.Read`, `Mail.Send`, `Calendars.ReadWrite` permissions.
  - Set `MS_GRAPH_TENANT_ID`, `MS_GRAPH_CLIENT_ID`, `MS_GRAPH_CLIENT_SECRET`, and `MS_GRAPH_REDIRECT_URI` in `.env` (or App IDs in Settings), then click **Connect Microsoft 365** at `/settings/`.

---

## Automated Tests

```bash
python manage.py test crm --verbosity=2
```
