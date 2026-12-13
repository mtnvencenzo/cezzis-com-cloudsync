# Agent Instructions — cezzis-com-cloudsync-api

This file is the canonical, tool-neutral source of AI-assistant instructions for this repository. `.github/copilot-instructions.md` and `.clinerules/00-core.md` (plus the `.cursorrules` / `.cline` / `.cursor` symlinks) point here or mirror its entry points — edit this file, never the symlinks.

## What this repository is

The Cezzis.com CloudSync API: a Python FastAPI message-forwarding microservice that receives cocktail update events from Azure Service Bus via a Dapr input binding and republishes them (through Dapr pub/sub) toward the on-prem/Kafka side of the cezzis.com event-driven architecture. It is a **bridge**, not the source of cocktail data. Clean architecture under `src/cezzis_com_cloudsync_api/` (`apis` routers, `application/behaviors` cross-cutting, `application/concerns` feature logic, `domain/config` settings, `domain/services` interfaces, `infrastructure` transports, `workers/scheduler` background jobs); CQRS via `mediatr`, DI via `injector` (`app_module.py`), settings via pydantic-settings singletons, OpenTelemetry instrumentation, RFC 7807 Problem Details errors, Scalar docs at `/scalar/v1`. Local port `8017`; container port `8018`.

### Environments

| Environment | Where it runs | Config source |
| --- | --- | --- |
| local | `ENV=loc uvicorn main:app --reload --port 8017` from `src/cezzis_com_cloudsync_api` (VS Code "k8s Debug: CloudSync API") | tracked template `src/cezzis_com_cloudsync_api/.env` + untracked `.env.loc` (gitignored via `**/.env.*`) |
| local Dapr run | `.vscode/tasks.json` `dapr-run-k8s` → `.iac/dapr/k8s-dev-loc/` (file secret store, dapr http 5695 / grpc 54003) | `.iac/dapr/k8s-dev-loc/env-secrets.json` (local-only credentials) |
| k8s-loc | local cluster, ArgoCD app `cezzis-com-cloudsync-api-loc` → `.iac/k8s-loc` + Dapr components `.iac/dapr/k8s-dep-loc/` (RabbitMQ) | ConfigMap + ExternalSecrets |
| k8s-cloudsync | cloud cluster, ArgoCD app `cezzis-com-cloudsync-api-cloudsync` → `.iac/k8s-cloudsync` + Dapr components `.iac/dapr/k8s-dep-cloudsync/` (Azure Service Bus) | ConfigMap + ExternalSecrets |

## Toolchain

- Python: `pyproject.toml` requires `>=3.12,<3.15`; CI builds with Python `3.12`. Poetry 2.x with in-project `.venv` (`poetry config virtualenvs.in-project true`).
- Lint/format: `ruff` (`.ruff.toml`: select E4/E7/E9/F/I, line-length 120, target py312; `make lint` runs `ruff check --fix`, `make format` runs `ruff format`). `mypy` is a dev dependency but is not wired into the makefile — don't assume a mypy gate exists.
- Tests: `pytest` (`pytest.ini`: testpaths `test/*`, strict markers, `anyio` marker registered; pytest-mock available). `test/conftest.py` is currently empty — config singletons are cleared via the `clear_*_options_cache()` helpers the options modules expose.
- Terraform: CI pins `terraform_version: 1.11.4`; local Terraform must be >= 1.11. azurerm provider pinned `= 4.58.0`.
- Versioning: GitVersion (`GitVersion.yml`, ContinuousDelivery, no tag prefix) computed in CI; the package version comes from the GitVersion-derived build, not a hand-edited field.

## Validation gates

Run before finishing any change (the makefile targets are the contract):

1. **Python:** `make standards` (lint → format) then `make test`; `make coverage` for the coverage report. Review what `ruff --fix` changed.
2. **Terraform (when `.iac/terraform` changes):** `terraform fmt -check -recursive .iac` and `terraform validate` (via `init -backend=false`). Never apply (see Terraform discipline).
3. **Kubernetes (when `.iac/k8s*/`, `.iac/dapr/` or `.iac/argocd/` changes):** `kubectl kustomize .iac/k8s-loc` and `kubectl kustomize .iac/k8s-cloudsync` must render (the k8s kustomizations pull in the dapr component dirs).
4. **Docs drift:** review the root `README.md` (API Endpoints, env sample, architecture/structure blocks) whenever an endpoint, env var, target or path changes.

## Python code discipline

- **Layout:** keep the clean-architecture split as it is — `apis/` (routers only), `application/behaviors/` (cross-cutting: auth decorator, error handling, OpenAPI, OTel), `application/concerns/` (feature logic: health, integrations, availability), `domain/config/` (pydantic-settings options), `domain/services/` (interfaces like `IMessageBus`), `infrastructure/` (Dapr client, message bus), `workers/scheduler/` (APScheduler jobs). New cross-cutting code goes under `application/behaviors/`, new feature logic under `application/concerns/`.
- **DI/CQRS:** handlers are `@Mediator.handler` classes bound in `app_module.py` (`AppModule.configure`); routers take dependencies via `@inject`. A new handler/command must be bound in `app_module.py` in the same change.
- **Config:** every setting is a pydantic-settings `BaseSettings` field with an explicit `validation_alias` in `domain/config/*_options.py`, exposed through a module-level `get_*_options()` singleton plus a `clear_*_options_cache()` test helper. A new setting means: options field, tracked `.env` template entry, k8s ConfigMap(s), and README env sample parity. Note `OTelOptions` **raises** on missing required OTel settings while the others only warn — follow the existing behaviour of the module you extend.
- **Secrets:** never log token values (`DAPR_API_TOKEN`, `APP_API_TOKEN`, Service Bus connection strings, OAuth tokens). The tracked `src/cezzis_com_cloudsync_api/.env` is a template with empty values; real local values live in untracked `.env.loc`-style files (`**/.env.*` is gitignored). `.iac/dapr/k8s-dev-loc/env-secrets.json` is tracked but holds **local-only** dev credentials — never put real cloud secrets there.
- **Tests:** `test/unit/**` mirrors the `src` tree; integration tests under `test/integration/`. `pytest.ini` enforces strict markers — register new markers there. Options-module tests use the `clear_*_options_cache()` helpers.

## Messaging discipline (the core domain)

- The service forwards **cocktail update events**: an input binding (`bindings-cocktail-updates-queue` loc / `bindings-cocktail-updates-azure-queue` cloudsync) feeds `POST /{binding-name}` routes registered dynamically in `apis/integrations.py` from `AppOptions` — the route path **is** the Dapr component name, so component renames are breaking config changes that must land everywhere at once.
- Outbound publishing goes through `IMessageBus.publish_event_async` (implemented by `infrastructure/message_bus.py` over the Dapr gRPC SDK). Metadata carries `Label`/`routingKey` = the message label; scheduled delivery uses `ScheduledEnqueueTimeUtc` (RFC3339 UTC).
- **Failure policy:** input-binding handlers dead-letter on failure (publish to the configured dead-letter pub/sub) and still return 200 to ack the message — classic queues lack delivery-count tracking, so redelivery would loop forever. Keep that pattern when adding handlers.
- **Loc vs cloudsync components differ on purpose:** local uses RabbitMQ bindings/pubsub (`.iac/dapr/k8s-dep-loc/`, `.iac/dapr/k8s-dev-loc/`), cloudsync uses Azure Service Bus (`.iac/dapr/k8s-dep-cloudsync/`). Component `scopes` name the app id (`cezzis-com-cloudsync-api` loc, `cezzis-com-cloudsync-api-cloudsync` cloudsync) — keep them aligned with the Deployment annotations.
- **Service Bus entity naming is Terraform-owned** (`.iac/terraform/servicebus.tf` + `datasources.tf`): queues/topics/subscriptions follow the `sbq-/sbt-` + discriminator convention from the shared modules, and the listen SAS keys land in Key Vault (`keyvault.tf`) for the ExternalSecrets to consume. The k8s ConfigMaps/ExternalSecrets hard-code the entity paths (`sbq-vec-eus-prd-cocktails-updates-sync-onprem-001`, `sbt-vec-eus-prm-cocktails-cloud-sync-001`, ...) — any Terraform naming change must be mirrored there in the same wave.

## Identity discipline (Auth0 / Zitadel)

- `OAUTH_PROVIDER` selects the identity provider for the docs sign-in (`auth0` or `zitadel`, via the `cezzis-oauth` library). Moving between providers is a configuration change only — never fork code paths per provider.
- The k8s-loc ConfigMap carries the active Zitadel values with the previous Auth0 values commented out — preserve that history when rotating ids. Zitadel ids originate in cezzis-com-cocktails-auth; rotate there first, then update every consumer here.

## Cross-repo contracts

- **Upstream producers:** the Cocktails API publishes cocktail-update events that this service consumes; the scheduled queue (`bindings-cocktail-updates-scheduled-queue` loc / azure scheduled binding cloudsync) receives what this service itself republishes for delayed delivery (the Terraform subscription rule filters on correlation label `cocktail.data.updated-scheduled`).
- **Availability probes:** `workers/scheduler/jobs/availability_tests_job.py` polls the sibling services on a cron (`AVAILABILITY_TESTS_CRON`); the target list is built in `domain/config/scheduler_options.py` (`populate_availability_tests` validator). Adding a probed service means: options field + validator entry + tracked `.env` template + ConfigMaps + README.
- **Image tags:** CI pushes `sha`, semver and `latest` to `acrveceusgloshared001.azurecr.io/cezziscomcloudsyncapi`; the ArgoCD image-updater apps commit `newTag` bumps into the kustomizations ("build: automatic update of ..." commits — expected noise). `docker_purge` retains 3 tags.
- **Terraform modules** come from `mtnvencenzo/Terraform-Modules` over SSH (`git::ssh://...`); shared CI workflows come from `mtnvencenzo/workflows` (`@main`). Confirm a module/workflow carries the inputs you pass before relying on them.

## Versioning & commits

- Commit style (repo history): `type(scope): Sentence case description` — e.g. `feat(zitadel): ...`, `fix(cicd): ...`, `chore(processing): ...`. The image updater adds `build: automatic update of ...` commits on main — expected noise, not a pattern to copy by hand.
- GitVersion: `ContinuousDelivery`, no tag prefix, semver bump messages via `+semver:` commit bodies (see `GitVersion.yml`).
- **Never commit automatically** — the maintainer commits (see the Git policy in `.clinerules/00-core.md`).

## Documentation drift

Review in the same change wave as behaviour:

- `README.md`: API Endpoints list, Configuration env sample, Architecture/Project Structure blocks, Deploy (ArgoCD apply) commands.

## AI-assistant layout

| Path | Role |
| --- | --- |
| `.github/agent-instructions.md` | This file — canonical. |
| `.github/copilot-instructions.md` | Symlink → agent-instructions.md. |
| `.github/skills/` | SOPs (`add-dapr-component`, `add-availability-test`); symlinked as `.cline/skills` and `.cursor/skills`. |
| `.github/hooks/scripts/policy_hook.mjs` | The one policy hook; entry points `.clinerules/hooks/{Pre,Post}ToolUse` (symlinked as `.cline/hooks/*.sh`). |
| `.clinerules/00-core.md` | Always-on Cline rules; `.cursorrules` is a symlink to it. |
| `.clinerules/{terraform,k8s-argocd,python-app}.md` | Path-conditional Cline rules. |
| `.github/README.md` | Layout/policy reference for the whole setup. |

## Terraform discipline

- **Never run `terraform apply`, `destroy`, `taint`, `import` or state-mutating `terraform state` calls** — the PreToolUse hook blocks them. Prod applies are CI-only (`terraform_deploy_prd` in `.github/workflows/cezzis-cloudsync-api-cicd.yaml`, applying on `main` only via the shared `terraform-plan-and-apply` workflow with `allow_deploy` gated on the event/branch). Agents run fmt/validate/plan-style reads; a local plan needs Azure credentials and backend init — a human-confirmed step.
- **State key:** `cocktails/prd-cloudsync-api.tfstate` in `stveceusterraformstat001` / `terraform-cocktails` container (rg `rg-vec-eus-administration-001`). Never commit state, `*.tfplan`, `*.plan.txt` or the lock file.
- **Provider pins:** `hashicorp/azurerm = 4.58.0`; CI `terraform_version: 1.11.4` — bump deliberately, keep in sync. Shared modules come from `mtnvencenzo/Terraform-Modules` over SSH.
- **This repo's Terraform is messaging-only:** Service Bus queue/subscription/rule + listen SAS policies → Key Vault secrets (`servicebus.tf`, `keyvault.tf`, `datasources.tf`). There is no app-hosting module here (the app runs in the k8s clusters via ArgoCD) — don't add one without a deliberate infrastructure decision.
- **Secrets never live in `.tf`/`.tfvars`:** SAS key values are generated by Terraform into Key Vault and consumed through ExternalSecrets (`secretKeyRef` → `cezzis-com-cloudsync-api-cloudsync-secrets`). `environment_vars/prd.tfvars` holds non-secret configuration only. Note the tfvars `environment = "prm"` spelling is intentional — it feeds the `sbt-vec-eus-prm-...` entity names referenced by the cloudsync ConfigMap/ExternalSecrets; don't "fix" it to `prd` unilaterally.

## Kubernetes / ArgoCD discipline

- **Live manifest dirs:** `.iac/k8s-loc` (local cluster) and `.iac/k8s-cloudsync` (cloud cluster), each a kustomization (configmap, external-secrets, service, deployment) that also pulls in its Dapr component dir (`../dapr/k8s-dep-loc`, `../dapr/k8s-dep-cloudsync`). A third dir, `.iac/dapr/k8s-dev-loc/`, feeds the local `dapr run` task only — it is not an ArgoCD app.
- **CI paths-ignores the two `kustomization.yaml` files** (`.iac/k8s-loc`, `.iac/k8s-cloudsync`) — no workflow feedback for those changes; the local render (`kubectl kustomize`) is the gate.
- **The image-updater apps own the image tags:** `.iac/argocd/image-updater-{loc,cloudsync}.yaml` commit `newTag` bumps ("build: automatic update of ..." commits). Never hand-edit a tag expecting it to stick.
- **The ArgoCD Application manifests are one-time human applies** (README documents the `kubectl apply -f https://raw.githubusercontent.com/...` steps) — the hook blocks agent `kubectl apply|delete|replace|patch`; `kubectl get|logs|kustomize` pass.
- **ConfigMap holds non-secret env only**; secrets arrive via `external-secrets.yml` (ExternalSecret → cluster secret store). The cloudsync ExternalSecrets embed Service Bus connection-string *templates* with the secret key interpolated — keep the EntityPath values in step with the Terraform-provisioned entity names. Namespace `cezzis`, `app.kubernetes.io/part-of: cezzis` labels, `argocd.argoproj.io/sync-wave` annotations (100 configmap/externalsecrets, 200 dapr components, 400 deployment) and the Dapr deployment annotations (`dapr.io/app-id`, `app-port: 8018`, `config: cloudsync-api-dapr-config`, api/app token secret names): keep as the existing files do.
- `.vscode/settings.json` rest-client environments and the `*.py.http` sidecars: keep hosts/ports in step with the running app (local 8017).