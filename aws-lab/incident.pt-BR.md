[English](incident.md) · **Português** · [Español](incident.es.md)

# Relato de incidente — Rollback automático do ECS no AWS Fargate

Em 29 de dezembro de 2026, simulei uma falha no catálogo de cursos em `us-east-2`. A nova revisão do serviço falhou nas verificações de saúde. O Amazon ECS restaurou automaticamente a revisão 1 em **16,589 segundos** a partir do início do rollback. As **154 requisições da amostra** ao catálogo público retornaram HTTP 200.

## O que falhou e como identifiquei a causa

Antes da atualização, o Application Load Balancer (ALB) tinha um alvo saudável. O catálogo, a folha de estilos e a rota `/health` retornavam HTTP 200. Implantei a revisão 2 com uma imagem configurada para falhar de propósito e observar se o ECS manteria o catálogo disponível durante a implantação.

O catálogo continuou respondendo, mas a verificação de saúde falhou. Comparei os identificadores das imagens nas definições de tarefa com a configuração do Nginx. O [Dockerfile](../Dockerfile) usa o argumento `HEALTH` para escolher a configuração da rota. As duas imagens servem o mesmo HTML e CSS. A [versão saudável](health/healthy.conf) retorna HTTP 200 e `ok`. Na [versão de teste](health/unhealthy.conf), o [Nginx](nginx.conf) responde com HTTP 503 e `unhealthy` a cada requisição a `/health`.

A [configuração do ALB](template.yaml) exige HTTP 200 na verificação feita a cada cinco segundos. Após duas falhas consecutivas, o ALB considera o alvo indisponível. Os **26 registros** correspondem a verificações HTTP que falharam. O circuit breaker do ECS contou **três falhas de tarefas** e iniciou o rollback ao atingir esse limite.

## Logs e linha do tempo

Conferi os eventos abaixo no AWS CloudTrail. Os horários estão em UTC, em 29 de dezembro de 2026. A tabela resume as chamadas de API sem os identificadores da conta e dos recursos.

| Horário | Evento do CloudTrail | O que o evento mostra |
|---|---|---|
| 21:29:34 | `RegisterTaskDefinition` | Registro da imagem original para a revisão 1. |
| 21:33:43 | `RegisterTaskDefinition`, `UpdateService` | Registro da imagem com falha e solicitação da revisão 2. |
| 21:38:54 | `DescribeServiceDeployments` | Consulta aos dados da implantação usados no cálculo das durações. |
| 21:38:55 | `FilterLogEvents` | Consulta ao CloudWatch Logs com o filtro `"/health" "503"`. |
| 21:38:55 | `DeregisterTaskDefinition` | Retirada da revisão 2 após a verificação da recuperação. |
| 21:45:34 | `DeleteLogGroup` | Remoção do grupo de logs do catálogo durante a limpeza. |

O CloudTrail registra a consulta. O [relatório do teste](evidence/rollback.json) preserva a contagem retornada pelo CloudWatch. A limpeza removeu as linhas originais do Nginx. Estes são os campos relevantes do relatório.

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

## Recuperação e verificação

Acompanhei a implantação no ECS pelos estados `IN_PROGRESS`, `ROLLBACK_IN_PROGRESS` e `ROLLBACK_SUCCESSFUL`. Durante a atualização, o serviço exigia pelo menos 100% da capacidade desejada em tarefas saudáveis e permitia até 200% de capacidade total. Com uma tarefa prevista, essa configuração permitiu que a tarefa original continuasse atendendo às requisições enquanto o ECS testava a substituta.

Confirmei que a revisão 1 estava ativa novamente, com uma tarefa em execução e um alvo saudável no ALB. O catálogo e o CSS retornaram HTTP 200, e `/health` respondeu com HTTP 200 e `ok`. O [script de teste](rollback.py) consultou o catálogo a cada dois segundos, em média. As 154 consultas tiveram sucesso. Os **298,376 segundos** abrangem toda a implantação com falha. Os **16,589 segundos** correspondem apenas ao rollback, segundo os horários do ECS.

## Medidas preventivas e próximos passos

- **Já implementado.** O [workflow do GitHub Actions](../.github/workflows/ecs-lab.yml) compila as duas imagens. Os [testes dos contêineres](test_container.py) comparam o HTML e o CSS com os arquivos de origem e verificam a resposta de saúde esperada para cada variante.
- **Antes de publicar.** Testar a imagem identificada pelo digest escolhido para a implantação. Exigir HTTP 200 e `ok` em `/health` e bloquear a imagem de teste mesmo que ela tenha passado nas verificações próprias do CI.
- **Durante a implantação.** Configurar alertas para falhas de implantação no ECS e alvos indisponíveis no ALB. Conferir a revisão ativa, o motivo indicado pelo ALB e os logs do Nginx antes de tentar novamente.
- **Antes da limpeza.** Salvar uma amostra dos logs de falha sem dados sensíveis, com horários em UTC e revisões das tarefas, para permitir o rastreamento de cada requisição.

[Guia do laboratório](README.pt-BR.md) · [Validação no PR #1](https://github.com/guimotta11/projeto-site/pull/1) · [Circuit breaker do ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
