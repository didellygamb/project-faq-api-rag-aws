# Central FAQ RAG — guia de execução por ambiente

Use este arquivo conforme o ambiente em que deseja trabalhar. **Não misture os
arquivos de desenvolvimento local com os da AWS.**

| Ambiente | Objetivo | Arquivos e comando principais |
| --- | --- | --- |
| Local | Estudo, desenvolvimento e testes no computador | `.env` + `docker-compose.yml` |
| AWS | Ambiente pessoal temporário de validação | `infrastructure/` + Terraform + `docker-compose.aws.yml` |

## Ambiente 1 — desenvolvimento local

Neste ambiente, tudo roda no computador: PostgreSQL, ChromaDB, Ollama, API e
Streamlit. Os dados não saem da máquina, exceto se você alterar o código para
usar serviços externos.

### 1. Pré-requisitos

1. Instale e inicie o Docker Desktop.
2. Confirme que ele está funcionando no PowerShell:

```powershell
docker version
```

3. Abra o PowerShell na pasta do projeto:

```powershell
cd "endereço_pasta_repo"
```

Recomendação: tenha pelo menos 8 GB livres de RAM; 16 GB oferece uma experiência
mais confortável com os modelos locais.

### 2. Criar a configuração local (`.env`)

O arquivo `.env` contém configurações **somente do computador local**. Ele não
é enviado ao Git, ao ZIP ou ao S3.

Execute uma vez:

```powershell
Copy-Item .env.example .env
notepad .env
```

No arquivo aberto, altere estes três valores. A senha precisa ser idêntica nas
duas primeiras linhas abaixo:

```env
POSTGRES_PASSWORD=EscolhaUmaSenhaLocalForte
DATABASE_URL=postgresql+psycopg://central_faq:EscolhaUmaSenhaLocalForte@postgres:5432/central_faq
JWT_SECRET=crie-uma-chave-local-longa-e-aleatoria
```

Os demais valores podem permanecer como vieram no `.env.example` para o estudo
local. Mantenha também:

```env
STORAGE_BACKEND=local
SEED_DEMO_USERS=true
```

> `POSTGRES_PASSWORD` protege o banco local. `JWT_SECRET` assina os tokens de
> login. Os dois devem ser diferentes e nunca devem ser publicados.

### 3. Subir os containers

Ainda na raiz do projeto, execute:

```powershell
docker compose up --build -d
docker compose ps
```

Espere até que `postgres`, `chroma`, `ollama`, `api` e `streamlit` estejam com
status **Up**. Na primeira execução, a API pode levar alguns segundos para
criar as tabelas do banco.

Se a API aparecer como `Exited`, veja a causa com:

```powershell
docker compose logs --tail=100 api
```

### 4. Baixar os modelos locais

Execute estes dois comandos uma única vez. Os modelos ficam no volume Docker e
não são baixados novamente enquanto esse volume existir:

```powershell
docker compose exec ollama ollama pull nomic-embed-text
docker compose exec ollama ollama pull llama3.2:3b
```

- `nomic-embed-text`: transforma pergunta e documentos em vetores para busca
  semântica.
- `llama3.2:3b`: gera a resposta RAG quando o usuário escolhe esse modo.

### 5. Abrir e testar a aplicação

Abra no navegador:

```text
http://localhost:8501
```

Contas criadas somente para demonstração local:

| Papel | E-mail | Senha | Pode fazer |
| --- | --- | --- | --- |
| Administrador | `admin@empresa.local` | `senha123` | Gerir todos os documentos |
| Gestora | `gestor@empresa.local` | `senha123` | Publicar e arquivar os próprios documentos |
| Colaborador | `colaborador@empresa.local` | `senha123` | Consultar FAQs publicados |

Para testar a API diretamente, abra:

```text
http://localhost:8000/docs
```

### 6. Parar, reiniciar ou atualizar o ambiente local

Parar sem apagar dados:

```powershell
docker compose down
```

Iniciar novamente:

```powershell
docker compose up -d
```

Depois de alterar Python, dependências ou Dockerfile, reconstruir:

```powershell
docker compose up --build -d --force-recreate api streamlit
```

### 7. Apagar todos os dados locais — opcional e destrutivo

Use somente se quiser reiniciar banco, documentos, índice Chroma e modelos
locais do zero:

```powershell
docker compose down -v
```

Depois, retorne ao passo 3 e ao passo 4.

## Ambiente 2 — AWS pessoal de validação

Neste ambiente, não copie `.env.example` e não crie um `.env` de produção.
O Terraform cria senhas e chaves, guarda os segredos no AWS Secrets Manager e
a EC2 os busca por uma role IAM.

Você precisa somente de Docker Desktop e seu IP público atual. A configuração
da conta AWS é feita dentro do container Terraform com `aws configure`. O ALB
será público, mas aceitará HTTP somente do seu IP `/32`. Não há VPN, domínio,
ACM, API Gateway ou dependência de uma empresa.

O passo a passo completo está em `infrastructure/README.md`. Em resumo,
descubra seu IP e grave-o em `allowed_cidr_blocks`:

```powershell
(Invoke-RestMethod -Uri "https://checkip.amazonaws.com").Trim()
Copy-Item infrastructure\terraform.tfvars.example infrastructure\terraform.tfvars
notepad infrastructure\terraform.tfvars
```

Exemplo do valor esperado:

```hcl
allowed_cidr_blocks = ["198.51.100.25/32"]
```

Nunca substitua esse valor por `0.0.0.0/0`.

### 3. Planejar e criar a infraestrutura

Siga exclusivamente o passo a passo de `infrastructure/README.md`. Ele mostra
como criar a imagem Docker, abrir o container, executar `aws configure` dentro
dele, validar o Terraform, revisar o plano e aplicar a infraestrutura.

O Terraform cria o ZIP automaticamente, envia ao bucket S3 privado e a EC2
baixa/descompacta esse ZIP no primeiro boot. Você não precisa compactar nem
subir arquivos manualmente.

### 4. Após o deploy

1. Copie o output `application_url` e abra-o pela mesma rede/IP usado em
   `allowed_cidr_blocks`.
2. Cadastre usuários de teste diretamente no PostgreSQL, pelo Systems Manager,
   conforme a próxima seção.
4. Abra o dashboard CloudWatch criado pelo Terraform para acompanhar a EC2,
   ALB e RDS.

### 5. Criar usuários de teste no ambiente AWS

Em produção, nenhuma conta de demonstração existe. Abra uma sessão na EC2 pelo
Console AWS: **Systems Manager → Session Manager → Start session**. Dentro da
sessão, execute:

```bash
sudo -i
cd /opt/central-faq/source
APP_ENV_FILE=/opt/central-faq/app.env docker compose -f docker-compose.aws.yml exec api \
  python backend/scripts/create_user.py \
  --email ana.lima@empresa.com \
  --name "Ana Lima" \
  --area "Tecnologia" \
  --role manager
```

O terminal pede a senha duas vezes e armazena apenas o hash bcrypt no RDS.

| Papel | Permissão |
| --- | --- |
| `viewer` | Consultar FAQs publicados |
| `manager` | Publicar e arquivar seus próprios FAQs |
| `admin` | Administrar todos os FAQs |

## Como o RAG funciona em ambos os ambientes

1. O gestor publica um PDF ou texto final.
2. A API extrai o texto, divide em trechos e gera embeddings no Ollama.
3. Os vetores são armazenados no ChromaDB; os metadados ficam no PostgreSQL.
4. A busca semântica usa apenas embeddings + ChromaDB.
5. A resposta RAG recupera os trechos e usa o LLM local do Ollama.
6. O PDF original fica no volume Docker local ou no S3 privado na AWS.
