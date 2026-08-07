# azure-flask-keyvault-postgres

Flask API on **Azure App Service** that reads its PostgreSQL credentials from **Azure Key Vault** using a **system-assigned Managed Identity** — no secrets in the source, in app settings, or baked into the container image.

[![CI](https://github.com/batikanakdenizz/azure-flask-keyvault-postgres/actions/workflows/ci.yml/badge.svg)](https://github.com/batikanakdenizz/azure-flask-keyvault-postgres/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0.3-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Flexible%20Server-4169E1?logo=postgresql&logoColor=white)](https://learn.microsoft.com/azure/postgresql/flexible-server/)
[![Docker](https://img.shields.io/badge/Docker-container-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Azure](https://img.shields.io/badge/Azure-App%20Service-0078D4?logo=microsoftazure&logoColor=white)](https://learn.microsoft.com/azure/app-service/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Architecture

```mermaid
flowchart LR
    client([Client])
    acr[("Azure Container<br/>Registry")]

    subgraph app_service["Azure App Service"]
        container["Docker container<br/>gunicorn :8000"]
        mi(["System-assigned<br/>Managed Identity"])
    end

    kv["Azure Key Vault<br/>db-host · db-name<br/>db-user · db-password"]
    pg[("PostgreSQL<br/>Flexible Server")]

    client -->|"HTTPS GET /hello"| container
    acr -.->|"image pull"| container
    container --> mi
    mi -->|"AAD token<br/>Key Vault Secrets User"| kv
    kv -->|"secret values"| container
    container -->|"psycopg2<br/>sslmode=require"| pg
```

The database has no public endpoint. During development it is reached through an SSH tunnel on a jump VM inside the same virtual network; App Service reaches it over VNet integration.

## How the credential flow works

1. App Service injects the identity endpoint into the container. `DefaultAzureCredential` picks it up automatically — locally the same call falls back to your `az login` session, so no code path differs between environments.
2. That identity holds the **Key Vault Secrets User** role on the vault. Nothing else is granted; the app can read secrets and nothing more.
3. `SecretClient.get_secret()` fetches `db-host`, `db-name`, `db-user` and `db-password`. Both the client and the resolved values are memoised with `functools.lru_cache`, so the vault is called four times per container lifetime rather than four times per request.
4. `psycopg2.connect()` opens the connection with `sslmode="require"`.

The only configuration the app needs is `KEY_VAULT_NAME`. Everything else is resolved at runtime.

## API

| Method | Path | Touches the database | Description |
|--------|-----------|:---:|-------------|
| `GET` | `/health` | no | Liveness probe. Answers whether the process can serve requests — point the App Service health check here |
| `GET` | `/hello` | yes | Readiness check. Returns the live PostgreSQL server version, proving the Key Vault → database path works end to end |

```bash
curl https://<your-app>.azurewebsites.net/health
```

```json
{ "status": "ok" }
```

```bash
curl https://<your-app>.azurewebsites.net/hello
```

```json
{
  "message": "Hello from Azure App Service!",
  "postgres_version": "PostgreSQL 16.0 on x86_64-pc-linux-gnu, compiled by gcc"
}
```

`/health` is deliberately dependency-free. Pointing a health probe at `/hello`
would recycle a healthy instance every time PostgreSQL became briefly
unreachable.

## Project structure

```
.
├── .github/workflows/
│   └── ci.yml                tests on 3.11 / 3.12, then a container build
├── app/
│   ├── __init__.py           create_app() application factory
│   ├── config.py             Config / DevelopmentConfig / TestingConfig
│   ├── core/
│   │   ├── db.py             psycopg2 connection from vault secrets, closed on exit
│   │   └── keyvault.py       DefaultAzureCredential + SecretClient, lru_cache'd
│   └── routes/
│       ├── __init__.py       blueprint registration
│       └── health.py         GET /health, GET /hello
├── tests/
│   ├── conftest.py           app / client fixtures
│   ├── test_db.py            connection lifecycle and TLS settings
│   └── test_health.py        both routes, with the database mocked
├── Dockerfile
├── .dockerignore
├── init.sh                   container entrypoint: sshd + gunicorn
├── sshd_config               SSH daemon config required by App Service
├── startup.txt               startup command for non-container App Service plans
├── requirements.txt
├── wsgi.py                   gunicorn entry point (wsgi:app)
├── .env.example
└── CONTRIBUTING.md
```

## Local development

Requires Python 3.11 and the Azure CLI. Your signed-in principal must hold **Key Vault Secrets User** on the target vault, otherwise `/hello` returns a 403 from Key Vault rather than a database error.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # set KEY_VAULT_NAME
az login

python wsgi.py
curl http://localhost:8000/health   # no Azure resources needed
curl http://localhost:8000/hello    # requires the vault and the database
```

## Tests

```bash
pytest tests/
```

The database connection is mocked, so the suite runs offline — no Azure subscription, vault or PostgreSQL instance required.

## Container

```bash
docker build -t azure-hello-app .
docker run -p 8000:8000 -e KEY_VAULT_NAME=<your-vault> azure-hello-app
```

The image runs an SSH daemon on port 2222 alongside gunicorn on 8000. This is a platform requirement: the App Service **SSH console** for custom containers connects over that port, and it mandates the fixed `root:Docker!` credential seen in the `Dockerfile`. The port is never published to the internet — App Service terminates the SSH session inside its own authenticated tunnel — but note that running the image outside App Service starts that daemon too.

## Deployment

Build and push the image to Azure Container Registry:

```bash
az acr build --registry <registry> --image azure-hello-app:latest .
```

Point the Web App at the image and give it an identity that can read the vault:

```bash
az webapp config container set \
  --name <app-name> --resource-group <rg> \
  --docker-custom-image-name <registry>.azurecr.io/azure-hello-app:latest

az webapp identity assign --name <app-name> --resource-group <rg>

az role assignment create \
  --assignee <principal-id-from-previous-command> \
  --role "Key Vault Secrets User" \
  --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.KeyVault/vaults/<vault>

az webapp config appsettings set \
  --name <app-name> --resource-group <rg> \
  --settings KEY_VAULT_NAME=<vault> WEBSITES_PORT=8000

az webapp config set \
  --name <app-name> --resource-group <rg> \
  --health-check-path /health
```

`init.sh` is the image `CMD` and is what actually runs in the container deployment above. `startup.txt` holds the equivalent gunicorn command for a code-based (non-container) App Service plan, where it goes in the **Startup Command** field; it is unused by the Docker path.

## Branching model

Each feature was developed on its own branch and merged into `main`, mirroring the layers of the system:

| Branch | What it adds |
|--------|--------------|
| `feature/flask-skeleton` | Application factory, blueprint routing, test suite |
| `feature/keyvault-integration` | Key Vault client via `DefaultAzureCredential` |
| `feature/postgres-connection` | PostgreSQL connection layer built on vault secrets |
| `feature/docker` | Dockerfile, SSH configuration, deployment setup |

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and commit conventions.

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request against `main`:

1. The test suite on Python 3.11 and 3.12.
2. A container image build, gated on those tests passing, so a broken `Dockerfile` surfaces in CI rather than during a deployment.

No registry push and no Azure credentials are involved — the workflow only proves the image builds.

## Known limitations

- **No connection pooling.** Each request opens and closes its own connection. Correct, but it pays the TLS handshake every time; a pooler such as PgBouncer or `psycopg2.pool` would be the next step under real traffic.
- **Secrets are cached for the container's lifetime.** `lru_cache` means a rotated Key Vault secret is not picked up until the instance restarts.
- **No automated deployment.** CI verifies the build; publishing the image to ACR and updating the Web App is still a manual step.

## License

Released under the MIT License — see [LICENSE](LICENSE).
