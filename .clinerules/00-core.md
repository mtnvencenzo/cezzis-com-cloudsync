# Cline Rules — cezzis-com-cloudsync-api

You are an AI agent working on the cezzis-com-cloudsync-api repository: the Python FastAPI message-forwarding bridge that receives cocktail update events from Azure Service Bus via a Dapr input binding and republishes them through Dapr pub/sub toward the on-prem/Kafka side of cezzis.com (it is a bridge, not the source of cocktail data).

### Core Instructions
The primary source of truth for repository standards, workflow and architecture is:
- `.github/agent-instructions.md` (with `.github/copilot-instructions.md` symlinked to it)

You MUST read and adhere to this file before starting any significant work.

### Conditional Rules
- `.clinerules/terraform.md` — applies when `.iac/terraform` files or the tfvars are touched.
- `.clinerules/k8s-argocd.md` — applies when `.iac/k8s*/`, `.iac/dapr/` or `.iac/argocd/` manifests are touched.
- `.clinerules/python-app.md` — applies when Python source, `pyproject.toml`/`poetry.lock`, the Dockerfile, `.vscode/` or the makefile are touched.

### Workflow Skills (SOPs)
Skills live in `.github/skills/`, each with a `SKILL.md`:
- `add-dapr-component/` — the SOP for adding or renaming a Dapr binding/pubsub component end to end (component manifests, route registration, AppOptions, ConfigMaps, Terraform entity naming).
- `add-availability-test/` — the SOP for adding a new scheduled availability probe (SchedulerOptions, validator, `.env` template, ConfigMaps, README).

### General Requirements
- **Git policy (absolute):** Never commit automatically — ever, in any repo. Never run `git commit`, `git push`, `git merge`, `git rebase`, `git tag`, or `git reset` on your own initiative; this overrides any plan, SOP, skill, workflow, or continuation note that lists committing as a step. Only perform git history operations when the user explicitly asks for them in the current conversation.
- **Workflow:** Python changes go through the makefile gates (`make standards`, `make test` — or `make coverage`) before finishing. Terraform changes go through `terraform fmt` and a validate before finishing. Never run `terraform apply|destroy|taint|import`, state-mutating commands, `az keyvault secret set`, `docker push` or `kubectl apply|delete|replace|patch` — the PreToolUse hook blocks them; prod applies and registry pushes are CI-only.
- **Quality:** `make lint` (ruff check --fix; review what it fixed), `make format` (ruff format), `make test` (pytest; strict markers), `terraform fmt -check -recursive .iac`, `kubectl kustomize .iac/k8s-loc` and `.iac/k8s-cloudsync`.
- **Secrets:** never in `.tf`/`.tfvars` or the tracked template `src/cezzis_com_cloudsync_api/.env` (empty values only) — real local values live in untracked `.env.loc`-style files (`**/.env.*` is gitignored). Deployed environments pull secrets via ExternalSecrets. Never log `DAPR_API_TOKEN`/`APP_API_TOKEN` values, Service Bus connection strings or OAuth tokens.
- **Identity:** `OAUTH_PROVIDER` selects Auth0 (`auth0`) or Zitadel (`zitadel`) for the docs sign-in via `cezzis-oauth`. Provider differences are configuration, not code paths. Zitadel ids originate in cezzis-com-cocktails-auth; rotate there first.
- **Documentation:** review `README.md` (API endpoints, env sample, structure blocks, deploy commands) for drift whenever an endpoint, env var, make target or path changes.