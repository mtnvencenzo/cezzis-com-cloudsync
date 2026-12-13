
# Cezzis.com CloudSync API

A message-forwarding microservice that receives cocktail update events from Azure ServiceBus via a Dapr input binding and publishes them to Kafka via Dapr pub/sub.

## Overview

The CloudSync API acts as a bridge in the Cezzis.com event-driven architecture, synchronizing cocktail data changes across services. It listens for incoming messages on Azure Servicebus queues through a Dapr input binding and forwards them to a Kafka topic through Dapr pub/sub.

## Production Environment

![Complete Diagram](./.assets/cezzis-com-cloudsync.drawio.svg)

### Key Features
- FastAPI-based API with OpenAPI 3.0 specification
- Dapr input binding (ServiceBus) to pub/sub (Kafka) message forwarding. (Uses RabbitMq input bindings for local testing)
- Dapr API token and App API token authorization
- OpenTelemetry instrumentation for observability
- Modular clean architecture (Application / Domain / Infrastructure layers)
- Scalar API documentation at `/scalar/v1`
- Health check and readiness endpoints
- Structured error handling with RFC 7807 Problem Details

### Architecture
```
src/cezzis_com_cloudsync_api/
├── apis/              # API endpoints (health check, integrations, docs)
├── application/       # Application layer
│   ├── behaviors/     # Cross-cutting concerns (auth, error handling, OpenTelemetry)
│   └── concerns/      # Feature-specific logic (health, integrations)
├── domain/            # Domain models, config, and service interfaces
│   ├── config/        # Application settings (App, Dapr, OAuth, OTEL)
│   └── services/      # Service interfaces (IMessageBus)
└── infrastructure/    # Dapr client, message bus implementation
```

## AI-Assisted Development

This repo carries AI-assistant configuration: `.github/agent-instructions.md` is the canonical, tool-neutral source (with `.github/copilot-instructions.md` symlinked to it), `.clinerules/` holds the Cline rules (always-on + path-conditional) and the policy hooks, and `.github/skills/` holds the SOPs (`add-dapr-component`, `add-availability-test`). See [`.github/README.md`](.github/README.md) for the layout and the hook policy. Enable **Hooks** in Cline's feature settings per workspace to activate the PreToolUse/PostToolUse policy.

## API Endpoints

### Integration
- **POST** `/{binding-name}` — Dapr input binding endpoint that receives cocktail update events and forwards them to Kafka
- **POST** `/{analytics-binding-name}` — Dapr input binding endpoint that receives batched cocktail analytics entries (semantic search queries / cocktail detail hits) and emits one OTel log record per entry toward Elastic/Kibana (prd only; the route is registered only when `CLOUDSYNC_API_COCKTAIL_ANALYTICS_DAPR_INPUT_BINDING` is set)

### Health
- **GET** `/api/v1/health/liveness` — Liveness probe
- **GET** `/api/v1/health/readiness` — Readiness probe (checks Dapr sidecar connectivity)

## Getting Started

### Prerequisites
- Python 3.12 or higher
- Poetry 2.x for dependency management
- Dapr CLI (for local development with sidecar)

### Install Poetry

Install Poetry once for your Ubuntu user. You can run these commands from any directory:

```bash
sudo apt update
sudo apt install -y pipx
pipx ensurepath
```

Open a new terminal, then install Poetry and verify it:

```bash
pipx install poetry
poetry --version
```

`pipx` keeps Poetry and its own dependencies separate from the system Python and from project dependencies.

### Installation

Run the following commands from this repository's root directory, where `pyproject.toml` is located:

```bash
cd ~/Github/cezzis-com-accounts-api
poetry config virtualenvs.in-project true
poetry env use python3
```

This creates a separate `.venv` directory in the repository. Repeat these project setup commands for each Poetry repository; do not repeat the Poetry installation.

Install dependencies using the standard repository workflow:

```bash
make install
```

### Configuration

The API uses environment variables for configuration. Copy `.env` to `.env.loc` and populate values. Key settings include:
- Dapr connection (host, ports, API tokens)
- OAuth 2.0 settings (`OAUTH_PROVIDER` = `auth0` or `zitadel`, domain, client ID, audience), used for the API docs sign-in
- OpenTelemetry configuration
- Application options (service name, allowed origins, topic/binding names)

### Running the API

#### Using VS Code Debugger (Recommended)
Launch the API in debug mode using the **"Debug: CloudSync API"** configuration (F5):
- Runs on port `8017`
- Auto-reload enabled
- Sets `ENV=loc` environment variable

#### Using the Dapr Sidecar
Use the VS Code task **"dapr-run-docker"** or **"dapr-run-k8s"** to start the API with a Dapr sidecar.

#### Using Command Line
```bash
cd src/cezzis_com_cloudsync_api
ENV=loc uvicorn main:app --reload --port 8017
```

The API will be available at `http://localhost:8017`.

### API Documentation

Once running, access the interactive API documentation:
- **Scalar UI**: `http://localhost:8017/scalar/v1`
- **OpenAPI JSON**: `http://localhost:8017/scalar/v1/openapi.json`

### Testing

Run the test suite:

```bash
poetry run pytest
```

Run tests with coverage:

```bash
poetry run pytest --cov=src/cezzis_com_cloudsync_api --cov-report=html
```

## Technology Stack

- **FastAPI** — Web framework
- **Dapr** — Distributed runtime (input binding, pub/sub)
- **Pydantic** — Data validation and settings management
- **OAuth 2.0** — Authentication and authorization (via `cezzis-oauth`)
- **OpenTelemetry** — Distributed tracing and observability
- **Scalar** — API documentation UI
- **Mediatr** — CQRS pattern implementation
- **Injector** — Dependency injection
- **pytest** — Testing framework

## Project Structure

- `src/cezzis_com_cloudsync_api/` — Main application code
  - `main.py` — Application entry point
  - `app_module.py` — Dependency injection configuration
  - `apis/` — REST API endpoints
  - `application/behaviors/` — Middleware and cross-cutting concerns
  - `application/concerns/` — Business logic and use cases
  - `domain/config/` — Configuration models
  - `infrastructure/` — Dapr client and message bus
- `test/` — Test suite
  - `unit/` — Unit tests
  - `integration/` — Integration tests
- `.iac/` — Infrastructure as Code (K8s manifests, Dapr components)

## License

### Deploy

#### CloudSync
``` shell
# app
kubectl apply -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/cezzis-com-cloudsync-api-cloudsync.yaml

# image updater
kubectl apply -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/image-updater-cloudsync.yaml
```

*Remove* 
``` shell
kubectl delete -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/cezzis-com-cloudsync-api-cloudsync.yaml

kubectl delete -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/image-updater-cloudsync.yaml
```

#### Loc
``` shell
# app
kubectl apply -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/cezzis-com-cloudsync-api-loc.yaml

# image updater
kubectl apply -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/image-updater-loc.yaml
```

*Remove* 
``` shell
kubectl delete -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/cezzis-com-cloudsync-api-loc.yaml

kubectl delete -f https://raw.githubusercontent.com/mtnvencenzo/cezzis-com-cloudsync-api/refs/heads/main/.iac/argocd/image-updater-loc.yaml
```

This project is proprietary software. See the LICENSE file for licensing terms.