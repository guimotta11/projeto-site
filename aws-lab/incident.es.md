[English](incident.md) · [Português](incident.pt-BR.md) · **Español**

# Informe de incidente — Reversión automática de ECS en AWS Fargate

El 29 de diciembre de 2026 simulé un fallo en el catálogo de cursos en `us-east-2`. La nueva revisión del servicio falló en las comprobaciones de estado. Amazon ECS restauró automáticamente la revisión 1 en **16,589 segundos** desde el inicio de la reversión. Las **154 solicitudes de la muestra** al catálogo público devolvieron HTTP 200.

## Qué falló y cómo identifiqué la causa

Antes de la actualización, el Application Load Balancer (ALB) tenía un destino saludable. El catálogo, la hoja de estilos y la ruta `/health` devolvían HTTP 200. Desplegué la revisión 2 con una imagen configurada para fallar de forma deliberada y comprobar si ECS mantenía disponible el catálogo durante el despliegue.

El catálogo seguía respondiendo, pero la comprobación de estado fallaba. Comparé los identificadores de las imágenes de las definiciones de tarea con la configuración de Nginx. El [Dockerfile](../Dockerfile) utiliza el argumento `HEALTH` para elegir la configuración de la ruta. Ambas imágenes sirven el mismo HTML y CSS. La [versión saludable](health/healthy.conf) devuelve HTTP 200 y `ok`. En la [versión de prueba](health/unhealthy.conf), [Nginx](nginx.conf) responde con HTTP 503 y `unhealthy` a cada solicitud a `/health`.

La [configuración del ALB](template.yaml) exige HTTP 200 en la comprobación que realiza cada cinco segundos. Tras dos fallos consecutivos, el ALB considera que el destino no está disponible. Los **26 registros** corresponden a comprobaciones HTTP fallidas. El circuit breaker de ECS contabilizó **tres fallos de tareas** e inició la reversión al alcanzar ese umbral.

## Registros y cronología

Verifiqué estos eventos en AWS CloudTrail. Las horas corresponden al 29 de diciembre de 2026 en UTC. La tabla resume las llamadas a la API sin los identificadores de la cuenta ni de los recursos.

| Hora | Evento de CloudTrail | Qué muestra |
|---|---|---|
| 21:29:34 | `RegisterTaskDefinition` | Registro de la imagen original para la revisión 1. |
| 21:33:43 | `RegisterTaskDefinition`, `UpdateService` | Registro de la imagen con el fallo y solicitud de la revisión 2. |
| 21:38:54 | `DescribeServiceDeployments` | Consulta de los datos del despliegue utilizados para calcular las duraciones. |
| 21:38:55 | `FilterLogEvents` | Consulta a CloudWatch Logs con el filtro `"/health" "503"`. |
| 21:38:55 | `DeregisterTaskDefinition` | Retirada de la revisión 2 tras comprobar la recuperación. |
| 21:45:34 | `DeleteLogGroup` | Eliminación del grupo de registros del catálogo durante la limpieza. |

CloudTrail registra la consulta. El [informe de la prueba](evidence/rollback.json) conserva el recuento que devolvió CloudWatch. La limpieza eliminó las líneas originales de Nginx. Estos son los campos relevantes del informe.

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

## Recuperación y verificación

Seguí el despliegue en ECS a través de los estados `IN_PROGRESS`, `ROLLBACK_IN_PROGRESS` y `ROLLBACK_SUCCESSFUL`. El servicio mantenía al menos el 100 % de la capacidad deseada en buen estado y permitía hasta el 200 % durante la actualización. Con una tarea prevista, esta configuración permitió que la tarea original siguiera atendiendo solicitudes mientras ECS probaba la sustituta.

Confirmé que la revisión 1 volvía a estar activa, con una tarea en ejecución y un destino saludable en el ALB. El catálogo y el CSS devolvieron HTTP 200, y `/health` respondió con HTTP 200 y `ok`. El [script de prueba](rollback.py) consultó el catálogo aproximadamente cada dos segundos. Las 154 consultas tuvieron éxito. Los **298,376 segundos** abarcan todo el despliegue fallido. Los **16,589 segundos** corresponden solo a la reversión, según los tiempos de ECS.

## Medidas preventivas y próximos pasos

- **Ya implementado.** El [flujo de GitHub Actions](../.github/workflows/ecs-lab.yml) construye ambas imágenes. Las [pruebas de los contenedores](test_container.py) comparan el HTML y el CSS con los archivos originales y comprueban la respuesta de estado esperada para cada variante.
- **Antes de publicar.** Probar la imagen usando el mismo digest elegido para el despliegue. Exigir HTTP 200 y `ok` en `/health` y bloquear la imagen de prueba aunque haya superado sus propias verificaciones de CI.
- **Durante el despliegue.** Configurar alertas para los despliegues fallidos en ECS y los destinos no disponibles en el ALB. Revisar la versión activa, el motivo indicado por el ALB y los registros de Nginx antes de volver a intentarlo.
- **Antes de la limpieza.** Guardar una muestra de los registros de fallos sin datos sensibles, con las horas en UTC y las revisiones de las tareas, para poder rastrear cada solicitud.

[Guía del laboratorio](README.es.md) · [Validación en el PR #1](https://github.com/guimotta11/projeto-site/pull/1) · [Circuit breaker de ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
