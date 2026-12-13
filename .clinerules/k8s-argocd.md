---
paths:
  - ".iac/k8s-loc/**"
  - ".iac/k8s-cloudsync/**"
  - ".iac/dapr/**"
  - ".iac/argocd/**"
---

# Kubernetes / ArgoCD Files Touched

The Kubernetes changes in this repository are the deployed contract: `.iac/k8s-loc` and `.iac/k8s-cloudsync` are the ArgoCD-synced live directories (each pulls in its Dapr component dir via `kubectl kustomize`), `.iac/argocd` holds the Application manifests and image-updater policies.

## Key Gates

- **Keep the loc and cloudsync deployments in sync by environment:** both run image `cezziscomcloudsyncapi` with ports `appPort 8017`/`containerPort 8018`, resource limits, the same liveness/readiness probes, and Dapr annotations (`dapr.io/app-id` matching the Dapr component `scopes`, `app-port: 8018`, `config: cloudsync-api-dapr-config`, api/app token secret names). The only intended differences: image tag (`loc-<gitversion>` vs the shared tag), `ENV` (loc/cloudsync), `DAPR_APP_PORT` (8017 vs 8018), and the messaging backend (RabbitMQ vs Azure Service Bus).
- **ConfigMap holds non-secret env only**; secrets arrive via `external-secrets.yml` (ExternalSecret → cluster secret store). The cloudsync ExternalSecrets embed Service Bus connection-string templates with interpolated secret keys — keep the EntityPath values in step with the Terraform-provisioned entity names.
- **The CI workflow does not build k8s-loc on main** (build job paths-ignore `.iac/k8s-loc/**`), but the `deploy` job deploys it unconditionally from the same ACR tag — expect `deploy` to run and redeploy loc when any k8s-cloudsync path changes. CI paths-ignores the two `kustomization.yaml` files, so the local render is the gate.
- **Never mutate a live resource:** `kubectl apply`, `delete`, `patch`, `replace` are blocked by the PreToolUse hook; only `get`, `logs`, `kustomize` pass. The ArgoCD Application manifests are one-time human applies (documented in the README with the `kubectl apply -f https://raw.githubusercontent.com/...` steps).
- **Image tags are owned by the image-updater apps** (`.iac/argocd/image-updater-{loc,cloudsync}.yaml` commit `newTag` bumps into the kustomizations; loc uses the `loc-<semver>` tag from `.github/workflows/cezzis-cloudsync-api-cicd.yaml`'s loc build). Never hand-edit a tag expecting it to stick.
- **Dapr component naming and scopes:** components are named `cezzis-com-cloudsync-api-*` (loc) / `cezzis-com-cloudsync-api-cloudsync-*` (cloudsync); their `scopes` name the app id, so keep component scopes aligned with the Deployment annotations.
- **Render before finishing:** `kubectl kustomize .iac/k8s-loc` and `kubectl kustomize .iac/k8s-cloudsync` must render cleanly.