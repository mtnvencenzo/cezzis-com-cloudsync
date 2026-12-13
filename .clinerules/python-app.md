---
paths:
  - "src/**/*.py"
  - "pyproject.toml"
  - "poetry.lock"
  - "Dockerfile"
  - "makefile"
  - ".vscode/**"
---

# Python Application Files Touched

This is the FastAPI CloudSync API (Python 3.12+, Poetry, clean architecture under `src/cezzis_com_cloudsync_api/`, CQRS via `mediatr`, DI via `injector`, Dapr messaging). Changes here shape the runtime contract with the Dapr components, the k8s ConfigMaps and the Terraform-provisioned Service Bus entities.

## Key Gates

- **Layout discipline:** `apis/` (routers only), `application/behaviors/` (cross-cutting), `application/concerns/` (feature logic), `domain/config/` (pydantic-settings options), `domain/services/` (interfaces), `infrastructure/` (transports), `workers/scheduler/` (APScheduler jobs).
- **A new handler/command must be bound in `app_module.py`** (`AppModule.configure`) in the same change.
- **A new setting must appear everywhere in the same wave:** options field with explicit `validation_alias` in `domain/config/*_options.py` (singleton `get_*_options()` + `clear_*_options_cache()`), the tracked template `src/cezzis_com_cloudsync_api/.env` (empty value), the k8s ConfigMap(s), and the README env sample. Note `OTelOptions` raises on missing required settings while the others only warn — follow the module you extend.
- **Binding-name coupling:** the input-binding route paths registered in `apis/integrations.py` ARE the Dapr component names from `AppOptions` — renaming a component is a coordinated change across manifests, env and routes. See the `add-dapr-component` skill.
- **Failure policy:** input-binding handlers dead-letter on failure and still return 200 (classic queues lack delivery-count tracking); never change this without a deliberate decision.
- **Secrets discipline:** the tracked `src/cezzis_com_cloudsync_api/.env` keeps empty values; real local values live in untracked `.env.loc`-style files (`**/.env.*` is gitignored). Never log `DAPR_API_TOKEN`/`APP_API_TOKEN`, Service Bus connection strings or OAuth tokens. `.iac/dapr/k8s-dev-loc/env-secrets.json` holds local-only dev credentials — never real cloud secrets.
- **Tests:** `test/unit/**` mirrors `src`; integration tests under `test/integration/`. `pytest.ini` enforces strict markers — register new markers there. Gate with `make standards` then `make test` (or `make coverage`).
- **Style:** ruff (line-length 120, py312) runs in `make lint` — review what `ruff check --fix` changed. Don't bump dependency floors in `pyproject.toml` without running `poetry lock` and the full gate set.