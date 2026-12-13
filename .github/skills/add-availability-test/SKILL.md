---
name: add-availability-test
description: 'Add a new scheduled availability probe to the APScheduler job (SchedulerOptions field, populate_availability_tests validator, .env template, ConfigMaps, README). Use when the service should start polling an additional sibling endpoint on a cron.'
argument-hint: 'Which service/endpoint to probe (e.g. the accounts-api ping, a new website, an AI search endpoint).'
user-invocable: true
---

# Add Availability Test

`workers/scheduler/jobs/availability_tests_job.py` runs on a cron (`AVAILABILITY_TESTS_CRON`, default `0 * * * *`) and polls each entry built by the `populate_availability_tests` model validator in `domain/config/scheduler_options.py`. The handler (`application/concerns/availability/commands/availability_test_command.py`) checks the status code and optionally a response string; custom auth headers are passed as a single `"Key: Value"` string.

## Steps

1. **Add the options.** In `domain/config/scheduler_options.py`: a `Field(default="", validation_alias="..._AVAILABILITY_TEST_URL")` (plus `_AUTH_HEADER` when the endpoint is protected) and an entry in the `populate_availability_tests` validator. Follow the existing shape — `expected_status_code=200`, `authorization_header=self.<field>` or `None`, `response_string` only for the cezzis.com-style checks.

2. **Update the template + ConfigMaps.** Add the new env vars to the tracked `src/cezzis_com_cloudsync_api/.env` (empty value) and to `.iac/k8s-loc/configmap.yml` / `.iac/k8s-cloudsync/configmap.yml` with the real values. If the probe needs a secret (auth header containing a subscription key), it belongs in the ExternalSecrets (`external-secrets.yml`), not the ConfigMap — see how `COCKTAILS_API_AVAILABILITY_TEST_AUTH_HEADER` is handled.

3. **README parity.** Add the new env vars to the README Configuration sample.

4. **Probe target conventions.** Sibling APIs are probed at their `/api/v1/health/ping` endpoint (not the liveness path); the availability-test headers mirror the APIM subscription keys the service already uses.

5. **Gates.** `make standards` then `make test`; `kubectl kustomize` both k8s dirs renders; the README env sample matches the ConfigMaps.

6. **Commit style.** `feat(availability): ...` (the maintainer commits — never commit automatically).