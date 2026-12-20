# Invoice Generator

This project can be used to generate invoice, add reimbursements and create drafts to send to your customers.

This is built with contractors in mind, which will charger their employer once every month for a fixed sum. 

## Architecture

The application uses:
- **Backend**: Python (FastAPI) with plugin-based architecture
- **Frontend**: Alpine.js + HTMX + Tailwind CSS (CDN-only, no build step!)
- **PDF Generation**: wkhtmltopdf

## Setup

### Frontend Setup

**No setup required!** The frontend uses CDN libraries only:
- Alpine.js, HTMX, Flatpickr, and Tailwind CSS from CDN
- Simple single-file JavaScript

Just edit `static/js/app.js` and refresh your browser. No npm, no build step!

### Configuration

Everything you configure lives in the database and is edited on the **Settings** page (`/settings`):
you, the employer, the bank, invoice defaults, plugins, the e-invoice details, and the Aruba and
email passwords. Each section saves on its own.

Passwords are encrypted with `CONFIG_ENCRYPTION_KEY` and never shown again on the site. If that key
is lost or changed, the page marks them "unreadable": enter them again.

On the first start with an empty database the app imports `config.yml` once (and the old
`EMAIL_PASSWORD` / `ARUBA_*` variables, encrypting the passwords). After that the file is ignored.

### Environment variables

```
CONFIG_ENCRYPTION_KEY # Encrypts stored passwords. Make one with:
                      #   python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
POSTGRES_PASSWORD     # Docker only: password of the bundled Postgres. Letters and digits only (it goes into a URL)
DATABASE_URL          # Set by docker-compose.yml. Without it the app uses a SQLite file in data/, handy locally
WKHTMLTOPDF_PATH      # wkhtmltopdf library path. This needs to be installed on the running machine
CONFIG_PATH           # Optional, config.yml to import on the first start. Default "../config.yml"
```

### Database

Postgres in Docker (the `postgres` service). Its files are in `data/postgres/` next to the repo
(gitignored), so they show up on the server like any other folder. SQLAlchemy models in
`src/db.py`, migrations with Alembic in `migrations/`. The app runs `alembic upgrade head` on startup.
To add a migration after changing a model, from the repo root:

```
uv run alembic revision --autogenerate -m "describe the change"
```

Backup, on the server (a dump is safe while Postgres runs; copying `data/postgres/` is safe only
with it stopped):

```
docker compose exec postgres pg_dump -U invoice invoice > backup.sql
```

### Italian e-invoices (FatturaPA)

Enable the `einvoice` plugin on the Settings page and every generated invoice also saves a FatturaPA
XML draft, listed at `/einvoices`. Fill in your fiscal details once in the e-invoice sections of
Settings (regime, natura IVA, numbering, IBAN, client tax ID...).

From `/einvoices` you can download the XML, rebuild it after changing settings, and validate it with
Aruba's `dryRun` option, which runs Aruba's checks without sending it to SdI. The app never sends an
invoice: upload it from the Aruba panel yourself, then mark it as sent.

Regenerating an invoice for the same period while its draft is unsent overwrites that draft and keeps
its number. Numbering restarts from 1 in a new year.

### Running
`docker compose up` will take care of everything.

Then go to `localhost:5000` and create your invoice. All fields are optional. Start and end date will automatically
be assigned to the beginning and end of current month. Invoice date will be today.

### Deployment on remote server
If you want to deploy this on a VPS, you can fork this project and change the required variables in the settings to
deploy this automatically with github actions.

The action will login into your VPS with an SSH key, clone the project and run it with docker.

Required secrets in the GitHub Actions settings:

```
ARTIFACT_HOST
ARTIFACT_USERNAME
ARTIFACT_SSH_KEY
CONFIG_ENCRYPTION_KEY  # encrypts stored passwords; a new key means re-entering them on Settings
POSTGRES_PASSWORD      # letters and digits only
```

The deploy writes these two to the server's `.env`; everything else is set on the Settings page.
