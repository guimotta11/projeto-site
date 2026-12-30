**English** · [Português](README.pt-BR.md) · [Español](README.es.md)

# Course catalog on AWS Fargate

[![ECS lab validation](https://github.com/guimotta11/projeto-site/actions/workflows/ecs-lab.yml/badge.svg?event=pull_request)](https://github.com/guimotta11/projeto-site/actions/workflows/ecs-lab.yml)

I adapted a static course page into a containerized catalog. Nginx serves the HTML and CSS, Amazon ECR stores the images, and Amazon ECS runs the container on AWS Fargate. An Application Load Balancer (ALB) sends traffic to healthy tasks.

[Deployment and rollback guide](aws-lab/README.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## AWS validation

On December 29, 2026 (UTC), the deployment in `us-east-2` reached a steady state with one healthy Fargate task. The ALB returned HTTP 200 for the catalog, CSS and `/health` before and after the test. The served HTML and CSS matched the source files.

I deployed revision 2 with a failing health endpoint. CloudWatch recorded 26 HTTP 503 responses on `/health`. After three failed tasks, the ECS circuit breaker triggered an automatic rollback to revision 1. ECS reported `ROLLBACK_SUCCESSFUL`.

All **154 sampled requests** to the public catalog returned HTTP 200. The full deployment took **298.376 seconds** from creation to completion. The rollback itself took **16.589 seconds** from the start of the rollback to completion, according to ECS timestamps.

[Evidence](aws-lab/evidence/rollback.json) · [Incident report](aws-lab/incident.md)
