# Thesis Formatter

Thesis Formatter is a Django web application for formatting academic Word documents. It currently includes formatting profiles for APA 7th Edition, MLA 9th Edition, Chicago 17th Edition, Harvard, IEEE, and Oxford / OSCOLA.

Live application: https://thesisformat.onrender.com/

## Screenshots

The screenshots below show the main user journey, from the landing page to the finished formatted document.

### Homepage
![Thesis Formatter homepage](docs/screenshots/homepage.png)

### Dashboard
![User dashboard](docs/screenshots/dashboard.png)

### Document upload
![Document upload interface](docs/screenshots/upload.png)

### Processing
![Document formatting in progress](docs/screenshots/processing.png)

### Formatted document
![Formatted document preview](docs/screenshots/formatted-document.png)

## Current capabilities

- Accepts academic documents in Microsoft Word `.docx` format.
- Applies one of the supported formatting profiles.
- Reads document paragraphs, tables, and embedded images when rebuilding the formatted document.
- Uses an OpenRouter-compatible AI client for parts of the document-processing workflow.
- Provides user accounts, a document dashboard, credit packages, and Paystack checkout.

Formatting output should always be reviewed against the specific requirements issued by your institution. A style profile is a starting point, not a guarantee that every departmental rule has been satisfied.

## Technology

- Python and Django
- `python-docx` for Word document processing
- OpenRouter through the OpenAI Python client
- PostgreSQL in the deployed environment (SQLite can be used for local development)
- Backblaze B2 through Django's S3-compatible storage backend
- Paystack for payments

## Local setup

The project uses environment variables for secrets and service configuration.

1. Clone the repository and enter the project directory.
2. Create and activate a virtual environment.
3. Install dependencies.
4. Copy `.env.example` to `.env` and fill in the values.
5. Run migrations and start Django.

```bash
git clone https://github.com/Arasaster/thesis-formatter.git
cd thesis-formatter

python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Set `DATABASE_URL=sqlite:///db.sqlite3` for local SQLite development. The deployed application uses PostgreSQL.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/.

## Environment variables

See [`.env.example`](.env.example) for the expected variable names.

- `SECRET_KEY`: Django secret key. Keep it private and use a different value in each environment.
- `DEBUG`: Set to `False` in production.
- `ALLOWED_HOSTS`: Comma-separated hostnames.
- `CSRF_TRUSTED_ORIGINS`: Comma-separated origins, including the scheme, where required.
- `DATABASE_URL`: Database connection URL. Use SQLite locally or PostgreSQL in deployment.
- `B2_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME`, `B2_ENDPOINT`: Backblaze B2 storage configuration. The default Django file-storage backend is S3-compatible storage, so configure these before testing document uploads.
- `OPENROUTER_API_KEY`: API key for AI-assisted processing.
- `PAYSTACK_SECRET_KEY`, `PAYSTACK_PUBLIC_KEY`: Paystack credentials for checkout.

Never commit your real `.env` file, API keys, payment credentials, uploaded documents, generated documents, or local database.

## Render deployment

Configure the Render web service with these commands:

- **Build Command:** `pip install -r requirements.txt && python manage.py collectstatic --no-input`
- **Start Command:** `python -m gunicorn thesis_formatter.wsgi --log-file -`

Set production environment variables in Render and keep `DEBUG=False`.

## Running checks and tests

Run Django's system checks and automated tests:

```bash
python manage.py check
python manage.py test
```

GitHub Actions runs these checks on pushes and pull requests to `main`.

## Contributing

Thesis Formatter is currently source-available with restricted contribution permissions. The repository is public for inspection, issue reporting, and approved collaboration. Only contributors expressly approved by the project owner may use the source code for contribution work. Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing or starting a change.

## Project status

This project is actively being improved. Please check the issue tracker for known problems and planned work.

## License and source access

Thesis Formatter uses a custom source-available contributor licence, not an OSI-approved open-source licence. The source code is publicly viewable, but permission to use, run, modify, or deploy it is restricted to contributors expressly approved by the project owner and only for work intended for this project. Independent deployment, redistribution, resale, and other commercial use require prior written permission. The project owner retains the right to operate and commercialise Thesis Formatter. The hosted website remains available to users under its applicable website terms.

See [LICENSE](LICENSE) for the full terms and [CONTRIBUTING.md](CONTRIBUTING.md) for the approval process. This custom licence is a working draft and should be reviewed by a qualified lawyer before being relied upon.
