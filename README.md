# World Heritage Project

A Flask web application for location-based UNESCO World Heritage discovery. The
project serves a static newspaper-style frontend, a dedicated World Heritage
details page, subscription checkout with Stripe, proximity notifications by
email/SMS, translation, AI-assisted site questions, and GDPR-oriented data
cleanup endpoints.

The application is designed to run as one Python service. There is no Node.js
frontend build step.

## Contents

- [What The App Does](#what-the-app-does)
- [Tech Stack](#tech-stack)
- [Client Install Checklist](#client-install-checklist)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Environment Variables](#environment-variables)
- [Running The App](#running-the-app)
- [Database](#database)
- [Tests](#tests)
- [API Reference](#api-reference)
- [External Services](#external-services)
- [Deployment Notes](#deployment-notes)
- [Operational Notes](#operational-notes)
- [Troubleshooting](#troubleshooting)

## What The App Does

- Shows a publisher/newspaper landing page with a World Heritage discovery
  popup.
- Resolves the visitor location using browser geolocation first, then IP
  geolocation, then a fallback publisher location.
- Finds the nearest UNESCO World Heritage site from the UNESCO open data feed.
- Caches UNESCO site data and site images locally to keep the app usable if
  remote services are slow or unavailable.
- Supports multiple UI/content languages through translation endpoints.
- Lets visitors subscribe with email and phone number.
- Requires BankID authentication before starting Stripe payment.
- Uses a Stripe PaymentIntent for card payment.
- Activates subscriptions after Stripe payment verification.
- Sends location-based notifications by email and/or SMS.
- Lets subscribers mute future alerts for a site they have already visited.
- Provides an AI question box on a dedicated site page.
- Saves AI answers in a JSON index and rebuilds a downloadable PDF archive.
- Includes GDPR purge preview and purge endpoints for old cancelled/expired
  subscriptions.

## Tech Stack

- Python 3
- Flask
- Flask-CORS
- Flask-SQLAlchemy
- SQLite by default
- Static HTML, CSS, and vanilla JavaScript frontend
- BankID RP API for identity verification before payment
- Stripe PaymentIntents and Stripe.js for payments
- Google Gemini through `google-generativeai` for AI answers
- `deep-translator` for translation
- UNESCO Open Data API and UNESCO website pages for site data
- `ipapi.co` for IP-based approximate location
- SMTP for email notifications
- HelloSMS for SMS notifications
- Pytest for automated tests

## Client Install Checklist

The client needs the following installed locally:

1. Python 3.11 or newer
   - Download from <https://www.python.org/downloads/>.
   - On Windows, enable "Add python.exe to PATH" during installation.

2. pip
   - Usually installed automatically with Python.
   - Check with `python -m pip --version`.

3. Git
   - Needed only if the client will clone the project from a repository.
   - Download from <https://git-scm.com/downloads>.

4. Internet access
   - Required for dependency installation.
   - Required at runtime for live UNESCO data, translation, IP geolocation,
     Stripe, Gemini, SMTP, and HelloSMS features.

5. Optional service accounts
   - Stripe account and test/live secret key for payment checkout.
   - BankID RP certificate bundle for BankID test or production authentication.
   - Google Gemini API key for AI answers.
   - SMTP mailbox credentials for real email notifications.
   - HelloSMS credentials for real SMS notifications.

No Node.js, npm, or frontend package manager is required.

## Project Structure

```text
world-heritage-project/
  app.py                     Flask app factory and blueprint registration
  config.py                  Environment-based application settings
  requirements.txt           Python dependencies
  migrate_db.py              SQLite schema migration helper
  check_subscriptions.py     Prints stored subscriptions for debugging
  bankid/
    bankid_routes.py         BankID auth and collect endpoints
    bankid_service.py        BankID RP API and session verification logic
  data/
    sites.json               Local fallback World Heritage seed data
  frontend/
    index.html               Main newspaper/popup page
    details.html             Dedicated World Heritage site page
    payment.html             BankID and Stripe card payment page
    payment-success.html     Stripe success/verification page
    css/
      styles.css             Frontend styles
    js/
      api.js                 Frontend API URL helper
      main.js                Main page behavior
      details.js             Details page behavior
      payment.js             BankID polling and Stripe card confirmation
      payment-success.js     Stripe success behavior
      ui-preferences.js      Theme/language preference behavior
  models/
    database.py              SQLAlchemy database models
  routes/
    *_routes.py              Flask API and frontend route modules
  services/
    *_service.py             Business logic and external integrations
  tests/
    test_*.py                Pytest test suite
```

Runtime-generated files are intentionally ignored by Git:

- `.env`
- `.venv/`
- `instance/`
- `*.db`
- `data/cache/`
- `.pytest_cache/`
- `__pycache__/`

## Quick Start

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks virtual environment activation, run this once in the same
terminal window and then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Create a `.env` file in the project root:

```env
SECRET_KEY=change-this-local-secret
FLASK_DEBUG=True
DOMAIN=http://127.0.0.1:5000
NOTIFICATION_MODE=console
HELLOSMS_DRY_RUN=true
```

Start the app:

```powershell
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

Health check:

```text
http://127.0.0.1:5000/api/health
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
SECRET_KEY=change-this-local-secret
FLASK_DEBUG=True
DOMAIN=http://127.0.0.1:5000
NOTIFICATION_MODE=console
HELLOSMS_DRY_RUN=true
```

Start the app:

```bash
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Environment Variables

Configuration is loaded from `.env` by `python-dotenv`. The app has safe local
defaults for demo mode, but production-like payment, AI, and notifications need
real credentials.

### Minimum Local `.env`

Use this for a basic local demo without real payment, email, or SMS sending:

```env
SECRET_KEY=change-this-local-secret
FLASK_DEBUG=True
DOMAIN=http://127.0.0.1:5000
NOTIFICATION_MODE=console
HELLOSMS_DRY_RUN=true
```

### Full `.env` Template

```env
# Flask
SECRET_KEY=change-this-secret
FLASK_DEBUG=False
DOMAIN=http://127.0.0.1:5000

# Database
DATABASE_URL=sqlite:///world_heritage.db

# AI
GOOGLE_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
AI_ANSWER_MODE=auto

# Stripe
STRIPE_SECRET_KEY=
STRIPE_PUBLISHABLE_KEY=
STRIPE_CA_BUNDLE=
STRIPE_RELAX_X509_STRICT=False

# BankID test environment
BANKID_API_BASE_URL=https://appapi2.test.bankid.com/rp/v6.0
BANKID_CERT_PATH=certs/rp_cert.pem
BANKID_KEY_PATH=certs/rp_key.pem
BANKID_CA_PATH=certs/bankid_ca.pem
BANKID_END_USER_IP=127.0.0.1
BANKID_REQUEST_TIMEOUT_SECONDS=15
BANKID_VERIFICATION_TTL_SECONDS=600

# Session cookies
SESSION_COOKIE_SECURE=False

# Translation
MYMEMORY_EMAIL=

# Notifications
NOTIFICATION_MODE=console
NOTIFICATION_RADIUS_KM=150
NOTIFICATION_COOLDOWN_HOURS=24

# Email notifications
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=

# SMS notifications through HelloSMS
HELLOSMS_USERNAME=
HELLOSMS_PASSWORD=
HELLOSMS_FROM=WorldHeritage
HELLOSMS_DRY_RUN=true
```

### Variable Reference

| Variable | Required | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | Recommended | Flask secret key. Change this for every deployed environment. |
| `FLASK_DEBUG` | No | `True` enables debug mode for local development. Use `False` in production. |
| `DOMAIN` | Recommended | Public/base URL used in Stripe redirects and notification links. Local default is `http://127.0.0.1:5000`. |
| `DATABASE_URL` | No | SQLAlchemy database URL. Defaults to SQLite. |
| `GOOGLE_API_KEY` | Optional | Enables Gemini AI answers. Without it, the app returns a local fallback answer. |
| `GEMINI_MODEL` | Optional | Gemini model name. Default: `gemini-2.5-flash`. |
| `AI_ANSWER_MODE` | Optional | Reserved app setting for AI behavior. Default: `auto`. |
| `STRIPE_SECRET_KEY` | Required for payments | Stripe secret API key, for example a `sk_test_...` key while testing. |
| `STRIPE_PUBLISHABLE_KEY` | Required for payments | Stripe.js publishable key, for example a `pk_test_...` key while testing. |
| `STRIPE_CA_BUNDLE` | Optional | Stripe TLS CA mode/path. Leave empty or use `certifi`; on Windows certificate issues, try `windows`. |
| `STRIPE_RELAX_X509_STRICT` | Optional | Set `True` only if needed for local certificate-chain compatibility. |
| `BANKID_API_BASE_URL` | Required for BankID | BankID RP API URL. Defaults to the BankID test environment. |
| `BANKID_CERT_PATH` | Required for BankID | Local RP certificate path. Default: `certs/rp_cert.pem`. |
| `BANKID_KEY_PATH` | Required for BankID | Local RP private-key path. Default: `certs/rp_key.pem`. |
| `BANKID_CA_PATH` | Required for BankID | Local BankID CA certificate path. Default: `certs/bankid_ca.pem`. |
| `BANKID_END_USER_IP` | Required for BankID | BankID end-user IP. Keep `127.0.0.1` for local test mode. |
| `BANKID_REQUEST_TIMEOUT_SECONDS` | No | Timeout for each BankID RP API request. Default: `15`. |
| `BANKID_VERIFICATION_TTL_SECONDS` | No | How long a completed BankID verification can be used to start a Stripe payment. Default: `600`. |
| `SESSION_COOKIE_SECURE` | Recommended for HTTPS | Set `True` in an HTTPS deployment so the browser only sends the session cookie over HTTPS. Keep `False` for local HTTP development. |
| `MYMEMORY_EMAIL` | Optional | Reserved translation-related setting. Current translation code uses `deep-translator`. |
| `NOTIFICATION_MODE` | No | `console` logs notifications locally. `hellosms` enables real SMS provider handling and SMTP email handling. |
| `NOTIFICATION_RADIUS_KM` | No | Maximum distance from a site before proximity notifications trigger. Default: `150`. |
| `NOTIFICATION_COOLDOWN_HOURS` | No | Prevents duplicate alerts for the same subscription/site. Default: `24`. |
| `SMTP_HOST` | Required for real email | SMTP server hostname. |
| `SMTP_PORT` | Required for real email | SMTP port. Default: `587`. |
| `SMTP_USERNAME` | Required for real email | SMTP login username. |
| `SMTP_PASSWORD` | Required for real email | SMTP login password. |
| `SMTP_FROM_EMAIL` | Required for real email | Sender address for outgoing email notifications. |
| `HELLOSMS_USERNAME` | Required for real SMS | HelloSMS API username. |
| `HELLOSMS_PASSWORD` | Required for real SMS | HelloSMS API password. |
| `HELLOSMS_FROM` | Optional | SMS sender name. Default: `WorldHeritage`. |
| `HELLOSMS_DRY_RUN` | Recommended | `true` asks HelloSMS to run in test mode. Use `false` only when ready to send real SMS messages. |

## Running The App

The Flask app serves both the frontend and backend.

```powershell
python app.py
```

Available pages:

- `http://127.0.0.1:5000/`
- `http://127.0.0.1:5000/details?site=karlskrona`
- `http://127.0.0.1:5000/payment`
- `http://127.0.0.1:5000/payment-success?payment_intent=...`
- `http://127.0.0.1:5000/payment-cancelled`

Do not run a separate frontend build. The frontend files under `frontend/` are
served directly by Flask.

## Database

The app uses SQLAlchemy and creates missing tables automatically during startup.
By default, it uses SQLite:

```env
DATABASE_URL=sqlite:///world_heritage.db
```

For Flask instance-relative SQLite paths, the database is usually created under:

```text
instance/world_heritage.db
```

Main tables:

- `subscriptions`
- `notification_logs`

If an existing local SQLite database was created before newer columns were
added, run:

```powershell
python migrate_db.py
```

To print existing subscriptions for debugging:

```powershell
python check_subscriptions.py
```

For production, SQLite is fine for a small demo. If using another database,
install the matching SQLAlchemy driver and update `DATABASE_URL`.

## Tests

Run the test suite from the project root with the virtual environment active:

```powershell
python -m pytest
```

The tests cover:

- Health check
- Site lookup and UNESCO data normalization
- Translation endpoints
- AI input validation
- BankID input validation, session verification, and payment gating
- Stripe configuration/session handling
- Subscription activation, cancellation, and muting
- Notification sending and cooldown behavior
- GDPR preview behavior

Some tests and app startup paths can create local SQLite/cache files. These are
ignored by Git.

## API Reference

### Frontend Pages

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Main newspaper-style landing page. |
| `GET` | `/details` | Dedicated World Heritage site page. Query: `site`, optional `lang`, optional `subscription_id`. |
| `GET` | `/payment` | BankID authentication and Stripe card payment page. |
| `GET` | `/payment-success` | Stripe success page. Query: `payment_intent`. |
| `GET` | `/payment-cancelled` | Payment cancelled page. |

### Health

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Backend health check. |

### Sites

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/sites/` | Lists World Heritage sites. Query: optional `lang`, optional `refresh=true`. |
| `GET` | `/api/sites/<site_id>` | Returns one site with cached/fetched UNESCO details. Query: optional `lang`, optional `refresh=true`. |
| `GET` | `/api/sites/nearby?lat=<lat>&lon=<lon>` | Finds the nearest World Heritage site. Query: optional `lang`. |
| `POST` | `/api/sites/cache-image` | Downloads and stores one remote site image locally. JSON: `site_id`, `image_url`. |
| `GET` | `/api/sites/cached-image/<filename>` | Serves a cached site image. |

Example:

```text
GET /api/sites/nearby?lat=56.1612&lon=15.5869&lang=en
```

### Translation

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/translation/languages` | Lists supported languages. |
| `POST` | `/api/translation/text` | Translates one text string. JSON: `text`, `target_language`. |
| `POST` | `/api/translation/payload` | Translates nested JSON content. JSON: `payload`, `target_language`. |

Supported language codes in the service:

- `en`
- `sv`
- `de`
- `fr`
- `es`
- `it`
- `ar`
- `uk`
- `pl`

### AI

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/ai/ask` | Asks a site-specific AI question. JSON: `site_id`, `question`, optional `language`. |
| `GET` | `/api/ai/site-cache/<site_id>` | Returns cached AI answers for a site. Query: optional `language`. |
| `GET` | `/api/ai/answers-pdf` | Downloads the generated AI answer archive PDF. |

The AI endpoint only answers about the selected site. Answers are cached in:

```text
data/cache/ai_answers/
```

### Payments

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/payments/checkout` | Prepares a pending subscription before BankID. JSON: `email`, `phone`, optional `site_id`. |
| `GET` | `/api/payments/context` | Checks that a pending payment exists in the current session. |
| `POST` | `/api/payments/payment-intent` | Creates a Stripe PaymentIntent only after BankID succeeds. |
| `GET` | `/api/payments/verify-intent/<payment_intent_id>` | Retrieves a PaymentIntent and activates the matching subscription if it succeeded. |

### BankID

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/bankid/auth` | Starts BankID test authentication. JSON: `personalNumber`. |
| `POST` | `/bankid/collect` | Polls the active BankID order. JSON: `orderRef`. |

For local payment testing, set:

```env
STRIPE_SECRET_KEY=sk_test_your_key_here
STRIPE_PUBLISHABLE_KEY=pk_test_your_key_here
DOMAIN=http://127.0.0.1:5000
```

### Subscriptions

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/subscriptions/<subscription_id>` | Returns one subscription. |
| `POST` | `/api/subscriptions/<subscription_id>/cancel` | Cancels a subscription. |
| `POST` | `/api/subscriptions/<subscription_id>/mute-site` | Mutes future alerts for a site. JSON: `site_id`. |

Phone numbers must use international format, for example:

```text
+46701234567
```

### Notifications

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/notifications/health` | Notification service health check. |
| `POST` | `/api/notifications/proximity-check` | Checks whether a subscription is near a site and sends alerts if needed. JSON: `subscription_id`, `latitude`, `longitude`, optional `channel`. |
| `POST` | `/api/notifications/notify-subscriber` | Sends a manual site notification to an existing subscription. JSON: `subscription_id`, `site_id`, optional `channel`, optional `force`. |
| `GET` | `/api/notifications/logs/<subscription_id>` | Returns notification logs for one subscription. |

Notification channels:

- `email`
- `sms`
- `both`

For local development, keep:

```env
NOTIFICATION_MODE=console
```

This prints notifications to the Flask terminal instead of sending real email or
SMS.

### Direct Notification API

The provider-agnostic endpoint is intended for integrations that already know
the recipient. It does not expose SMTP or HelloSMS details to callers.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/notification/send` | Sends one direct email or SMS notification. JSON: `channel`, `to`, `message`, optional `subject`, optional `user_id`, optional `site_id`. |

Supported direct notification channels:

- `email`
- `sms`

Successful requests return `200` with the selected channel. Validation errors
return `400`; duplicate direct notifications with the same site cooldown key
return `429`; provider failures return `500`.

### Location

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/location/ip` | Returns approximate location from the request IP. |

The app does not store IP addresses in the database.

### GDPR

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/gdpr/preview?days_old=365` | Previews old cancelled/expired subscriptions eligible for purge. |
| `POST` | `/api/gdpr/purge` | Deletes old cancelled/expired subscriptions and their notification logs. JSON: optional `days_old`. |

## External Services

### UNESCO Data

The app fetches live World Heritage data from the UNESCO Open Data API and
normalizes the records for frontend use. If the UNESCO API is unavailable, the
app falls back to `data/sites.json`.

Generated UNESCO caches are stored under:

```text
data/cache/unesco/
```

### Stripe

Payments require both Stripe keys. The backend creates a PaymentIntent only
after BankID authentication succeeds in the same browser session.

Local testing:

```env
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
DOMAIN=http://127.0.0.1:5000
```

Production:

```env
FLASK_DEBUG=False
DOMAIN=https://your-production-domain.example
STRIPE_SECRET_KEY=sk_live_...
STRIPE_PUBLISHABLE_KEY=pk_live_...
```

Keep Stripe live keys out of Git and only place them in the deployed
environment.

### BankID

BankID test authentication uses the local RP certificate pair and test CA:

```env
BANKID_API_BASE_URL=https://appapi2.test.bankid.com/rp/v6.0
BANKID_CERT_PATH=certs/rp_cert.pem
BANKID_KEY_PATH=certs/rp_key.pem
BANKID_CA_PATH=certs/bankid_ca.pem
BANKID_END_USER_IP=127.0.0.1
BANKID_REQUEST_TIMEOUT_SECONDS=15
BANKID_VERIFICATION_TTL_SECONDS=600
```

The certificate, key, and CA files must be PEM encoded. Relative paths are
resolved from the project root. Keep `certs/rp_key.pem` local. PEM files under
`certs/` are ignored by Git.

### Gemini AI

AI answers work best with:

```env
GOOGLE_API_KEY=your_google_api_key
GEMINI_MODEL=gemini-2.5-flash
```

If `GOOGLE_API_KEY` is missing, the app still responds using saved/local site
information as a fallback.

### Translation

Translation uses `deep-translator` and supports the language codes listed in the
Translation API section. It needs internet access for non-English translations.
If the translation provider fails, the app returns the original text.

### Email

Real email notification sending requires SMTP settings and a non-console
notification mode:

```env
NOTIFICATION_MODE=hellosms
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your_username
SMTP_PASSWORD=your_password
SMTP_FROM_EMAIL=no-reply@example.com
```

### SMS

Real SMS notification sending uses HelloSMS:

```env
NOTIFICATION_MODE=hellosms
HELLOSMS_USERNAME=your_username
HELLOSMS_PASSWORD=your_password
HELLOSMS_FROM=WorldHeritage
HELLOSMS_DRY_RUN=true
```

Keep `HELLOSMS_DRY_RUN=true` while testing. Change it to `false` only when the
client is ready to send real SMS messages.

## Deployment Notes

The app is proxy-aware for hosted deployments such as PythonAnywhere. Stripe
redirects and notification links use the current request host when a request is
available. `DOMAIN` is the fallback base URL for code running without a request
context.

For an HTTPS deployment, use settings similar to:

```env
FLASK_DEBUG=False
DOMAIN=https://your-production-domain.example
SESSION_COOKIE_SECURE=True
```

Only run the app behind a trusted reverse proxy because forwarded host and
scheme headers are used when building request URLs.

## Operational Notes

- The app creates database tables at startup with `db.create_all()`.
- Caches are written under `data/cache/` and are safe to delete if a fresh fetch
  is needed.
- `GET /api/sites/?refresh=true` forces a site list refresh.
- `GET /api/sites/<site_id>?refresh=true` forces a site detail refresh.
- Notification cooldown prevents repeated alerts for the same subscription and
  site within `NOTIFICATION_COOLDOWN_HOURS`.
- Completed BankID verification is stored in the browser session and consumed
  when the Stripe PaymentIntent is created.
- The GDPR purge endpoint deletes matching subscriptions and their notification
  logs. Use preview before purge.
- The frontend API helper can infer the backend URL when served by Flask. It can
  also use `window.HERITAGE_API_BASE_URL`, a `meta[name="api-base-url"]`, or
  `localStorage.heritageApiBaseUrl` if the frontend is hosted separately.

## Troubleshooting

### `python` is not recognized

Install Python and make sure it is added to PATH. On Windows, try:

```powershell
py --version
```

If `py` works but `python` does not, use:

```powershell
py -m venv .venv
py -m pip install -r requirements.txt
py app.py
```

### Virtual environment activation is blocked on Windows

Run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then run:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Stripe says a key is missing

Add both Stripe test keys to `.env`:

```env
STRIPE_SECRET_KEY=sk_test_your_key_here
STRIPE_PUBLISHABLE_KEY=pk_test_your_key_here
```

Restart Flask after editing `.env`.

### Stripe certificate errors on Windows

Try one of these in `.env`:

```env
STRIPE_CA_BUNDLE=certifi
```

or:

```env
STRIPE_CA_BUNDLE=windows
STRIPE_RELAX_X509_STRICT=True
```

Restart Flask after changing certificate settings.

### Stripe.js could not be loaded

Stripe requires its browser payment script to load directly from
`https://js.stripe.com` for PCI compliance. Do not download, proxy, or serve a
local copy of Stripe.js.

If Norton HTTPS scanning blocks the payment form, open Norton Device Security
and navigate to `Security > Advanced Security > Web > Safe Web > Exclusions`.
Add these domains and choose `Don't scan`:

```text
js.stripe.com
a.stripecdn.com
```

Refresh the payment page or click `Retry Stripe payment` after saving the
exclusions.

### BankID TLS certificate verification fails

The BankID trust store must contain BankID's server CA certificate. Do not make
the BankID request trust antivirus, proxy, or corporate HTTPS-inspection root
certificates.

If the error mentions HTTPS/TLS inspection, exclude this official BankID test
endpoint from HTTPS scanning in the antivirus or proxy:

```text
appapi2.test.bankid.com
```

For current Norton products, open Norton Device Security and navigate to
`Security > Advanced Security > Web > Safe Web > Exclusions`, then add the
BankID endpoint and choose `Don't scan`. Restart Flask after adding the
exclusion.

### Payment redirects to the wrong URL

Set `DOMAIN` to the actual URL where Flask is running:

```env
DOMAIN=http://127.0.0.1:5000
```

For deployment, use the production HTTPS URL.

### Notifications are not sending real email or SMS

For local development, `NOTIFICATION_MODE=console` is expected and only prints
messages in the terminal.

For real notifications, configure SMTP and HelloSMS credentials, then use:

```env
NOTIFICATION_MODE=hellosms
```

### AI gives a basic fallback answer

Set `GOOGLE_API_KEY` in `.env` and restart Flask.

### Site data or images look stale

Use refresh query parameters:

```text
/api/sites/?refresh=true
/api/sites/karlskrona?refresh=true
```

You can also delete `data/cache/` and restart the app.
