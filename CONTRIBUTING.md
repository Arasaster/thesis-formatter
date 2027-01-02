# Contributing to Thesis Formatter

Thank you for your interest in improving Thesis Formatter. Contributions, bug reports, documentation improvements, and thoughtful feedback are welcome.

## Before you start

- For substantial changes, open an issue first to discuss the problem and proposed approach.
- Check existing issues and pull requests to avoid duplicate work.
- Small fixes and documentation improvements can be submitted directly as pull requests.

## Development setup

1. Fork the repository and clone your fork.
2. Create and activate a virtual environment.
3. Install dependencies with `pip install -r requirements.txt`.
4. Configure local environment variables using `.env.example`. Never use production credentials.
5. Run migrations with `python manage.py migrate`.
6. Run checks and tests before submitting changes:

```bash
python manage.py check
python manage.py test
```

## Pull request expectations

- Keep each pull request focused and explain the problem and expected behaviour.
- Add or update automated tests for changed behaviour.
- Describe any database, configuration, or deployment implications.
- Avoid unrelated refactoring.
- Do not commit real academic documents, credentials, personal data, production database content, environment files, API keys, payment credentials, or user uploads.
- Identify third-party code, assets, and dependencies and preserve their licence notices.
- Be respectful and constructive in reviews and discussions.

## Licensing

Thesis Formatter is distributed under the MIT License. By submitting a contribution, you agree that your contribution will be made available under the same MIT License. You retain copyright ownership of your original contribution.

See [LICENSE](LICENSE) for the complete licence text. Third-party dependencies and assets remain subject to their own licences.
