[English](README.md) · [Português](README.pt-BR.md) · **Español**

# Catálogo de cursos en AWS Fargate

[![Validación del laboratorio de ECS](https://github.com/guimotta11/projeto-site/actions/workflows/ecs-lab.yml/badge.svg?event=pull_request)](https://github.com/guimotta11/projeto-site/actions/workflows/ecs-lab.yml)

Transformé una página estática de cursos en un catálogo que se ejecuta en contenedores. Nginx sirve el HTML y el CSS, Amazon ECR almacena las imágenes y Amazon ECS ejecuta el contenedor en AWS Fargate. Un Application Load Balancer (ALB) dirige el tráfico a las tareas saludables.

[Guía de despliegue y reversión](aws-lab/README.es.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Validación en AWS

El 29/12/2026 (UTC), el despliegue en `us-east-2` alcanzó un estado estable con una tarea saludable en Fargate. El ALB devolvió HTTP 200 para el catálogo, el CSS y `/health` antes y después de la prueba. El HTML y el CSS coincidían con los archivos del repositorio.

Desplegué la revisión 2 con un fallo en la ruta de salud. CloudWatch registró 26 respuestas HTTP 503 en `/health`. Tras tres fallos de tareas, el circuit breaker de ECS inició la reversión automática a la revisión 1. ECS confirmó `ROLLBACK_SUCCESSFUL`.

Las **154 solicitudes de la muestra** al catálogo público devolvieron HTTP 200. El despliegue fallido duró **298,376 segundos** desde su creación hasta su finalización. La reversión duró **16,589 segundos** desde el inicio de la reversión hasta su finalización, según las marcas de tiempo de ECS.

[Evidencias](aws-lab/evidence/rollback.json) · [Informe de incidente](aws-lab/incident.es.md)
