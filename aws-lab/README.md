**English** · [Português](README.pt-BR.md) · [Español](README.es.md)

# Run the lab

[Repository README](../README.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

Run the commands from the repository root in Bash with AWS CLI v2, Docker, Python 3.10+ and boto3. Select a lab account and verify it with `aws sts get-caller-identity`. Use the same profile and `us-east-2` throughout. The deployment needs permission to create the resources in both templates, including IAM roles, and to register task revisions, update the service and read logs.

```bash
python -m pip install boto3
aws sts get-caller-identity
```

The stack creates a VPC with two public subnets in different Availability Zones. The ALB accepts HTTP on port 80. Only its security group can reach Nginx on port 8080. Fargate uses a public IPv4 address to reach ECR, S3 and CloudWatch over HTTPS without a NAT gateway. The task execution role can pull from this repository and write to the lab log group. Logs expire after seven days.

## Build and deploy

The registry stack creates an immutable ECR repository. Both images contain the same catalog. The healthy image returns HTTP 200 at `/health`, and the unhealthy one returns 503. The service starts with the healthy image pinned by digest. Run the commands in order with a fresh registry stack.

```bash
aws cloudformation deploy --template-file aws-lab/registry.yaml --stack-name projeto-site-registry --region us-east-2
REGISTRY=$(aws cloudformation describe-stacks --stack-name projeto-site-registry --region us-east-2 --query "Stacks[0].Outputs[?OutputKey=='RepositoryUri'].OutputValue | [0]" --output text)
ARN=$(aws cloudformation describe-stacks --stack-name projeto-site-registry --region us-east-2 --query "Stacks[0].Outputs[?OutputKey=='RepositoryArn'].OutputValue | [0]" --output text)
aws ecr get-login-password --region us-east-2 | docker login --username AWS --password-stdin "${REGISTRY%%/*}"
for variant in healthy unhealthy; do
  docker build --platform linux/amd64 --build-arg HEALTH="$variant" -t "$REGISTRY:$variant" .
  docker push "$REGISTRY:$variant"
done
DIGEST=$(aws ecr describe-images --repository-name "${REGISTRY#*/}" --image-ids imageTag=healthy --region us-east-2 --query 'imageDetails[0].imageDigest' --output text)
aws cloudformation deploy --template-file aws-lab/template.yaml --stack-name projeto-site-ecs --region us-east-2 --capabilities CAPABILITY_IAM --parameter-overrides "RepositoryArn=$ARN" "ImageUri=$REGISTRY@$DIGEST"
SITE=$(aws cloudformation describe-stacks --stack-name projeto-site-ecs --region us-east-2 --query "Stacks[0].Outputs[?OutputKey=='SiteUrl'].OutputValue | [0]" --output text)
curl -fsS "$SITE/"
curl -fsS "$SITE/health"
```

## Test automatic rollback

Use a dedicated lab stack. The script checks the catalog, stylesheet and health endpoint, registers a revision with the unhealthy image and starts a rolling deployment. The 100% minimum and 200% maximum let the healthy task keep serving while ECS tests a replacement. The ALB checks `/health` every five seconds. The ECS deployment circuit breaker can roll back a failed deployment to the last completed revision.

```bash
python aws-lab/rollback.py --stack-name projeto-site-ecs --region us-east-2
```

The script samples the public catalog approximately every two seconds and checks ECS deployment history. It verifies the restored revision, target health and HTTP responses, then checks CloudWatch for 503 responses from the failed tasks. It deregisters the failed revision after verification and saves a JSON report. If interrupted, check the service and deployment history before repeating the test.

## AWS validation

On December 29, 2026 (UTC), the deployment in `us-east-2` reached a steady state with one healthy Fargate task. The ALB returned HTTP 200 for the catalog, CSS and `/health` before and after the test. The served HTML and CSS matched the source files.

I deployed revision 2 with a failing health endpoint. CloudWatch recorded 26 HTTP 503 responses on `/health`. After three failed tasks, the ECS circuit breaker triggered an automatic rollback to revision 1. ECS reported `ROLLBACK_SUCCESSFUL`.

All **154 sampled requests** to the public catalog returned HTTP 200. The full deployment took **298.376 seconds** from creation to completion. The rollback itself took **16.589 seconds** from the start of the rollback to completion, according to ECS timestamps.

[Evidence](evidence/rollback.json) · [Incident report](incident.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Remove resources

Fargate, the load balancer, public IPv4 addresses, logs and image storage can incur charges. Remove the service stack first. The registry stack deletes its images when removed. Use only the dedicated lab stacks.

```bash
aws cloudformation delete-stack --stack-name projeto-site-ecs --region us-east-2
aws cloudformation wait stack-delete-complete --stack-name projeto-site-ecs --region us-east-2
aws cloudformation delete-stack --stack-name projeto-site-registry --region us-east-2
aws cloudformation wait stack-delete-complete --stack-name projeto-site-registry --region us-east-2
docker logout "${REGISTRY%%/*}"
```
