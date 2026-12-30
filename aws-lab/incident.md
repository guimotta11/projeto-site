**English** · [Português](incident.pt-BR.md) · [Español](incident.es.md)

# Incident report — Automatic ECS rollback on AWS Fargate

On December 29, 2026, I ran a controlled failure exercise on the course catalog in `us-east-2`. The new revision of the service failed its health checks. Amazon ECS restored revision 1 automatically in **16.589 seconds** after rollback started. All **154 sampled requests** to the public catalog returned HTTP 200.

## What failed and how I diagnosed it

Before the update, the Application Load Balancer (ALB) had one healthy target. The catalog, stylesheet and `/health` all returned HTTP 200. I then deployed revision 2 with a deliberately unhealthy image to test whether ECS would keep serving the catalog during a failed rollout.

The catalog and the health endpoint gave different signals. I compared the image digests in the task definitions with the Nginx configuration. The [Dockerfile](../Dockerfile) selects a health configuration using the `HEALTH` build argument. Both variants serve the same HTML and CSS. The [healthy variant](health/healthy.conf) returns HTTP 200 and `ok`. The [test variant](health/unhealthy.conf) makes [Nginx](nginx.conf) return HTTP 503 and `unhealthy` on every request to `/health`.

The [ALB configuration](template.yaml) expects HTTP 200 every five seconds and marks a target unhealthy after two consecutive failures. The **26 log entries** count failed HTTP checks. The **three failures** counted by the ECS deployment circuit breaker refer to tasks. At the threshold of three, ECS started the rollback.

## Logs and timeline

I checked these events in AWS CloudTrail. Times are UTC on December 29, 2026. The table shows selected API calls with account and resource identifiers omitted.

| Time | CloudTrail event | What it shows |
|---|---|---|
| 21:29:34 | `RegisterTaskDefinition` | Registered the original image for revision 1. |
| 21:33:43 | `RegisterTaskDefinition`, `UpdateService` | Registered the failing image and requested revision 2. |
| 21:38:54 | `DescribeServiceDeployments` | Queried the deployment details used to calculate elapsed times. |
| 21:38:55 | `FilterLogEvents` | Queried CloudWatch Logs with the filter `"/health" "503"`. |
| 21:38:55 | `DeregisterTaskDefinition` | Deregistered revision 2 after verifying recovery. |
| 21:45:34 | `DeleteLogGroup` | Removed the catalog log group during cleanup. |

CloudTrail records the query. The [test report](evidence/rollback.json) preserves the count returned by CloudWatch. Cleanup removed the original Nginx log lines. These are the relevant fields from the report.

```json
{
  "circuit_breaker": {
    "status": "TRIGGERED",
    "failureCount": 3,
    "threshold": 3
  },
  "http_samples": {
    "200": 154
  },
  "health_503_log_entries": 26,
  "healthy_targets_after": 1
}
```

## Recovery and verification

I followed the deployment in ECS from `IN_PROGRESS` through `ROLLBACK_IN_PROGRESS` to `ROLLBACK_SUCCESSFUL`. The service was configured to keep at least 100% of its desired capacity healthy and to allow up to 200% during an update. With one desired task, this allowed the original task to keep serving traffic while ECS tested a replacement.

I verified that revision 1 was active again, with one running task and one healthy ALB target. The catalog and CSS returned HTTP 200, and `/health` returned HTTP 200 with `ok`. The [test script](rollback.py) sampled the catalog about every two seconds. All 154 samples succeeded. The **298.376 seconds** cover the entire failed deployment. The **16.589 seconds** measure only the rollback, using ECS timestamps.

## Prevention and follow-up

- **Already in place.** The [GitHub Actions workflow](../.github/workflows/ecs-lab.yml) builds both variants. The [container tests](test_container.py) compare the HTML and CSS with the source files and check the expected health response for each variant.
- **Before a release.** Test the exact image digest selected for deployment. Require HTTP 200 and `ok` on `/health` and reject the test image even if its own CI checks passed.
- **During a rollout.** Alert on failed ECS deployments and unhealthy ALB targets. Check the active revision, the target health reason and the Nginx logs before retrying.
- **Before cleanup.** Save a redacted sample of the failed health checks with their UTC timestamps and task revisions so the next investigation can trace individual requests.

[Lab guide](README.md) · [Validation record in PR #1](https://github.com/guimotta11/projeto-site/pull/1) · [ECS circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
