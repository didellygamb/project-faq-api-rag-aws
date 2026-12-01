# Subir a Central FAQ RAG na AWS

Siga os passos **na ordem**. Cada bloco informa onde o comando deve ser
executado: **PowerShell** (seu computador) ou **container** (terminal com
prompt `/workspace #`).

## Antes de começar

- Abra o Docker Desktop e confirme que ele está em execução.
- Não execute `terraform apply` antes de concluir o `terraform plan`.
- Os recursos AWS geram custo enquanto existirem.

## Passo 1 — conferir a configuração

**Onde:** PowerShell no seu computador.

Abra o PowerShell e execute esta linha:

```powershell
cd "C:\caminho\para\Central-FAQ-RAG"
```

Agora execute esta linha:

```powershell
notepad infrastructure\terraform.tfvars
```

No Bloco de Notas, confira estas três linhas. Substitua o endereço de exemplo
pelo seu IP público autorizado e escolha o tipo de instância adequado:

```hcl
aws_region          = "us-east-2"
allowed_cidr_blocks = ["203.0.113.10/32"] # Exemplo; não é um IP válido para o seu acesso.
instance_type       = "m7i-flex.large"
```

Salve o arquivo e feche o Bloco de Notas.

## Passo 2 — criar a imagem Docker

**Onde:** mesmo PowerShell.

Execute esta linha:

```powershell
docker build -t central-faq-terraform:1.0 -f infrastructure\Dockerfile infrastructure
```

Espere o comando terminar. Ele cria uma imagem com Terraform e AWS CLI.

## Passo 3 — abrir o container

**Onde:** mesmo PowerShell.

Copie este comando inteiro e pressione Enter uma vez:

```powershell
docker run --name central-faq-terraform -it -v ${PWD}\infrastructure:/workspace -v ${PWD}:/application:ro central-faq-terraform:1.0
```

Após isso, você estará dentro do container quando aparecer:

```text
/workspace #
```

Não execute comandos PowerShell a partir deste momento. Os próximos comandos
são comandos do container.

> Se receber uma mensagem dizendo que o nome `central-faq-terraform` já existe,
> execute no PowerShell `docker start -ai central-faq-terraform` em vez do
> comando acima.

## Passo 4 — configurar a conta AWS

**Onde:** dentro do container, no prompt `/workspace #`.

Execute esta linha:

```sh
aws configure
```

Responda às perguntas assim:

```text
AWS Access Key ID: sua access key
AWS Secret Access Key: sua secret key
Default region name: us-east-2
Default output format: json
```

Depois execute esta linha para confirmar a conta:

```sh
aws sts get-caller-identity
```

O comando deve mostrar o ID da sua conta AWS e o usuário/role autenticado.

## Passo 5 — preparar e validar Terraform

**Onde:** dentro do container.

Execute **uma linha por vez**, esperando cada uma terminar antes de executar a
próxima:

```sh
terraform init
```

```sh
terraform fmt -check
```

```sh
terraform validate
```

Se todos terminarem sem erro, continue.

## Passo 6 — gerar o plano

**Onde:** dentro do container.

Execute esta linha:

```sh
terraform plan -out=tfplan
```

Leia o resultado. Ele deve mostrar a criação de VPC, sub-redes, Security
Groups, ALB, EC2, RDS, S3, IAM, Secrets Manager e CloudWatch.

## Passo 7 — criar os recursos

**Onde:** dentro do container.

Somente se o plano estiver correto, execute esta linha:

```sh
terraform apply tfplan
```

Ao terminar, copie o valor de `application_url`. Abra essa URL no navegador.
O primeiro boot pode demorar alguns minutos, pois a EC2 baixa imagens Docker e
modelos do Ollama.

## Passo 8 — criar o usuário de teste

**Onde:** Console AWS no navegador.

Não use o CloudShell e não tente executar esta etapa antes de a EC2 existir.
O Systems Manager é um serviço do Console AWS que abre um terminal remoto já
conectado à EC2 criada pelo Terraform. Ele substitui SSH e não exige abrir a
porta 22.

1. Copie o valor `ec2_instance_id` exibido pelo Terraform.
2. Abra o Console AWS no navegador e confirme a região **Ohio (`us-east-2`)**
   no canto superior direito.
3. Pesquise por **Systems Manager** e abra o serviço.
4. No menu lateral, abra **Session Manager** e clique em **Start session**.
5. Selecione a instância cujo ID é igual ao `ec2_instance_id`.
6. Clique em **Start session**. Um terminal no navegador será aberto, já
   conectado à EC2.
7. Nesse terminal remoto, execute uma linha por vez:

```bash
sudo -i
```

```bash
cd /opt/central-faq/source
```

```bash
APP_ENV_FILE=/opt/central-faq/app.env docker compose -f docker-compose.aws.yml exec api python backend/scripts/create_user.py --email seu-email@exemplo.com --name "Seu Nome" --area "Tecnologia" --role admin
```

O terminal pedirá uma senha e a confirmação. Essa será a conta usada para
entrar na aplicação AWS.

## Passo 9 — destruir os recursos após os testes

**Onde:** PowerShell no seu computador e depois container.

No PowerShell, reabra o container:

```powershell
docker start -ai central-faq-terraform
```

No container, execute estas linhas, uma por vez:

```sh
terraform apply -var="deletion_protection=false"
```

```sh
terraform destroy -var="deletion_protection=false"
```

Leia e confirme o `destroy` somente se quiser apagar todos os recursos e parar
as cobranças AWS.
