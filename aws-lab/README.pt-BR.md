[English](README.md) · **Português** · [Español](README.es.md)

# Executar o laboratório

[README do repositório](../README.pt-BR.md) · [PR #1](https://github.com/guimotta11/projeto-site/pull/1)

Execute os comandos na raiz do repositório em Bash com AWS CLI v2, Docker, Python 3.10+ e boto3. Selecione uma conta de laboratório e confira a identidade com `aws sts get-caller-identity`. Use o mesmo perfil e a região `us-east-2` em todas as etapas. A implantação exige permissões para criar os recursos dos dois templates, incluindo funções do IAM, registrar revisões de tarefas, atualizar o serviço e consultar logs.

```bash
python -m pip install boto3
aws sts get-caller-identity
```

A stack cria uma VPC com duas sub-redes públicas em zonas de disponibilidade distintas. O ALB recebe HTTP na porta 80. Apenas o grupo de segurança do ALB pode acessar o Nginx na porta 8080. O Fargate usa um IPv4 público para acessar ECR, S3 e CloudWatch por HTTPS sem um gateway NAT. A função de execução pode baixar imagens desse repositório e gravar no grupo de logs do laboratório. Os logs expiram após sete dias.

## Construir e implantar

A stack do registro cria um repositório ECR com tags imutáveis. As duas imagens contêm o mesmo catálogo. A imagem saudável retorna HTTP 200 em `/health` e a imagem com falha retorna 503. O serviço começa com a imagem saudável fixada pelo digest. Execute os comandos em ordem com uma stack de registro nova.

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

## Testar o rollback automático

Use uma stack dedicada ao laboratório. O script verifica o catálogo, o CSS e a rota de saúde, registra uma revisão com a imagem defeituosa e inicia uma implantação gradual. O mínimo de 100% e o máximo de 200% permitem que a tarefa saudável continue atendendo enquanto o ECS testa uma substituta. O ALB verifica `/health` a cada cinco segundos. O circuit breaker do ECS pode reverter uma implantação com falha para a última revisão concluída.

```bash
python aws-lab/rollback.py --stack-name projeto-site-ecs --region us-east-2
```

O script consulta o catálogo público aproximadamente a cada dois segundos e acompanha o histórico de implantações do ECS. Ele verifica a revisão restaurada, a saúde do destino e as respostas HTTP, depois procura as respostas 503 das tarefas com falha no CloudWatch. Após a verificação, desregistra a revisão com falha e salva um relatório JSON. Em caso de interrupção, confira o serviço e o histórico antes de repetir o teste.

## Validação na AWS

A implantação inicial foi concluída em `us-east-2`. O ALB serviu o catálogo e o CSS com HTTP 200, e `/health` retornou `ok`. O teste de rollback está em andamento.

[PR #1](https://github.com/guimotta11/projeto-site/pull/1)

## Remover recursos

Fargate, balanceador, endereços IPv4 públicos, logs e armazenamento de imagens podem gerar cobranças. Remova primeiro a stack do serviço. A exclusão da stack do registro também apaga as imagens. Use apenas as stacks dedicadas ao laboratório.

```bash
aws cloudformation delete-stack --stack-name projeto-site-ecs --region us-east-2
aws cloudformation wait stack-delete-complete --stack-name projeto-site-ecs --region us-east-2
aws cloudformation delete-stack --stack-name projeto-site-registry --region us-east-2
aws cloudformation wait stack-delete-complete --stack-name projeto-site-registry --region us-east-2
docker logout "${REGISTRY%%/*}"
```
