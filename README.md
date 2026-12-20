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

### Environment variables

The following environment variables are needed to configure the project

```
EMAIL_PASSWORD # Your gmail application password, if you want to send emails automatically
WKHTMLTOPDF_PATH # wkhtmltopdf library path. This needs to be installed on the running machine
CONFIG_PATH # Optional, your path to config.yml. "../config.yml" will be assumed by default
DATABASE_PATH # Optional, SQLite file for e-invoice settings and drafts. Default "../data/invoice_generator.db"
ARUBA_USERNAME, ARUBA_PASSWORD # Optional, enables "Check with Aruba (dry run)" on /einvoices
ARUBA_ENVIRONMENT # Optional, "production" (default) or "demo"
```

### Italian e-invoices (FatturaPA)

Enable the `einvoice` plugin in `config.yml` and every generated invoice also saves a FatturaPA XML
draft, listed at `/einvoices`. Fill in your fiscal details once at `/settings` (regime, natura IVA,
numbering, IBAN, client tax ID...); they are stored in the SQLite database, not in the repository.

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

Required environment variables for Github Actions settings:

```
ARTIFACT_HOST
ARTIFACT_USERNAME
ARTIFACT_SSH_KEY
```