# Ambientes e implantação

[← Voltar ao README](README.md)

O projeto roda em dois ambientes **independentes**: o **local**, para desenvolvimento, e o **AWS**, provisionado com Terraform. Este documento descreve cada um, o monitoramento e os alarmes da AWS, como atualizar a aplicação e uma estimativa de custo. Para o desenho dos componentes e da rede, veja [Arquitetura](02-arquitetura.md).

## Comparativo

| | Local | AWS |
| --- | --- | --- |
| Execução | Docker Compose no computador | EC2 privada com Docker Compose |
| Banco relacional | PostgreSQL em container | RDS PostgreSQL |
| PDFs originais | Armazenamento local | Bucket S3 privado |
| Vetores | ChromaDB em volume Docker | ChromaDB em volume Docker no disco da EC2 |
| Embeddings | Ollama | Ollama na EC2 (`nomic-embed-text`) |
| Geração de resposta | Ollama (padrão) | Amazon Bedrock (Nova Micro) |
| Interface | `http://localhost:8501` | ALB, com HTTP restrito por IP |
| Swagger | `http://localhost:8000/docs` | Não exposto; exige acesso seguro, como um túnel |

## Ambiente local

O Docker Compose executa, no próprio computador, o Streamlit, a FastAPI, o PostgreSQL, o ChromaDB e o Ollama. O PDF original fica em armazenamento local, e os modelos de embedding e de geração rodam no Ollama por padrão. Os volumes preservam os dados enquanto não forem removidos.

Com os serviços iniciados:

- a interface fica em `http://localhost:8501`;
- o Swagger fica em `http://localhost:8000/docs`.

Esse ambiente tem **seu próprio banco e seus próprios usuários**: ele **não é sincronizado** com os dados do RDS na AWS.

## Ambiente AWS

| Componente | Implementação |
| --- | --- |
| Região e rede | Ohio (`us-east-2`), VPC exclusiva, sub-redes públicas e privadas. |
| Acesso à interface | ALB público com HTTP na porta 8501, restrito a origens permitidas. |
| Aplicação | Uma EC2 privada Amazon Linux 2023, com Docker Compose. |
| Banco relacional | PostgreSQL no RDS privado. |
| PDFs | Bucket S3 privado para documentos. |
| Código | ZIP em um bucket S3 de releases; o bootstrap baixa e descompacta o pacote. |
| Vetores | ChromaDB em volume Docker no disco da EC2. |
| Embeddings | `nomic-embed-text` no Ollama da EC2. |
| Resposta RAG | Nova Micro pelo Bedrock; a pergunta e os trechos são enviados ao serviço. |
| Acesso administrativo | Systems Manager; credenciais e configurações sensíveis no Secrets Manager. |
| Monitoramento | Painel e logs no CloudWatch; orçamento do Bedrock no AWS Budgets. |

### Escolhas desta configuração

O ambiente foi montado em uma **conta gratuita da AWS, para estudo**, e algumas escolhas refletem isso:

- **EC2 `m7i-flex.large`:** foi o modelo disponível na conta capaz de rodar o Ollama com qualidade melhor. Nos testes com instâncias da família t (como a t3), a resposta por LLM demorava demais.
- **Nova Micro:** estava disponível na conta de teste e é o modelo recomendado pela AWS para texto e RAG.
- **VPC separada da principal:** isola o projeto e protege toda a conta.

### Limite de segurança

O ALB atual **não oferece HTTPS**. Por isso, este ambiente é indicado **apenas para estudo e não deve receber dados reais sensíveis**.

## Monitoramento e alarmes

O ambiente AWS tem três mecanismos de acompanhamento de saúde, uso e custo:

| Alarme | Serviço | O que acompanha | Como foi configurado |
| --- | --- | --- | --- |
| **Orçamento do Bedrock** | AWS Budgets (Billing and Cost Management) | Custo mensal do Amazon Bedrock, que gera as respostas RAG | Criado manualmente: **US$ 10/mês**, com alerta em **50% (US$ 5)** |
| **Volume de requisições da API** | CloudWatch Alarms | Total de requisições HTTP à API, na métrica `CentralFAQ/API / TotalRequisicoesAPI` | Métrica criada pelo Terraform; o limite do alarme e a notificação por e-mail são configurados manualmente |
| **Status da EC2** | CloudWatch Alarms | Saúde da instância que roda a aplicação | Alarme de status da EC2 |

### Orçamento do Bedrock

É uma **notificação**, não uma cobrança fixa, e **não bloqueia o uso**. Serve para avisar cedo se o gasto com o modelo sair do esperado.

### Contagem de requisições da API

O fluxo funciona assim:

1. O middleware em `backend/app/request_logging.py` registra **um evento JSON por requisição HTTP recebida**, de qualquer método e rota, incluindo `/health` e a documentação.
2. O driver `awslogs` do Docker encaminha os logs da API, na EC2, para o grupo `/central-faq-rag/production/api`, em Ohio. O grupo retém os eventos por 14 dias.
3. Um filtro do CloudWatch Logs, criado pelo Terraform, soma os eventos `api_request` na métrica `CentralFAQ/API / TotalRequisicoesAPI`.
4. O alarme compara a métrica com um limite e envia uma notificação por e-mail. **O limite e o e-mail são configurados manualmente.**

Pontos importantes:

- A métrica existe porque a contagem de tráfego do ALB **não equivale** às chamadas feitas internamente à API.
- O evento registra o método HTTP, mas **não a URL, o corpo, tokens nem a identidade do usuário**.
- O alarme apenas **notifica**: não cria nem bloqueia instâncias.
- Períodos sem logs podem aparecer como "sem dados", e falhas ou atrasos no envio dos logs podem afetar a contagem.
- O grupo também recebe outros logs do processo, que podem conter informações adicionais. Logs e métricas podem gerar custos.

## Atualização da aplicação AWS

O Terraform é executado em um **container de ferramentas** e mantém a infraestrutura e o ZIP de release.

1. Revise o `terraform plan` **antes** do `apply`, principalmente se ele indicar a substituição da EC2 ou do RDS, ou a remoção de recursos.
2. Aplique a mudança com o Terraform.
3. Atualize os arquivos na EC2 e reconstrua os containers afetados.

**Atenção:** atualizar o ZIP no S3 **não atualiza automaticamente** uma EC2 que já está em execução, por isso o passo 3 é necessário.

Os vetores do ChromaDB ficam em um volume no disco da EC2. Substituir a instância ou excluir volumes sem planejar a preservação de usuários, documentos e vetores pode causar perda de dados.

Consulte [infrastructure/README.md](infrastructure/README.md) para as instruções de implantação.

**Nunca publique** no repositório o `.env`, o state do Terraform, planos, credenciais ou arquivos de variáveis particulares.

## Estimativa de custo mensal na AWS

Estimativa de referência em dólares, consultada em **30/11/2026**, para Ohio (`us-east-2`).

**Premissas:** preços sob demanda, **730 horas/mês**, recursos ligados o mês inteiro e a configuração do Terraform local. São valores de planejamento **antes de créditos e impostos**, não uma fatura real.

### Itens fixos

| Recurso | Hipótese | Estimativa/mês |
| --- | --- | ---: |
| EC2 Linux | 1 `m7i-flex.large`, US$ 0,0958/h × 730 h | US$ 69,93 |
| Disco EBS da EC2 | 50 GB gp3 × US$ 0,08/GB-mês | US$ 4,00 |
| RDS PostgreSQL | 1 `db.t3.micro`, Single-AZ, aprox. US$ 0,018/h × 730 h | US$ 13,14 |
| Armazenamento RDS | 20 GB gp2 × aprox. US$ 0,115/GB-mês | US$ 2,30 |
| NAT Gateway | 1 gateway × US$ 0,045/h × 730 h | US$ 32,85 |
| ALB | 1 ALB × US$ 0,0225/h × 730 h | US$ 16,43 |
| IPv4 públicos | Exemplo: 2 endereços do ALB + 1 do NAT × US$ 0,005/h × 730 h | US$ 10,95 |
| Secrets Manager | Exemplo: 2 segredos × US$ 0,40/mês | US$ 0,80 |
| **Subtotal indicativo** | Somente os itens acima | **US$ 150,40** |

Os maiores itens são a **EC2** (cerca de 46% do subtotal), o **NAT Gateway** (cerca de 22%) e o **ALB** (cerca de 11%). O número de endereços públicos do ALB pode variar: verifique o consumo real na conta. A VPC e os security groups, por si só, não representam cobrança horária neste cenário.

### O que o subtotal não inclui

O custo total esperado é o subtotal **mais** os itens variáveis abaixo, além de impostos e de outros recursos da conta:

| Item variável | De que depende |
| --- | --- |
| **Bedrock / Nova Micro** | Tokens de entrada e de saída. |
| **ALB (LCU)** | Capacidade utilizada, conforme conexões, tráfego e regras, além da hora do balanceador. |
| **NAT** | US$ 0,045 por GB processado (exemplo de Ohio), além das horas. Outras cobranças de transferência podem ocorrer. |
| **S3** | Volume, versões dos objetos e requisições. |
| **CloudWatch** | Ingestão e armazenamento de logs, métricas e alarmes, considerando eventuais franquias. O grupo de logs da API retém eventos por 14 dias. |
| **Secrets Manager** | Armazenamento dos segredos e chamadas à API. Verifique a quantidade efetiva de segredos na conta. |
| **Outros** | Backups e snapshots, transferências, API calls e eventual CPU excedente do RDS. |

### Exemplo: custo do Bedrock

Referência AWS para o Nova Micro: US$ 0,035 por milhão de tokens de entrada e US$ 0,14 por milhão de tokens de saída. Para **1.000 perguntas**, com média de 2.000 tokens de entrada e 300 de saída, a estimativa é de **US$ 0,112**. Confirme o preço aplicável ao perfil e à região antes de usar o cálculo.

O orçamento de US$ 10, com alerta em 50%, **não é uma cobrança fixa e não bloqueia o uso**.

### Créditos e uso intermitente

- No plano gratuito elegível, as cobranças de serviços elegíveis podem consumir os créditos. O saldo final depende do plano e das condições da conta.
- **Parar a EC2 e o RDS** reduz as horas de processamento, mas discos e armazenamento continuam sendo cobrados. **ALB e NAT** continuam consumindo enquanto existirem.
- O RDS interrompido é **reiniciado automaticamente após sete dias**.
- Não exclua recursos ou volumes sem planejar a preservação dos usuários, dos documentos e dos vetores.

### Fontes

[Preços EBS](https://aws.amazon.com/ebs/pricing/),
[preços RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/),
[preços VPC/NAT e IPv4](https://aws.amazon.com/vpc/pricing/),
[exemplo AWS de preços ALB e NAT](https://docs.aws.amazon.com/solutions/latest/prebid-server-deployment-on-aws/cost1.html),
[Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/),
[Bedrock](https://aws.amazon.com/bedrock/pricing/) e
[referência Nova Micro](https://aws.amazon.com/ar/blogs/machine-learning/effective-cost-optimization-strategies-for-amazon-bedrock/).
O valor da EC2 é uma referência independente para Ohio: [m7i-flex.large](https://instances.usage.ai/aws/ec2/m7i-flex.large).
