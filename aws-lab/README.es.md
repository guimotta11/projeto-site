[English](README.md) · [Português](README.pt-BR.md) · **Español**

# Ejecutar el laboratorio

[README del repositorio](../README.es.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

Ejecuta los comandos desde la raíz del repositorio en Bash con AWS CLI v2, Docker, Python 3.10+ y boto3. Selecciona una cuenta de laboratorio y comprueba la identidad con `aws sts get-caller-identity`. Usa el mismo perfil y la región `us-east-2` en todos los pasos. Se necesitan permisos para crear los recursos de ambas plantillas, incluidos los roles de IAM, registrar revisiones de tareas, actualizar el servicio y consultar los registros.

```bash
python -m pip install boto3
aws sts get-caller-identity
```

La pila crea una VPC con dos subredes públicas en zonas de disponibilidad distintas. El ALB recibe HTTP en el puerto 80. Solo su grupo de seguridad puede acceder a Nginx en el puerto 8080. Fargate usa una dirección IPv4 pública para acceder a ECR, S3 y CloudWatch por HTTPS sin una puerta de enlace NAT. El rol de ejecución permite descargar imágenes de este repositorio y escribir en el grupo de registros del laboratorio. Los registros caducan a los siete días.

## Construir y desplegar

La pila del registro crea un repositorio ECR con etiquetas inmutables. Ambas imágenes contienen el mismo catálogo. La imagen saludable devuelve HTTP 200 en `/health` y la defectuosa devuelve 503. El servicio comienza con la imagen saludable fijada por su digest. Ejecuta los comandos en orden con una pila de registro nueva.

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

## Probar la reversión automática

Usa una pila dedicada al laboratorio. El script comprueba el catálogo, la hoja de estilos y la ruta de salud, registra una revisión con la imagen defectuosa e inicia un despliegue gradual. El mínimo del 100% y el máximo del 200% permiten que la tarea saludable siga atendiendo solicitudes mientras ECS prueba una sustituta. El ALB comprueba `/health` cada cinco segundos. El circuit breaker de ECS puede revertir un despliegue fallido a la última revisión completada.

```bash
python aws-lab/rollback.py --stack-name projeto-site-ecs --region us-east-2
```

El script consulta el catálogo público aproximadamente cada dos segundos y revisa el historial de despliegues de ECS. Verifica la revisión restaurada, el estado del destino y las respuestas HTTP. Después busca las respuestas 503 de las tareas fallidas en CloudWatch. Tras la verificación, desregistra la revisión fallida y guarda un informe JSON. Si se interrumpe, consulta el servicio y el historial antes de repetir la prueba.

## Validación en AWS

El 29/12/2026 (UTC), el despliegue en `us-east-2` alcanzó un estado estable con una tarea saludable en Fargate. El ALB devolvió HTTP 200 para el catálogo, el CSS y `/health` antes y después de la prueba. El HTML y el CSS coincidían con los archivos del repositorio.

Desplegué la revisión 2 con un fallo en la ruta de salud. CloudWatch registró 26 respuestas HTTP 503 en `/health`. Tras tres fallos de tareas, el circuit breaker de ECS inició la reversión automática a la revisión 1. ECS confirmó `ROLLBACK_SUCCESSFUL`.

Las **154 solicitudes de la muestra** al catálogo público devolvieron HTTP 200. El despliegue fallido duró **298,376 segundos** desde su creación hasta su finalización. La reversión duró **16,589 segundos** desde el inicio de la reversión hasta su finalización, según las marcas de tiempo de ECS.

[Evidencias](evidence/rollback.json) · [Informe de incidente](incident.es.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Eliminar recursos

Fargate, el balanceador, las direcciones IPv4 públicas, los registros y el almacenamiento de imágenes pueden generar cargos. Elimina primero la pila del servicio. Al eliminar la pila del registro también se borran las imágenes. Usa únicamente las pilas dedicadas al laboratorio.

```bash
aws cloudformation delete-stack --stack-name projeto-site-ecs --region us-east-2
aws cloudformation wait stack-delete-complete --stack-name projeto-site-ecs --region us-east-2
aws cloudformation delete-stack --stack-name projeto-site-registry --region us-east-2
aws cloudformation wait stack-delete-complete --stack-name projeto-site-registry --region us-east-2
docker logout "${REGISTRY%%/*}"
```
