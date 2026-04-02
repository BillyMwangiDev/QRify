# QRify Product Roadmap

## Strategic Context

### Why QRify Wins

Competitive research across Eventbrite, Luma, Cvent, Bizzabo, Ticket Tailor, Eventzilla, Whova,
QR Tiger, QR Code Generator Pro, and Splash revealed three advantages **no competitor has**:

1. **Cryptographic ticket signing** (Django Signer) — every QR is mathematically fraud-proof;
   no competitor uses this; fake ticket fraud is endemic in Kenya via WhatsApp
2. **M-Pesa-native ticketing** — zero mainstream event platforms support it;
   M-Pesa processes $314B/yr in East Africa; the market is completely uncontested
3. **Bulk CSV → signed QR → email pipeline** — absent from every consumer-grade platform

**Primary target**: Kenyan event organizers — concerts, tech meetups, corporate events, NGOs, universities.
**Secondary target**: East Africa expansion (Uganda, Tanzania, Rwanda) + international developer/agency segment.

**Positioning**:
> "QRify is the only event platform that natively supports M-Pesa, makes every ticket
> cryptographically fraud-proof, and gives organizers full ownership of their attendee data —
> at SMB pricing, not enterprise contracts."

### Top 10 Competitor Complaints We Turn Into Advantages

| # | Universal Complaint | Our Answer |
|---|---------------------|-----------|
| 1 | Eventbrite ~10%/ticket fees; Bizzabo $18K+/yr floor | Flat-fee KES pricing, zero per-ticket commission |
| 2 | Zero platforms support M-Pesa / mobile money | M-Pesa native (real Daraja already implemented) |
| 3 | Attendee data held hostage by the platform | Full CSV export at any time — your data, always |
| 4 | Support is chatbot-only on all consumer plans | Human support on paid plans |
| 5 | Mobile apps broken or incomplete | PWA offline scanner (Phase 3) |
| 6 | Session/track check-in only at $100K+/yr (Cvent) | event_id scoping live; tier-level scoping in Phase 3 |
| 7 | Offline check-in requires live internet | Offline PWA scanner with IndexedDB sync (Phase 3) |
| 8 | White-label only at enterprise pricing | Org branding (logo + color) on Starter plan |
| 9 | Bulk ticket generation absent from all platforms | Bulk CSV→QR→email live; SMS delivery in Phase 1 |
| 10 | Real-time analytics are enterprise-only | Live HTMX check-in dashboard on Pro plan |

---

## Monetization Model

### Kenya Pricing (KES, flat-fee — **no per-ticket commission**)

| Plan | Price | Event Limit | Ticket Limit | Key Features |
|------|-------|-------------|--------------|--------------|
| **Free** | KES 0/mo | 2 active events | 100/event | M-Pesa only, QRify branding |
| **Starter** | KES 999/mo | 10 active events | 500/event | SMS tickets, org branding, attendee CSV export |
| **Pro** | KES 3,499/mo | Unlimited | Unlimited | Real-time dashboard, webhooks, Stripe card, bulk upload |
| **Enterprise** | KES 9,999/mo | Unlimited | Unlimited | Multi-org, white-label email, custom gate IDs, SLA |

### International Pricing (USD)

| Plan | Price | Notes |
|------|-------|-------|
| **Free** | $0/mo | Same limits as Kenya Free |
| **Starter** | $9/mo | Stripe card payments |
| **Pro** | $29/mo | Full feature parity with Kenya Pro |
| **Enterprise** | $99/mo | Custom SLA |

No per-ticket commission on any plan. Subscription is the only revenue source.
This is the direct counter to Eventbrite's #1 complaint.

### New Model Fields — `Organization` (Phase 1)

```python
# Add to apps/core/models.py Organization:
plan = CharField(max_length=20, choices=[('free','Free'),('starter','Starter'),
                  ('pro','Pro'),('enterprise','Enterprise')], default='free')
plan_expires_at = DateTimeField(null=True, blank=True)
stripe_customer_id = CharField(max_length=255, blank=True)

def is_plan_active(self):
    if self.plan == 'free': return True
    return self.plan_expires_at and self.plan_expires_at > timezone.now()

def can_create_event(self):
    limits = {'free': 2, 'starter': 10}
    limit = limits.get(self.plan)
    return limit is None or self.events.count() < limit
```

Migration: `apps/core/migrations/0002_organization_plan.py`

---

## Current Baseline (Sessions 1–3) — All Working ✅

| Feature | File |
|---------|------|
| M-Pesa Daraja STK Push (real OAuth + STK Push; stub when `MPESA_PASSKEY` empty) | `apps/events/services.py` |
| Cryptographic ticket signing (Django Signer — UUID pre-signed before DB write) | `apps/events/services.py` |
| `MPesaCallbackView`: PENDING → ACTIVE on `ResultCode==0`, emails QR ticket | `apps/events/api.py` |
| `TicketPurchaseView`: PENDING ticket + oversell guard + phone validation (2547XXXXXXXX) | `apps/events/views.py` |
| Bulk CSV upload → Celery → signed QR → email | `apps/events/tasks.py` |
| `OrganizerRequiredMixin` (`is_organizer` check on all organizer views) | `apps/core/views.py` |
| Organization auto-creates on signup | `apps/core/auth_views.py` |
| `EventViewSet` with `perform_update`/`perform_destroy` ownership guards | `apps/events/api.py` |
| `ScanTicketView` with optional `event_id` scoping (returns 403 on mismatch) | `apps/events/api.py` |
| Public event listing (`/events/`) + purchase flow (`/events/<pk>/buy/`) | `apps/events/views.py` |
| HTMX tier CRUD (`_tier_list.html` partial) | `apps/events/views.py` |
| Dashboard: tickets sold, active events, revenue in KES | `apps/core/views.py` |
| Rate limiting (`django_ratelimit` on decoder 30/m + public QR gen 50/h) | `qrify/settings.py` |
| Admin registered for all models | `apps/core/admin.py`, `apps/events/admin.py` |
| Mobile hamburger menu | `templates/base.html` |
| Sold-out indicators on `event_list` + `event_buy` | `templates/events/` |
| `EventForm.clean()`: end_datetime must be after start_datetime | `apps/events/forms.py` |
| `TicketTierForm`: price > 0 and allocation > 0 validation | `apps/events/forms.py` |
| 19 passing pytest tests | `apps/events/tests.py` |

---

## Remaining Polish Items (from Original Audit)

These were low-priority items from the original 22-item audit. Include in Phase 1 sprint:

| # | Item | File(s) | Effort |
|---|------|---------|--------|
| P1 | `Organization.logo` + `primary_color` fields exist on model but unused in any template | `event_list.html`, `event_buy.html` | XS |
| P2 | `TicketTier.features` JSONField exists in model/serializer but no UI to populate or display | `forms.py`, `_tier_list.html` | S |
| P3 | `CheckInLog.gate_id` always blank — scanner never sends it | `scan.html`, `serializers.py`, `api.py` | XS |
| P4 | Bulk upload is fire-and-forget — organizer has no progress feedback after submit | `views.py`, `event_detail.html` | S |
| P5 | Scanner audio beep hardcoded to external mixkit CDN — fragile dependency | `scan.html`, `static/audio/` | XS |
| P6 | `MPESA_CALLBACK_URL` setting defaults to `'https://example.com/...'` | `settings.py`, `.env.example` | XS |

---

## Phase 1: Trust & Kenya Foundation

**Goal**: Ship these before any paid launch. These make QRify viable and trustworthy
for Kenyan organizers and directly address the fake-ticket epidemic.

---

### P1-1 — SMS Ticket Delivery via Africa's Talking ⭐⭐⭐⭐⭐

**Why first**: SMS has near-100% read rate in Kenya vs ~50% email open rate.
Every ticket buyer gets a confirmation SMS with a verification link immediately after M-Pesa confirms.
Organizers on Free plan still get email; SMS is a Starter+ upsell.

**Package**: `africastalking`

**New settings** (`qrify/settings.py`):
```
AT_USERNAME = os.environ.get('AT_USERNAME', 'sandbox')
AT_API_KEY  = os.environ.get('AT_API_KEY', '')
AT_SENDER_ID = os.environ.get('AT_SENDER_ID', 'QRify')
```

**New file** `apps/events/sms.py`:
```python
import africastalking
from django.conf import settings

def send_ticket_sms(phone, attendee_name, event_title, verify_url):
    africastalking.initialize(settings.AT_USERNAME, settings.AT_API_KEY)
    sms = africastalking.SMS
    msg = (f"Hi {attendee_name or 'there'}! Your {event_title} ticket is confirmed. "
           f"Verify: {verify_url}")
    sms.send(msg, [phone], sender_id=settings.AT_SENDER_ID)
```

**Model change** (`apps/events/models.py`):
- `Ticket`: add `attendee_phone = CharField(max_length=20, blank=True)`
- Migration: `apps/events/migrations/0003_ticket_attendee_phone.py`

**Wiring**:
- `apps/events/api.py` → `MPesaCallbackView`: call `send_ticket_sms()` after email on `ResultCode==0`
- `apps/events/tasks.py` → `generate_bulk_tickets()`: read optional `phone` CSV column, SMS after email
- `apps/events/views.py` → `TicketPurchaseView.post()`: save phone to `ticket.attendee_phone`

**Gating**: Starter plan and above.

---

### P1-2 — Public Ticket Verification Page ⭐⭐⭐⭐⭐

**Why**: Attendees verify their ticket is genuine before event day — directly addressing the
fake ticket / WhatsApp scam epidemic in Kenya. The SMS link (P1-1) and email both point here.
The page rendering itself proves the signature is valid (impossible to fake without the secret key).

**New URL** (`apps/events/urls.py`):
```python
path('tickets/<str:token>/verify/', TicketVerifyView.as_view(), name='ticket_verify')
```

**New view** `TicketVerifyView` (`apps/events/views.py`):
- No auth required (public)
- `TicketSigner().unsign(token)` → `BadSignature` renders tamper-detection error page
- Generates inline QR code as base64 PNG
- New setting: `SITE_URL = os.environ.get('SITE_URL', 'http://localhost:8000')`

**New template** `templates/events/ticket_verify.html`:
- Event title, date, location | Attendee name | Tier name
- Status badge: ACTIVE = green, CHECKED_IN = amber, REVOKED = red
- Inline QR code image
- Prominent **"✓ AUTHENTIC TICKET"** banner
- Attendee email masked (show only first 3 chars + `***@domain.com`) for privacy

---

### P1-3 — Organization Branding on Event Pages ⭐⭐⭐⭐

**Why**: `Organization.logo` and `Organization.primary_color` are defined but unused.
Organizers paying for Starter want their brand visible — not QRify's generic styling.
Also needed for the ticket verify page and email templates.

**Template changes**:
- `templates/events/event_list.html`: Replace static SVG with org logo img (`logo.url`); fallback to SVG
- `templates/events/event_buy.html`: Add org logo + "Organized by [Name]" header above event info panel
- `templates/events/ticket_verify.html`: Org logo in page header (new page, P1-2)

**New view** `OrgProfileView` (`apps/core/views.py`):
- Inherits `LoginRequiredMixin + OrganizerRequiredMixin + UpdateView`
- Model: `Organization`, fields: `['name', 'logo', 'primary_color']`

**New URL** (`apps/core/urls.py`):
```python
path('org/settings/', OrgProfileView.as_view(), name='org_settings')
```

**New template** `templates/core/org_settings.html`:
- Logo upload with live preview
- `<input type="color">` for primary_color
- Org name field

**Nav change** (`templates/base.html`): Add "Org Settings" + "Billing" links to organizer nav.

---

### P1-4 — Real-Time Check-In Dashboard (HTMX Polling) ⭐⭐⭐⭐

**Why**: Organizers need live scan stats during an event. Zero WebSocket complexity —
HTMX `hx-trigger="every 3s"` polls a stats partial endpoint. This is the flagship Pro feature.

**New views** (`apps/events/views.py`):
- `EventCheckInDashboardView` — full dashboard page (Pro-gated)
- `EventCheckInStatsView` — returns `_checkin_stats.html` partial (polled every 3s)

**Stats queries**:
```python
event.tickets.filter(status='CHECKED_IN').count()
event.tickets.filter(status='ACTIVE').count()     # not yet scanned
event.tickets.filter(status='REVOKED').count()
event.tickets.filter(status='PENDING').count()    # awaiting payment
```

**New URLs** (`apps/events/urls.py`):
```python
path('<uuid:pk>/checkin/', EventCheckInDashboardView.as_view(), name='checkin_dashboard')
path('<uuid:pk>/checkin/stats/', EventCheckInStatsView.as_view(), name='checkin_stats')
```

**New templates**:
- `templates/events/checkin_dashboard.html` — event header, progress bar, HTMX polling div
- `templates/events/_checkin_stats.html` — partial: stat cards (Total / Checked-In / Active /
  Pending / Revoked), progress bar, recent-log table (timestamp, name, tier, gate, result badge)

**Wiring**: Add "Live Check-In Dashboard" link to Quick Actions sidebar in `event_detail.html`.

**Gating**: Pro plan (`required_plan = 'pro'` on `EventCheckInDashboardView`).

---

### P1-5 — Attendee CSV Export ⭐⭐⭐⭐

**Why**: Organizers must own their attendee data. This directly counters Eventbrite's
most-cited complaint (data hostage). Trivial to implement, massive trust signal.

**New view** `AttendeeExportView` (`apps/events/views.py`):
- Returns `text/csv` with `Content-Disposition: attachment; filename="attendees_<event>.csv"`
- Columns: Name, Email, Phone, Tier, Status, Purchased At, Checked In Time
- Scoped to organizer's own events

**New URL** (`apps/events/urls.py`):
```python
path('<uuid:pk>/export/attendees/', AttendeeExportView.as_view(), name='export_attendees')
```

**Template change** (`event_detail.html`): Add "Export Attendees CSV" button to Quick Actions sidebar.

**Gating**: Starter plan.

---

### P1-6 — Subscription Model + Plan Gating ⭐⭐⭐⭐⭐

**Why**: Revenue. Must ship in Phase 1 so all Phase 2 features can be gated correctly.

**Model changes** — see Monetization Model section above for exact fields + methods.

**New `PlanLimitMixin`** (`apps/core/views.py`):
```python
class PlanLimitMixin:
    required_plan = 'free'
    _order = ['free', 'starter', 'pro', 'enterprise']

    def dispatch(self, request, *args, **kwargs):
        org = request.user.organizations.first()
        if not org or not org.is_plan_active():
            messages.error(request, "Your plan has expired. Please renew.")
            return redirect('billing')
        if self._order.index(org.plan) < self._order.index(self.required_plan):
            messages.error(request, f"This requires the {self.required_plan.title()} plan.")
            return redirect('billing')
        return super().dispatch(request, *args, **kwargs)
```

**New billing views** (`apps/core/views.py`):
- `BillingView` — `GET /billing/`: current plan badge, usage stats, pricing table with upgrade CTAs
- `BillingMPesaView` — `POST /billing/subscribe/mpesa/`: STK Push for chosen plan amount

**New URLs** (`apps/core/urls.py`):
```python
path('billing/', BillingView.as_view(), name='billing')
path('billing/subscribe/mpesa/', BillingMPesaView.as_view(), name='billing_mpesa')
```

**New template** `templates/core/billing.html`:
- 4-column pricing table (Free / Starter / Pro / Enterprise) with feature checklist per plan
- Current plan highlighted with badge
- Usage stats: events used / limit, tickets issued this month
- "Upgrade via M-Pesa" button per tier

**Gating applied**:
- `AttendeeExportView` → `required_plan = 'starter'`
- `EventCheckInDashboardView` → `required_plan = 'pro'`
- Webhook views (Phase 2) → `required_plan = 'pro'`

---

### P1-7 — Polish (Remaining Audit Items)

**P1-7a — TicketTier.features UI** (`apps/events/forms.py`, `templates/events/_tier_list.html`):
- Add `features_text = CharField(required=False, label='Perks (comma-separated)')` to `TicketTierForm`
- Override `__init__()` to pre-fill from `instance.features.get('perks', [])` joined by `, `
- Override `save()` to write back `{"perks": [s.strip() for s in features_text.split(',') if s.strip()]}`
- `_tier_list.html`: display small perk badges below tier name

**P1-7b — gate_id in scanner** (`templates/pages/scan.html`, `apps/events/serializers.py`, `apps/events/api.py`):
- `ScanTicketSerializer`: add `gate_id = CharField(required=False, allow_blank=True, max_length=50)`
- `ScanTicketView.post()`: pass `gate_id=validated_data.get('gate_id', '')` to `CheckInLog.objects.create()`
- `scan.html`: read `?gate_id=Main` from URL params, include in POST body

**P1-7c — Bulk upload progress** (`apps/events/views.py`, `templates/events/event_detail.html`):
- `EventBulkUploadView.post()`: store `task.id` in cache key `f'bulk_task_{event.id}'`, return task_id
- New `BulkUploadStatusView`: returns `AsyncResult(task_id).status` + result as HTML fragment
- New URL: `path('<uuid:pk>/bulk-upload/status/', BulkUploadStatusView.as_view(), name='bulk_status')`
- `event_detail.html`: show `<div hx-get="..." hx-trigger="every 2s" hx-swap="outerHTML">Processing...</div>`

**P1-7d — Static audio beep** (`templates/pages/scan.html`, `static/audio/`):
- Add `static/audio/beep-success.mp3` and `static/audio/beep-error.mp3`
- Replace mixkit CDN URL with `{% static 'audio/beep-success.mp3' %}`
- Add `{% load static %}` at top of the block

**P1-7e — Fix MPESA_CALLBACK_URL default** (`qrify/settings.py`, `.env.example`):
- Change default from `'https://example.com/...'` to `''`
- Add `logger.warning(...)` if non-stub mode and URL is empty
- Create `.env.example` documenting every required environment variable

---

## Phase 2: Growth & Subscriptions

**Goal**: Drive organizer subscription upgrades. Ship after first paying customers.

---

### P2-1 — Webhook System (Developer API) ⭐⭐⭐⭐

Opens the developer/agency segment. Organizers integrate QRify into their own systems
and pay for Pro to keep webhooks flowing.

**New model** `WebhookEndpoint` (`apps/core/models.py`):
```python
organization = ForeignKey(Organization, related_name='webhooks')
url = URLField(max_length=500)
events = JSONField(default=list)   # e.g. ['ticket.checked_in', 'ticket.activated']
secret = CharField(max_length=64)  # HMAC secret, auto-generated on save
is_active = BooleanField(default=True)
```
Migration: `apps/core/migrations/0003_webhookendpoint.py`

**New file** `apps/core/webhooks.py` — `dispatch_webhook(org, event_type, payload)`:
- Signs body with `hmac.new(endpoint.secret.encode(), body.encode(), sha256).hexdigest()`
- POSTs to endpoint URL with `X-QRify-Signature: sha256=<hex>` and `X-QRify-Event` headers
- Timeout 10s; logs failures as warnings (no retry in v1)

**New Celery task** `send_webhook(org_id, event_type, payload)` (`apps/events/tasks.py`):
- Async wrapper so webhook delivery never blocks the request/response cycle

**Trigger points**:
- `ScanTicketView.post()` → `send_webhook.delay(org_id, 'ticket.checked_in', {...})`
- `MPesaCallbackView` → `send_webhook.delay(org_id, 'ticket.activated', {...})`
- `generate_bulk_tickets()` → `send_webhook.delay(org_id, 'ticket.created', {...})`

**Webhook management UI**: `GET/POST /org/webhooks/` — list + create + delete endpoints (Pro-gated).

---

### P2-2 — Stripe Card Payments (International) ⭐⭐⭐⭐

Enables diaspora attendees (UK/US Kenyans), international conferences, and card-first markets.

**Package**: `stripe`

**New settings**: `STRIPE_PUBLISHABLE_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`

**New `apps/events/payments.py`**:
```python
def create_checkout_session(ticket, success_url, cancel_url):
    session = stripe.checkout.Session.create(
        payment_method_types=['card'],
        line_items=[{'price_data': {'currency': 'kes',
                                    'product_data': {'name': f"{ticket.tier.name} – {ticket.event.title}"},
                                    'unit_amount': int(ticket.tier.price * 100)},
                     'quantity': 1}],
        metadata={'ticket_id': str(ticket.id)},
        success_url=success_url, cancel_url=cancel_url,
    )
    return session
```

**New `StripeWebhookView`** (`apps/events/api.py`):
- `AllowAny`, verifies `Stripe-Signature` header
- On `checkout.session.completed`: activates PENDING ticket, sends email + SMS + webhook

**New URL** (`qrify/urls.py`):
```python
path('api/stripe/webhook/', StripeWebhookView.as_view(), name='stripe-webhook')
```

**Modified** `TicketPurchaseView` + `event_buy.html`: Payment method toggle (M-Pesa default / Card).
Card path: creates PENDING ticket → redirect to Stripe Checkout URL.

---

### P2-3 — Ticket Revocation UI ⭐⭐⭐⭐

Organizers must be able to cancel fraudulent or duplicate tickets from the dashboard.
Currently only possible via Django admin.

**New `TicketRevokeView`** (`apps/events/views.py`):
- POST: `ticket.status = 'REVOKED'`; creates `CheckInLog(result='INVALID', gate_id='ORGANIZER')`
- Scoped to organizer's own events; prevents re-revoking

**New URL** (`apps/events/urls.py`):
```python
path('<uuid:pk>/tickets/<uuid:ticket_pk>/revoke/', TicketRevokeView.as_view(), name='ticket_revoke')
```

**Template change** (`event_detail.html`): Add paginated Attendees section with Name, Email, Tier, Status,
and a Revoke button (visible only when status is ACTIVE or PENDING).

---

### P2-4 — Promo Codes / Discounts ⭐⭐⭐

Early-bird pricing, influencer codes, and comp tickets are standard for every event promotion.
No Kenyan platform offers this at SMB pricing.

**New model** `PromoCode` (`apps/events/models.py`):
```python
event = ForeignKey(Event, related_name='promo_codes')
code = CharField(max_length=50, unique=True, db_index=True)
discount_type = CharField(choices=[('percent','Percent'), ('fixed','Fixed KES')])
discount_value = DecimalField(max_digits=10, decimal_places=2)
max_uses = PositiveIntegerField(null=True)   # null = unlimited
uses = PositiveIntegerField(default=0)
valid_from = DateTimeField(null=True, blank=True)
valid_until = DateTimeField(null=True, blank=True)
is_active = BooleanField(default=True)
```
Migration: `apps/events/migrations/0004_promocode.py`

**Modified** `TicketPurchaseView.post()`: Validate promo code, apply discount to STK Push amount,
increment `uses` counter atomically (`F('uses') + 1`).

**New views**: `PromoCodeCreateView`, `PromoCodeDeleteView` (HTMX partials on event_detail),
`PromoCodeValidateView` (HTMX for live discount preview on buy page).

**Template change** (`event_buy.html`): Promo code input with HTMX live validation + real-time
discounted price display.

---

### P2-5 — Org-Branded HTML Email Templates ⭐⭐⭐

Replace plain-text emails with `EmailMultiAlternatives` + HTML template.
Makes QRify look professional and gives Starter/Pro organizers brand presence in attendee inboxes.

**New template** `templates/emails/ticket_confirmation.html`:
- Header background: `event.organizer.primary_color`
- Inline org logo (CID attachment)
- Inline QR code image (CID attachment)
- Event details, attendee name, tier name, verify URL

**Gating**: Starter → standard HTML layout. Pro → full org branding (logo + color) applied.

---

### P2-6 — Organizer Staff / Scanner Role ⭐⭐⭐

Large events need dedicated scan staff who shouldn't have full organizer access.

**New model** `OrganizationMember` (`apps/core/models.py`):
```python
organization = ForeignKey(Organization, related_name='members')
user = ForeignKey(User, related_name='org_memberships')
role = CharField(choices=[('scanner','Scanner'), ('manager','Manager')])
accepted = BooleanField(default=False)
class Meta: unique_together = [('organization', 'user')]
```

Invite flow: signed token email link → `OrgMemberAcceptView` sets `accepted=True`.
`ScanTicketView` permission: allow org owner + accepted members with `scanner`/`manager` role.

**Gating**: Pro plan.

---

## Phase 3: International Scale

**Goal**: East Africa expansion and international developer/agency segment.

---

### P3-1 — Offline Check-In PWA (Service Worker + IndexedDB) ⭐⭐⭐⭐⭐

Kenyan venues frequently have poor internet. A dropped connection mid-event means no check-ins.
This is universally the #1 operational pain point organizers cannot solve with any consumer platform.

Convert `scan.html` to a Progressive Web App:
- Service worker caches scanner HTML, JS, CSS assets
- On "Go Live" button: pre-downloads event's `ACTIVE` ticket token list into IndexedDB
- When offline: validates token against local token list, records check-in in IndexedDB queue
- On reconnect: syncs queue to `/api/v1/scan/`, shows sync status

**New files**:
- `static/js/scanner-sw.js` — Service Worker (cache strategy + background sync)
- `static/js/scanner-idb.js` — IndexedDB wrapper for local token store + check-in queue
- New API: `GET /api/v1/events/<id>/ticket-manifest/` — returns active token list (Pro, JWT auth)

---

### P3-2 — MTN / Airtel Money Integration ⭐⭐⭐

Africa's Talking Payments API supports MTN Uganda, Airtel Kenya/Uganda/Tanzania, Equitel.
Same flow as M-Pesa; enables Uganda, Tanzania, Rwanda expansion with no new architecture.

**New service** (`apps/events/services.py` — `ATPaymentService`):
```python
def initiate_checkout(amount, phone, currency, metadata): ...
```

**Gating**: Enterprise plan. **Target markets**: Uganda, Tanzania, Rwanda.

---

### P3-3 — Multi-Currency Display ⭐⭐⭐

Add `currency = CharField(max_length=3, default='KES')` to `Event` model.
Display prices in event currency on all public pages. Display-only conversion via open exchange rates.

---

### P3-4 — Swahili Language Support ⭐⭐

Django i18n (`django.utils.translation`). `LANGUAGES = [('en','English'),('sw','Kiswahili')]`.
`locale/sw/LC_MESSAGES/django.po` translation file. Tailwind RTL support not needed (Swahili is LTR).

---

### P3-5 — Event Duplication ⭐⭐⭐

**New `EventDuplicateView`** (`apps/events/views.py`):
- POST: copies Event + all TicketTiers (no tickets), title appended with "(Copy)"
- Saves with `is_published=False` so organizer can review before going live

---

### P3-6 — API Key Authentication (Public API) ⭐⭐⭐

`Organization.api_key` already auto-generates on save. Wire it into DRF:
- New `APIKeyAuthentication` class: reads `Authorization: Api-Key <key>` header
- Add to `DEFAULT_AUTHENTICATION_CLASSES` in settings
- `GET /org/api-key/` — view + regenerate button on Org Settings page
- Auto-documented via drf-spectacular at `/api/docs/`

---

## Implementation Order

```
════════════════════════════════════════════════════
  PHASE 1  —  Ship before paid launch
════════════════════════════════════════════════════
   1. P1-7e  Fix MPESA_CALLBACK_URL default + create .env.example        [XS]
   2. P1-7d  Static audio beep (add mp3 files, update scan.html)         [XS]
   3. P1-7b  gate_id in scanner serializer + scan.html                   [XS]
   4. P1-7a  TicketTier.features UI (forms.py + _tier_list.html)         [S]
   5. P1-2   Public ticket verify page (TicketVerifyView + template)     [S]
   6. P1-1   SMS via Africa's Talking (sms.py + attendee_phone field)    [M]
   7. P1-3   Org branding in templates + OrgProfileView                  [S]
   8. P1-5   Attendee CSV export (AttendeeExportView)                    [XS]
   9. P1-6   Subscription model (Organization plan fields + migration)   [M]
  10. P1-6   PlanLimitMixin + billing page (BillingView + template)      [M]
  11. P1-4   Real-time check-in dashboard (HTMX 3s polling)              [M]
  12. P1-7c  Bulk upload progress (BulkUploadStatusView + HTMX)          [S]

════════════════════════════════════════════════════
  PHASE 2  —  After first paying customers
════════════════════════════════════════════════════
  13. P2-3   Ticket revocation UI + attendees table on event_detail      [S]
  14. P2-5   Org-branded HTML email templates                            [M]
  15. P2-1   Webhook system (model + webhooks.py + send_webhook task)    [M]
  16. P2-2   Stripe card payments (payments.py + webhook + buy toggle)   [M]
  17. P2-4   Promo codes (model + views + buy page HTMX input)           [M]
  18. P2-6   Org staff / scanner role (model + invite flow)              [L]

════════════════════════════════════════════════════
  PHASE 3  —  Growth & international scale
════════════════════════════════════════════════════
  19. P3-6   API key auth (DRF class + org settings UI)                  [S]
  20. P3-1   Offline check-in PWA (service worker + IndexedDB)           [XL]
  21. P3-5   Event duplication                                           [S]
  22. P3-3   Multi-currency display (Event.currency field)               [S]
  23. P3-2   MTN/Airtel Money (Africa's Talking Payments)                [L]
  24. P3-4   Swahili i18n                                                [M]
```

---

## New Files to Create

| File | Purpose |
|------|---------|
| `apps/events/sms.py` | Africa's Talking SMS sender |
| `apps/events/payments.py` | Stripe checkout session helper |
| `apps/core/webhooks.py` | Webhook dispatcher (HMAC signing + HTTP delivery) |
| `templates/events/ticket_verify.html` | Public ticket verification page |
| `templates/events/checkin_dashboard.html` | Real-time check-in dashboard |
| `templates/events/_checkin_stats.html` | HTMX stats partial (polled every 3s) |
| `templates/core/billing.html` | Subscription billing + pricing table |
| `templates/core/org_settings.html` | Org profile (logo + color + name) |
| `templates/emails/ticket_confirmation.html` | HTML email with org branding + inline QR |
| `static/audio/beep-success.mp3` | Local scanner success audio |
| `static/audio/beep-error.mp3` | Local scanner error audio |
| `.env.example` | Every required env var documented with descriptions |

---

## Files to Modify

| File | Change |
|------|--------|
| `apps/core/models.py` | Add `plan`, `plan_expires_at`, `stripe_customer_id` to `Organization`; add `OrganizationMember`, `WebhookEndpoint` |
| `apps/core/views.py` | Add `PlanLimitMixin`, `OrgProfileView`, `BillingView`, `BillingMPesaView` |
| `apps/core/urls.py` | Add `/org/settings/`, `/billing/`, `/billing/subscribe/mpesa/` |
| `apps/events/models.py` | Add `Ticket.attendee_phone`; add `PromoCode` model |
| `apps/events/views.py` | Add `TicketVerifyView`, `AttendeeExportView`, `EventCheckInDashboardView`, `EventCheckInStatsView`, `TicketRevokeView`, `PromoCodeCreateView`, `PromoCodeDeleteView`, `PromoCodeValidateView`, `BulkUploadStatusView` |
| `apps/events/api.py` | Add `StripeWebhookView`; update `ScanTicketView` to pass `gate_id` + fire webhook task |
| `apps/events/serializers.py` | Add `gate_id` field to `ScanTicketSerializer` |
| `apps/events/tasks.py` | Add `send_webhook` Celery task; add SMS send to `generate_bulk_tickets` |
| `apps/events/forms.py` | Add `features_text` to `TicketTierForm` with JSONField conversion |
| `apps/events/urls.py` | Add verify, export, checkin dashboard, checkin stats, revoke, promo, bulk-status URLs |
| `qrify/settings.py` | Add `AT_*`, `STRIPE_*`, `SITE_URL` env vars; fix `MPESA_CALLBACK_URL` default |
| `qrify/urls.py` | Add Stripe webhook URL |
| `requirements.txt` | Add `africastalking`, `stripe` |
| `templates/events/event_list.html` | Org logo in event cards |
| `templates/events/event_buy.html` | Org branding header + payment method toggle + promo code input |
| `templates/events/event_detail.html` | Export button, dashboard link, attendees table, bulk progress HTMX |
| `templates/pages/scan.html` | gate_id URL param + static audio refs + PWA registration (Phase 3) |
| `templates/base.html` | Add Billing + Org Settings links to organizer nav |

---

## Verification Checklist

```bash
# Run after every sprint
python manage.py makemigrations && python manage.py migrate
python manage.py check
pytest apps/events/tests.py -v

# Phase 1 manual flows
# ✓ Signup → org created with plan='free'
# ✓ Create event → publish → attendee buys ticket (M-Pesa STK) → callback fires
#   → ticket status ACTIVE → email received → SMS received with verify link
# ✓ Visit /events/tickets/<token>/verify/ → "✓ AUTHENTIC TICKET" shown with QR code
# ✓ Tamper with token → error page (invalid/tampered ticket)
# ✓ Event detail → Export Attendees CSV → correct columns, all attendees present
# ✓ Event detail → Live Check-In Dashboard → stat cards update every 3s after scan
# ✓ Org Settings → upload logo + pick color → logo appears on event_list + event_buy
# ✓ Billing page → upgrade to Starter via M-Pesa STK → plan='starter' saved
# ✓ Free plan user tries Export CSV → redirected to /billing/ with plan gate message

# Phase 2 manual flows
# ✓ Payment method = Card → creates PENDING ticket → redirect to Stripe Checkout
#   → Stripe webhook fires → ticket ACTIVE → email + SMS + org webhook fired
# ✓ Revoke ticket from event detail → status=REVOKED → verify page shows REVOKED badge
# ✓ Create promo code (20% off) → apply on buy page → STK Push amount is 80% of price
# ✓ Register webhook endpoint → buy ticket → org receives POST with X-QRify-Signature header
```
