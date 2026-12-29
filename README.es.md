[English](README.md) · [Português](README.pt-BR.md) · **Español**

# Catálogo de cursos en AWS Fargate

Transformé una página estática de cursos en un catálogo que se ejecuta en contenedores. Nginx sirve el HTML y el CSS, Amazon ECR almacena las imágenes y Amazon ECS ejecuta el contenedor en AWS Fargate. Un Application Load Balancer (ALB) dirige el tráfico a las tareas saludables.

[Guía de despliegue y reversión](aws-lab/README.es.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Validación en AWS

El despliegue inicial se completó en `us-east-2`. El ALB sirvió el catálogo y el CSS con HTTP 200 y `/health` devolvió `ok`. La prueba de reversión está en curso.
