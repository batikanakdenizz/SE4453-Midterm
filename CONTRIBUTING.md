# Contributing

## Prerequisites

- Python 3.11
- Docker (only if you are changing the image or its entrypoint)
- Azure CLI, signed in with `az login`
- The **Key Vault Secrets User** role on the target vault, if you intend to run
  the app rather than only the tests

## Project layout

| Path | What lives there |
|------|------------------|
| `app/routes/` | Blueprints and HTTP handlers |
| `app/core/` | Key Vault client and PostgreSQL connection code |
| `app/config.py` | Configuration classes selected by `create_app(config_name)` |
| `tests/` | pytest suite; the database is mocked |

Anything that talks to an Azure service belongs in `app/core/`, not in a route.
Routes should stay thin enough to test without touching the network.

## Branching strategy

`main` must always be deployable. Never commit directly to `main`.

```
main
 └── feature/<short-description>   ← your work goes here
```

1. Branch off `main`: `git checkout -b feature/<short-description>`
2. Make small, focused commits.
3. Open a PR against `main` when the feature is complete.
4. Delete the branch after it is merged.

## Commit messages

Use the imperative mood, present tense, under 72 characters:

```
feat: add Key Vault secret caching with lru_cache
fix: correct gunicorn entry point to wsgi:app
```

## Running tests locally

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest tests/
```

The suite mocks the database connection, so it needs no Azure resources and no
network access. The same suite runs in CI against Python 3.11 and 3.12, followed
by a container image build — see [.github/workflows/ci.yml](.github/workflows/ci.yml).

## Pull request checklist

- [ ] Tests pass locally (`pytest tests/`) and CI is green
- [ ] No secrets committed (no `.env`, no hardcoded credentials)
- [ ] Branch is up to date with `main`
- [ ] PR description explains *why*, not just *what*
