# Arquitetura da Central FAQ RAG

[← Voltar ao README](README.md)

Este documento explica **como as peças do sistema se encaixam**: componentes, rede, onde cada dado fica e como a informação circula. Para as rotas e os fluxos da API, veja [API e fluxos](03-api-e-fluxos.md). Para ambientes, alarmes e custos, veja [Ambientes e implantação](04-ambientes.md).

## Visão geral

O projeto é um **MVP de estudo**: uma aplicação em containers rodando em uma EC2, com PostgreSQL no RDS, PDFs no S3 e respostas geradas pelo Amazon Bedrock. O ambiente local é independente da AWS, e seus dados não são sincronizados.

```mermaid
flowchart LR
    U[Navegador] --> ALB[ALB público :8501]
    ALB --> ST[Streamlit]
    subgraph EC2["EC2 privada (Docker Compose)"]
        ST --> API[FastAPI]
        API --> CH[(ChromaDB<br/>vetores)]
        API --> OL[Ollama<br/>embeddings]
    end
    API --> RDS[(RDS PostgreSQL)]
    API --> S3[(S3<br/>PDFs)]
    API --> BR[Amazon Bedrock<br/>respostas RAG]
```

Em resumo:

1. O usuário acessa o **Streamlit** pelo ALB.
2. O Streamlit conversa com a **FastAPI**, que decide quem pode fazer o quê e coordena os demais serviços.
3. Os textos dos FAQs são transformados em **vetores** (Ollama) e guardados no **ChromaDB**, o que permite buscar por significado.
4. Para gerar uma resposta, a API envia a pergunta e os trechos encontrados ao **Bedrock**.

## Glossário rápido

| Termo | Significado neste projeto |
| --- | --- |
| **RAG** | *Retrieval-Augmented Generation*: o sistema primeiro busca trechos relevantes nos FAQs e depois pede a um modelo de linguagem que responda com base neles. |
| **Embedding / vetor** | Representação numérica do significado de um texto. Textos com significado parecido geram vetores próximos. |
| **Trecho (chunk)** | Pedaço do texto de um FAQ, com até 1.200 caracteres e sobreposição de até 150. Cada trecho vira um vetor. |
| **Busca semântica** | Busca por significado, comparando vetores pela distância de cosseno. Não usa o modelo que gera respostas. |
| **JWT** | Token assinado que a API entrega no login e que o usuário envia nas requisições seguintes. |

## Componentes

| Componente | Função | Onde roda |
| --- | --- | --- |
| Streamlit | Interface de consulta e gestão. | Container na EC2 |
| FastAPI | Autenticação, permissões, publicação e consultas. | Container na EC2 |
| ChromaDB | Trechos, vetores e metadados. O volume fica no disco da EC2. | Container na EC2 |
| Ollama | Executa o modelo de embedding `nomic-embed-text`. | Container na EC2 |
| RDS PostgreSQL | Usuários, perfis, FAQs, versões, texto extraído e referências aos PDFs. | Serviço gerenciado, fora dos containers |
| S3 | PDFs originais e ZIP da aplicação, em buckets separados. | Serviço gerenciado |
| Bedrock | Executa o Nova Micro para gerar as respostas RAG. | Serviço gerenciado |
| CloudWatch | Painel, métricas, alarmes e logs. | Serviço gerenciado |

No ambiente local, o Docker também executa um PostgreSQL separado, em vez do RDS.

## Rede e segurança

O Terraform cria uma **VPC exclusiva** para o projeto, em Ohio (`us-east-2`), separada da VPC principal da conta. Isso isola o MVP: ele não compartilha rede com outros recursos, e qualquer problema no ambiente de estudo fica contido nessa VPC.

```mermaid
flowchart TB
    User([Usuário<br/>IP autorizado]) -->|HTTP :8501| ALB
    subgraph AWS["Conta AWS de estudo"]
        subgraph VPC["VPC dedicada do projeto - us-east-2"]
            subgraph PUB["Sub-redes públicas"]
                ALB[ALB]
                NAT[NAT Gateway]
            end
            subgraph PRIV["Sub-redes privadas"]
                EC2["EC2<br/>Streamlit, FastAPI, ChromaDB, Ollama"]
                RDS[(RDS PostgreSQL)]
            end
        end
        S3[(S3: PDFs e releases)]
        BR[Amazon Bedrock]
        SM[Secrets Manager]
        SSM[Systems Manager]
        CW[CloudWatch]
    end
    ALB --> EC2
    EC2 --> RDS
    EC2 --> NAT
    NAT --> S3 & BR & SM & CW
    SSM -. acesso administrativo .-> EC2
```

- **Entrada:** o ALB recebe HTTP na porta 8501, somente de IPs autorizados, verifica a saúde do Streamlit e encaminha o tráfego a ele. Um security group controla o tráfego permitido, mas não cria por si só um caminho de rede.
- **EC2 privada:** a aplicação não tem IP público. O acesso administrativo é feito pelo **Systems Manager**.
- **Permissões e segredos:** uma role IAM permite que a aplicação acesse os serviços AWS, e os segredos ficam no **Secrets Manager**.
- **Atenção:** o acesso atual usa **HTTP, sem HTTPS**. Por isso, o ambiente é indicado apenas para estudo e **não deve receber dados reais sensíveis**.

## Autenticação

No login, a API consulta o usuário no PostgreSQL e confere a senha com bcrypt. Em seguida, emite um **JWT com validade de oito horas**. Nas rotas protegidas, a API valida o token e carrega o usuário do banco.

- Usuários autenticados podem **consultar** FAQs.
- `manager` e `admin` podem **gerir** FAQs, conforme as regras da aplicação.
- Na AWS, os usuários são cadastrados por procedimento administrativo.

Os detalhes estão em [API e fluxos](03-api-e-fluxos.md#login-e-autorização).

## Onde cada dado fica

| Dado | Onde fica |
| --- | --- |
| PDF original | Bucket S3 de documentos (na AWS) ou volume local (no ambiente local) |
| Texto extraído, metadados e a chave do PDF no S3 | PostgreSQL |
| Usuários, perfis, FAQs e versões | PostgreSQL |
| Trechos, vetores e metadados de busca | ChromaDB, em volume Docker no disco da EC2 |
| Pacote da aplicação (ZIP de release) | Bucket S3 de releases |

O PDF original **não é salvo como arquivo dentro do PostgreSQL**: o banco guarda o texto extraído e os metadados, incluindo a chave do arquivo no S3.

## Como a informação circula

### Publicação de um PDF

1. O gestor envia o PDF pelo Streamlit, e a API extrai o texto e salva o PDF original no S3.
2. A API registra o FAQ, a versão e o texto no PostgreSQL.
3. O texto é dividido em trechos, o Ollama gera os vetores e o ChromaDB os armazena.
4. A API confirma o registro no PostgreSQL.

Esse fluxo envolve vários serviços e **não constitui uma transação única** entre eles: falhas intermediárias podem exigir reconciliação. O passo a passo da API está em [API e fluxos](03-api-e-fluxos.md#publicação-de-pdf).

### Consulta: busca semântica e resposta RAG

```mermaid
flowchart LR
    subgraph Busca["Busca semântica"]
        direction LR
        P1[Pergunta] --> E1[Embedding<br/>Ollama] --> C1[ChromaDB] --> T1[Trechos similares]
    end
    subgraph RAG["Resposta RAG"]
        direction LR
        P2[Pergunta] --> E2[Embedding<br/>Ollama] --> C2[ChromaDB] --> T2[Trechos] --> B[Bedrock<br/>Nova Micro] --> R[Resposta e fontes]
    end
```

- A **busca semântica não chama o modelo gerador** do Bedrock. Ela usa o Ollama apenas para criar o vetor da pergunta.
- Na **resposta RAG**, a pergunta e os trechos recuperados são enviados ao Bedrock.
- O perfil `us.amazon.nova-micro-v1:0` pode encaminhar o processamento para Ohio, Virgínia ou Oregon.
- A aplicação **não treina modelos** ao publicar ou consultar documentos.
- A relevância serve para ordenar resultados. Ela **não é a probabilidade** de uma resposta estar correta.

## Monitoramento

O ALB observa a saúde do Streamlit, mas a contagem de tráfego dele não equivale às chamadas feitas internamente à API. Por isso, a API registra **um evento por requisição HTTP**, e o Docker envia esses logs ao CloudWatch, onde um filtro alimenta a métrica `CentralFAQ/API / TotalRequisicoesAPI`. O evento de contagem não inclui URL, corpo, credenciais nem identidade, embora outros logs do processo possam conter dados adicionais.

Também existe um orçamento de custo do Bedrock no AWS Budgets. Os alarmes, o fluxo da métrica e suas limitações estão em [Ambientes e implantação](04-ambientes.md#monitoramento-e-alarmes).

## Escalabilidade e limites

- Existe **uma EC2 de aplicação, sem Auto Scaling**.
- Uma segunda EC2 precisaria **compartilhar o banco vetorial** e tratar as **sessões do Streamlit**. Copiar os containers não compartilha os vetores automaticamente.

## Antes de uma implantação empresarial

São necessários:

- HTTPS;
- revisão de identidade e permissões;
- backups testados e recuperação de índices;
- avaliação de custos, privacidade e disponibilidade.
