**English** · [Português](README.pt-BR.md) · [Español](README.es.md)

# Course catalog on AWS Fargate

I adapted a static course page into a containerized catalog. Nginx serves the HTML and CSS, Amazon ECR stores the images, and Amazon ECS runs the container on AWS Fargate. An Application Load Balancer (ALB) sends traffic to healthy tasks.

[Deployment and rollback guide](aws-lab/README.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## AWS validation

The initial deployment succeeded in `us-east-2`. The ALB served the catalog and stylesheet with HTTP 200, and `/health` returned `ok`. The rollback test is in progress.
