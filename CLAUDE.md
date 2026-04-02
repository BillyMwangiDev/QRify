# QRify – CLAUDE.md

## Project Overview

**QRify** is a Django-based enterprise event ticketing and QR validation platform.

- **Stack**: Django 5+, Django REST Framework, Celery + Redis, PostgreSQL (SQLite in dev), HTMX, Tailwind CSS (CDN)
- **Python**: 3.14 (venv at `./venv/`)
- **Run**: `python manage.py runserver` (SQLite dev mode via `.env`)
- **Docker**: `docker-compose up -d` (PostgreSQL + Redis + Celery)

## Project Structure

```
QRify/
├── apps/
│   ├── core/          # User, Organization models; dashboard, scanner, auth views
│   ├── events/        # Event, TicketTier, Ticket, CheckInLog models; views, API, tasks
│   └── tools/         # QR decoder (pyzbar)
├── templates/
│   ├── base.html
│   ├── pages/         # home.html, dashboard.html, scan.html
│   ├── events/        # event_form.html, event_detail.html
│   ├── tools/         # decoder.html
│   └── registration/  # login.html, signup.html
├── qrify/             # settings.py, urls.py, celery.py
└── requirements.txt
```

## Key Architecture Decisions

- Custom `User` model at `apps.core.models.User` (AUTH_USER_MODEL)
- UUIDs as primary keys on all models
- Tickets use Django `Signer` for cryptographic signing (not JWT expiry-based)
- QR generation: `segno` library; QR decoding: `pyzbar`
- Async tasks via Celery (`apps/events/tasks.py`)
- DRF with SimpleJWT for API auth; session auth for browser
- HTMX for reactive UI (QR generator on home page)
- `django_ratelimit` is installed but **disabled** in `INSTALLED_APPS` (commented out)

## Environment

- `.env` controls `DB_ENGINE`, `SECRET_KEY`, `DEBUG`, `REDIS_URL`, etc.
- SQLite: set `DB_ENGINE=django.db.backends.sqlite3` in `.env`
- Cache: falls back to `LocMemCache` in dev when no `REDIS_URL`

---

## Unfinished Features

### Critical / Blocking

1. **Scanner API URL not registered**
   - `ScanTicketView` in `apps/events/api.py` exists but is **not mounted** in any `urls.py`.
   - The scanner frontend (`templates/pages/scan.html`) calls `POST /api/v1/scan/` which returns 404.
   - Fix: add `path('api/v1/scan/', ScanTicketView.as_view(), name='scan-ticket')` to `qrify/urls.py`.

2. **Organization creation flow missing**
   - No view, URL, or template to create an `Organization`.
   - `EventCreateView.form_valid()` calls `user.organizations.first()` — if the user has no org it assigns `None` to `form.instance.organizer`, crashing event creation.
   - New users cannot create events without first being given an organization via admin.
   - Fix: auto-create an org on signup, or build a "Create Organization" onboarding step.

3. **Email delivery disabled**
   - In `apps/events/tasks.py:91`, `email_msg.send()` is **commented out**. Tickets are generated but never emailed to attendees.
   - Fix: uncomment and configure `EMAIL_*` settings in `.env`.

### Features Stubbed / Not Implemented

4. **M-Pesa integration is a stub**
   - `MPesaService.initiate_stk_push()` in `apps/events/services.py` returns a hardcoded dict.
   - `EventMPesaPayView` hardcodes `amount=100` and `phone="254700000000"`.
   - No real Daraja API OAuth token fetch, no STK Push POST, no callback/webhook endpoint.
   - Fix: implement real Daraja API calls; add a `/api/mpesa/callback/` webhook view.

5. **Stripe payment is entirely stubbed**
   - `apps/events/payments.py` has `create_payment_intent` and `confirm_payment` both returning hardcoded stubs.
   - Stripe SDK import is commented out. No UI or URL routes it anywhere.
   - Fix: decide whether to keep Stripe or remove it; if keeping, implement fully.

6. **Ticket Tier management UI missing**
   - `TicketTierForm` exists in `apps/events/forms.py` but there is no view, URL, or template for creating/editing/deleting tiers.
   - Event detail page shows tiers in read-only mode only.
   - Fix: add `TicketTierCreateView`, `TicketTierUpdateView`, inline formset in event form, or HTMX-powered tier management on the event detail page.

7. **Event edit/update view not implemented**
   - `UpdateView` is imported in `apps/events/views.py` but never used.
   - No `EventUpdateView` class, no URL for it, no "Edit" button in templates.
   - Fix: implement `EventUpdateView` and wire it up.

8. **No attendee ticket purchase flow**
   - There is no public event listing page, no individual ticket purchase page, and no self-service payment for attendees.
   - The M-Pesa pay button is only on the organizer event detail page.
   - Fix: create a public `/events/` listing and `/events/<pk>/buy/` purchase page.

### Data / Logic Issues

9. **Event detail stats hardcoded**
   - In `templates/events/event_detail.html:33`, "Checked In" displays `0` and "Revoked" displays `0` — hardcoded, never dynamic.
   - Fix: pass `checked_in_count` and `revoked_count` from the view context using model queries.

10. **`unique_token = "pending"` race condition**
    - In `apps/events/tasks.py:72`, tickets are created with `unique_token="pending"` as a placeholder before the signed token is generated.
    - If two tickets for different attendees are created simultaneously, both will briefly have `unique_token="pending"`, potentially violating the `unique=True` constraint.
    - Fix: generate the UUID first (`import uuid; token_id = uuid.uuid4()`), sign it, and pass the signed token directly to `Ticket.objects.create()`.

11. **`is_organizer` flag never used**
    - `User.is_organizer` and `User.is_attendee` fields exist but are never set (signup always creates attendees) and never checked in any view or permission class.
    - Fix: set `is_organizer=True` when a user creates an org, and use it in `LoginRequiredMixin` or a custom `OrganizerRequiredMixin`.

12. **No `event_id` scope on ticket scanning**
    - `ScanTicketView` accepts any valid signed token for any event — a ticket from Event A can be scanned at Event B's scanner (which passes `?event_id`).
    - Fix: pass `event_id` in the scan request body and validate `ticket.event_id == event_id` in the API.

13. **Event model missing `description` field**
    - README ERD and user stories reference an event `description` field, but the `Event` model and `EventForm` don't include it.

### API / Infrastructure

14. **No API v1 event endpoints**
    - README documents `GET/POST /api/v1/events/` but no such endpoint exists (no serializer, no view, no URL).
    - Fix: create `EventSerializer` and a DRF `ModelViewSet`, register in router.

15. **`PublicQRGeneratorView` (api.py) has broken `@ratelimit` decorator**
    - `apps/events/api.py:73` uses `@ratelimit(key='ip', rate='50/h', block=True)` but `django_ratelimit` is commented out of `INSTALLED_APPS`.
    - This view is also not mounted in any URL. The working QR endpoint is the HTMX one in `core/views.py`.
    - Fix: either re-enable `django_ratelimit` and mount the API view, or remove the dead code.

16. **No webhook endpoints**
    - README promises webhooks for ticket sales (Epic 6). Nothing implemented.

17. **No tests**
    - README references `pytest apps/events/tests/` but no `tests/` directory or test files exist anywhere.
    - Fix: add `pytest-django` config (`pytest.ini` or `setup.cfg`) and write tests for at minimum: ticket signing, scan API, bulk upload task.

### Admin

18. **Admin not configured**
    - Both `apps/core/admin.py` and `apps/events/admin.py` only contain a comment. No models are registered.
    - Fix: register `User`, `Organization`, `Event`, `TicketTier`, `Ticket`, `CheckInLog` with `admin.site.register()` or custom `ModelAdmin` classes.

### UI / UX

19. **No mobile navigation**
    - Navbar uses `hidden md:flex` for all nav links — no hamburger menu, mobile users see only the logo.
    - Fix: add a mobile menu toggle.

20. **Currency inconsistency**
    - Dashboard revenue displays `$` (USD) but M-Pesa operates in KES.
    - Fix: determine the project's currency and use it consistently, or add a currency field.

21. **Scanner requires authentication but sends no JWT**
    - `scan.html` does not obtain or attach a JWT token in the `Authorization` header; it only sends a CSRF cookie.
    - `ScanTicketView` uses `IsAuthenticated` which works with SessionAuthentication (browser session), so this may be okay for logged-in users — but needs confirmation.

---

## Working Features (Reference)

- Public QR generator (HTMX, `segno`, `/api/public/qr/`)
- QR Decoder (`pyzbar`, `/tools/decode/`)
- User signup/login/logout
- Event creation form (requires org to exist first)
- Dashboard with ticket sold count, active events, revenue
- Event detail page (read-only tiers, bulk upload UI, M-Pesa stub)
- Bulk ticket upload UI → Celery task (generates + saves QR images; email disabled)
- Scanner page UI (camera, calls API — API URL not registered yet)
- DRF + SimpleJWT + drf-spectacular (`/api/docs/`)
- Docker Compose setup (web + db + redis + celery)
