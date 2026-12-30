[English](README.md) · **Português** · [Español](README.es.md)

# Catálogo de cursos no AWS Fargate

[![Validação do laboratório ECS](https://github.com/guimotta11/projeto-site/actions/workflows/ecs-lab.yml/badge.svg?event=pull_request)](https://github.com/guimotta11/projeto-site/actions/workflows/ecs-lab.yml)

Transformei uma página estática de cursos em um catálogo executado em contêineres. O Nginx serve o HTML e o CSS, o Amazon ECR armazena as imagens e o Amazon ECS executa o contêiner no AWS Fargate. Um Application Load Balancer (ALB) encaminha o tráfego para tarefas saudáveis.

[Guia de implantação e rollback](aws-lab/README.pt-BR.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Validação na AWS

Em 29/12/2026 (UTC), a implantação em `us-east-2` atingiu o estado estável com uma tarefa saudável no Fargate. O ALB retornou HTTP 200 para o catálogo, o CSS e `/health` antes e depois do teste. O HTML e o CSS entregues correspondiam aos arquivos do repositório.

Implantei a revisão 2 com uma falha na rota de saúde. O CloudWatch registrou 26 respostas HTTP 503 em `/health`. Após três falhas de tarefas, o circuit breaker do ECS iniciou o rollback automático para a revisão 1. O ECS confirmou `ROLLBACK_SUCCESSFUL`.

As **154 consultas amostradas** ao catálogo público retornaram HTTP 200. A implantação com falha durou **298,376 segundos** da criação à conclusão. A reversão levou **16,589 segundos** do início do rollback à conclusão, segundo os horários registrados pelo ECS.

[Evidências](aws-lab/evidence/rollback.json) · [Relato de incidente](aws-lab/incident.pt-BR.md)
