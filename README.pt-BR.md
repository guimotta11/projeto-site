[English](README.md) · **Português** · [Español](README.es.md)

# Catálogo de cursos no AWS Fargate

Transformei uma página estática de cursos em um catálogo executado em contêineres. O Nginx serve o HTML e o CSS, o Amazon ECR armazena as imagens e o Amazon ECS executa o contêiner no AWS Fargate. Um Application Load Balancer (ALB) encaminha o tráfego para tarefas saudáveis.

[Guia de implantação e rollback](aws-lab/README.pt-BR.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Validação na AWS

A implantação inicial foi concluída em `us-east-2`. O ALB serviu o catálogo e o CSS com HTTP 200, e `/health` retornou `ok`. O teste de rollback está em andamento.
