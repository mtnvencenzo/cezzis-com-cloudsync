---
name: add-dapr-component
description: 'Add or rename a Dapr binding/pubsub component end to end: component manifests (loc + cloudsync), the dynamic route registration, AppOptions, ConfigMaps and the Terraform-provisioned Service Bus entities. Use when the service gains a new inbound/outbound messaging component.'
argument-hint: 'Which component: input binding, output binding, or pubsub component; and loc backend (RabbitMQ) vs cloudsync backend (Azure Service Bus).'
user-invocable: true
---

# Add Dapr Component

The CloudSync API's inbound surface is defined by its Dapr components: input-binding route paths registered in `apis/integrations.py` **are** the Dapr component names from `AppOptions`. Adding or renaming a component is therefore a coordinated change across six places — do them all in one wave.

## Steps

1. **Classify the change.** Inbound binding (`POST /{binding-name}`), outbound binding, or pubsub component. Loc components live in `.iac/dapr/k8s-dep-loc/` (RabbitMQ backend), cloudsync in `.iac/dapr/k8s-dep-cloudsync/` (Azure Service Bus), and the local `dapr run` task uses `.iac/dapr/k8s-dev-loc/`.

2. **Write the component manifests.** Copy an existing sibling component and rename:
   - loc: `bindings-*.yaml` / `pubsub-*.yaml` with `scopes: [cezzis-com-cloudsync-api]`, RabbitMQ metadata (host `rabbitmq.rabbitmq-platform.svc.cluster.local`, user/vhost from the loc ExternalSecrets).
   - cloudsync: the Azure Service Bus equivalents with `scopes: [cezzis-com-cloudsync-api-cloudsync]`.
   - Add every new file to the matching `.iac/dapr/k8s-dep-{loc,cloudsync}/kustomization.yaml`.

3. **Register the route (inbound only).** `apis/integrations.py` registers `POST /{binding-name}` from AppOptions — the route path must equal the component name exactly. A mismatch is a silent 404.

4. **Add the config.** New settings go into `domain/config/app_options.py` (or the relevant options module) as pydantic fields with explicit `validation_alias`; then the tracked template `src/cezzis_com_cloudsync_api/.env` (empty value), the k8s ConfigMap(s) (`.iac/k8s-{loc,cloudsync}/configmap.yml`), and the README env sample. Wire any new handler/command into `app_module.py` in the same change.

5. **Terraform (cloudsync Service Bus entities).** The entity names consumed by the connection strings are provisioned by `.iac/terraform` (`servicebus.tf`, `datasources.tf`, `keyvault.tf`): queues/topics/subscriptions follow the `sbq-/sbt-` + discriminator convention and listen SAS keys land in Key Vault. If Terraform introduces or renames an entity, mirror the new name in `.iac/k8s-cloudsync/external-secrets.yml` (the connection-string templates) in the same wave. Never apply from an agent run — CI-only (`terraform_deploy_prd`).

6. **Failure policy.** Input-binding handlers dead-letter on failure (publish via `IMessageBus` to the configured dead-letter component) and still return 200 to ack — classic queues lack delivery-count tracking. Do not switch a handler to a 4xx/5xx failure path without a deliberate decision.

7. **Gates.** `make standards` then `make test`; `kubectl kustomize .iac/k8s-loc` and `kubectl kustomize .iac/k8s-cloudsync` must render; `terraform fmt -check -recursive .iac` + `terraform validate` if Terraform touched. Review what `ruff --fix` changed.

8. **Docs.** Update the README (API endpoints list, env sample, project-structure block) in the same change. Commit style: `feat(messaging): ...` (the maintainer commits — never commit automatically).