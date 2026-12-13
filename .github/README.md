# AI-Assistant Setup

This repository carries a tool-neutral set of AI-assistant instructions plus Cline-native enforcement hooks and SOPs.

## Canonical sources

| Path | What it is | Who reads it |
| --- | --- | --- |
| `.github/agent-instructions.md` | Canonical instructions: architecture, environments, validation gates, discipline (Python, messaging, Terraform, k8s/ArgoCD), cross-repo contracts, layout map. | All tools. |
| `.github/copilot-instructions.md` | Symlink → agent-instructions.md. | GitHub Copilot. |
| `.cursorrules` | Symlink → `.clinerules/00-core.md`. | Cursor. |
| `.clinerules/00-core.md` | Always-on Cline rules (git policy, workflow, quality gates). | Cline. |
| `.clinerules/{terraform,k8s-argocd,python-app}.md` | Path-conditional Cline rules (frontmatter `paths`). | Cline. |
| `.clinerules/hooks/{Pre,Post}ToolUse` | Executable hook entry points (Cline runs these). | Cline (Hooks enabled). |
| `.github/hooks/scripts/policy_hook.mjs` | The one policy hook. | Via the entry points above. |
| `.github/skills/*/SKILL.md` | SOPs. Symlinked as `.cline/skills` and `.cursor/skills`. | Cline / Cursor skills. |

Edit the canonical files (or the symlinks' targets) — never edit a symlink.

## Hook policy

The PreToolUse hook **blocks** remote mutations and lets read-only equivalents through:

- `terraform apply|destroy|taint|import` and state-mutating `terraform state push|mv|rm|import` (prod applies are CI-only — `terraform_deploy_prd` in `.github/workflows/cezzis-cloudsync-api-cicd.yaml`).
- `kubectl apply|delete|replace|patch` (ArgoCD Application manifests are one-time human applies; the deployments are ArgoCD-owned).
- `az keyvault secret set`, `az containerapp` write verbs (Key Vault secrets are Terraform/CI-written; app rolls are CI-driven).
- `docker push` (registry publishing is CI-only; `docker_purge` retains 3 tags).
- Git history mutations (`commit|push|pull|merge|rebase|revert|cherry-pick|am|filter-branch|filter-repo|reset <arg>|tag <new>`). Read-only git (`log`, `status`, `diff`, `show`, `branch`, `tag -l`, `fetch`, `reflog`) passes. **Never commit automatically** — the maintainer does.

PostToolUse emits `additionalContext` reminders for edits to Python source, config/`.env` templates, `pyproject.toml`/lock, makefile/Dockerfile, Terraform, the k8s/ArgoCD/Dapr manifests, and README/`.vscode`/`.py.http` surfaces.

## Skills (SOPs)

- `add-dapr-component` — adding or renaming a Dapr binding/pubsub component end to end (component manifests, dynamic route registration, AppOptions, ConfigMaps, Terraform entity naming).
- `add-availability-test` — adding a scheduled availability probe (SchedulerOptions, validator, `.env` template, ConfigMaps, README).

## Activation

- **Cline:** enable **Hooks** in Cline's feature settings per workspace (reads `.cline/hooks/*.sh`); `.clinerules/` is picked up automatically.
- **Copilot:** `.github/copilot-instructions.md` is read natively.
- **Cursor:** `.cursorrules` and `.cursor/skills` are read natively.