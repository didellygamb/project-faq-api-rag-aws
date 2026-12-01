# Central FAQ RAG

> MVP de uma base de conhecimento corporativa: gestores publicam os FAQs de suas áreas e colaboradores consultam tudo em um só lugar, por busca semântica ou perguntas em linguagem natural (RAG).

![Status](https://img.shields.io/badge/status-MVP%20de%20estudo-orange)
![Python](https://img.shields.io/badge/Python-FastAPI%20%7C%20Streamlit-blue)
![AWS](https://img.shields.io/badge/AWS-Terraform-232F3E)

**Sumário:** [Demonstração](#demonstração) · [Objetivo](#objetivo) · [Funcionalidades](#funcionalidades) · [Arquitetura](#arquitetura) · [Decisões de arquitetura](#decisões-de-arquitetura-e-trade-offs) · [Roadmap](#roadmap) · [Limitações](#limitações-e-avisos)

## Sobre o projeto

Em uma empresa, os funcionários nem sempre conhecem as atividades e os processos das outras áreas. Para esclarecer dúvidas, precisam recorrer aos colegas dessas equipes; para novos colaboradores, encontrar essas informações pode levar ainda mais tempo.

A **Central FAQ RAG** centraliza esse conhecimento e torna a consulta mais ágil:

- cada **gestor** publica e atualiza o FAQ da sua área (texto ou PDF);
- os **colaboradores** cadastrados acessam com e-mail corporativo e senha;
- a consulta é feita por **busca semântica** ou por **perguntas em linguagem natural**, sempre com base nos FAQs publicados.

## Demonstração

*Pergunta em linguagem natural respondida pelo assistente, com as fontes utilizadas.*

**Vídeo completo (1 min):** [assistir a demonstração](imagens/demo.mp4). Mostra o login, a publicação de um FAQ em PDF, as estatísticas por área e categoria, a busca semântica e a resposta RAG.



https://github.com/user-attachments/assets/241eef10-2b1f-4087-975f-be914a22be21





## Objetivo

**Objetivo do produto:** permitir que gestores publiquem versões finais dos FAQs de suas áreas e que todos os colaboradores consultem uma base de conhecimento única, confiável e fácil de pesquisar, reduzindo a dependência de perguntas diretas a outras equipes.

**Objetivo de aprendizado:** o projeto foi desenvolvido para estudar e aplicar, de ponta a ponta, conhecimentos em **APIs**, **RAG** (Retrieval-Augmented Generation) e **infraestrutura AWS provisionada com Terraform**.

> **Escopo:** este é um ambiente de estudo, não um produto pronto para produção. Veja [Limitações e avisos](#limitações-e-avisos).

## Funcionalidades

- Autenticação com JWT (validade de 8 horas) e senhas com bcrypt.
- Perfis de acesso: colaborador, gestor (`manager`) e administrador (`admin`).
- Publicação de FAQs em texto ou a partir de **PDF** (com texto extraível, até 10 MB), com versionamento.
- **Busca semântica:** retorna os trechos mais parecidos com a pergunta, sem chamar o modelo gerador.
- **Resposta RAG:** gera uma resposta a partir dos trechos recuperados, com indicação das fontes.
- Filtros por área e categoria nas consultas.
- Monitoramento com CloudWatch, alarme de status da EC2, contagem de requisições da API e orçamento de custo do Bedrock.

### Perfis

| Perfil | O que pode fazer |
| --- | --- |
| Colaborador | Consultar FAQs publicados (busca semântica e RAG). |
| Gestor (`manager`) | Publicar e administrar os **próprios** FAQs. |
| Administrador (`admin`) | Gerir os FAQs de todas as áreas. |

## Arquitetura

```mermaid
flowchart LR
    U[Navegador] --> ALB[ALB público :8501]
    ALB --> ST[Streamlit]
    subgraph EC2["EC2 privada (Docker Compose)"]
        ST --> API[FastAPI]
        API --> CH[(ChromaDB<br/>vetores)]
        API --> OL[Ollama<br/>nomic-embed-text]
    end
    API --> RDS[(RDS PostgreSQL)]
    API --> S3[(S3<br/>PDFs)]
    API --> BR[Amazon Bedrock<br/>Nova Micro]
```

Resumo do funcionamento:

1. O **Streamlit** oferece a interface; a **FastAPI** controla autenticação, permissões e fluxos.
2. Ao publicar um FAQ, o texto é dividido em trechos, o **Ollama** gera os embeddings e o **ChromaDB** armazena os vetores.
3. Na consulta, a pergunta vira embedding, o ChromaDB devolve os trechos mais similares e, no modo RAG, o **Bedrock (Nova Micro)** gera a resposta.

Detalhes completos em [Arquitetura](02-arquitetura.md) e [API e fluxos](03-api-e-fluxos.md).

### Rede e segurança

A aplicação roda em uma **VPC dedicada**, separada da VPC principal da conta AWS. Essa escolha ajuda a isolar a rede do projeto: o MVP tem suas próprias sub-redes, tabelas de rota e security groups. A VPC não isola todos os recursos ou riscos da conta; permissões IAM, serviços compartilhados e configurações de segurança também precisam ser gerenciados.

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
                EC2["EC2 m7i-flex.large<br/>Streamlit, FastAPI, ChromaDB, Ollama"]
                RDS[(RDS PostgreSQL)]
            end
        end
        S3[(S3: PDFs e releases)]
        BR[Amazon Bedrock<br/>Nova Micro]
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

- **Somente o ALB é público**, e recebe tráfego apenas de IPs autorizados.
- **EC2 e RDS ficam em sub-redes privadas**, sem IP público.
- **Sem SSH:** o acesso administrativo à EC2 passa pelo Systems Manager.
- **Segredos e credenciais** ficam no Secrets Manager, e a EC2 acessa os serviços AWS por uma role IAM.
- **Logs sem dados sensíveis:** o evento de contagem de requisições da API não registra URL, corpo, token nem identidade do usuário.

## Stack

| Camada | Tecnologias |
| --- | --- |
| Interface e API | Streamlit, Python, FastAPI |
| RAG e busca | ChromaDB, Ollama (`nomic-embed-text`), Amazon Bedrock (Nova Micro) |
| Persistência | PostgreSQL (RDS), S3 (PDFs), ChromaDB em volume na EC2 |
| Infraestrutura | Docker, Docker Compose, Terraform, VPC, ALB, EC2, NAT Gateway |
| Segurança e operação | JWT, bcrypt, IAM, Secrets Manager, Systems Manager, CloudWatch, AWS Budgets |

## Ambientes

| | Local | AWS |
| --- | --- | --- |
| Execução | Docker Compose no computador | EC2 privada com Docker Compose |
| Banco | PostgreSQL em container | RDS PostgreSQL |
| PDFs | Volume local | Bucket S3 privado |
| Geração de resposta | Ollama (padrão) | Amazon Bedrock (Nova Micro) |
| Interface | `http://localhost:8501` | ALB (HTTP, restrito por IP) |
| Swagger | `http://localhost:8000/docs` | Não exposto (exige acesso seguro, como túnel) |

Os ambientes são independentes: **os dados locais não são sincronizados com a AWS**.

### Alarmes e monitoramento na AWS

O ambiente AWS tem monitoramento de custo e de uso, que é o que protege uma conta de estudo contra gastos e comportamentos inesperados.

| Alarme | Serviço | O que acompanha | Como foi configurado |
| --- | --- | --- | --- |
| **Orçamento do Bedrock** | AWS Budgets (Billing and Cost Management) | Custo mensal do Amazon Bedrock, que gera as respostas RAG | Criado manualmente: orçamento de **US$ 10/mês**, com alerta em **50% (US$ 5)** |
| **Volume de requisições da API** | CloudWatch Alarms | Total de requisições HTTP recebidas pela API, na métrica `CentralFAQ/API / TotalRequisicoesAPI` | Métrica criada pelo Terraform; o limite do alarme e a notificação por e-mail são configurados manualmente |
| **Status da EC2** | CloudWatch Alarms | Saúde da instância que roda a aplicação | Alarme de status da EC2 |

**Orçamento do Bedrock.** É uma notificação, **não uma cobrança fixa e não bloqueia o uso**. Serve para avisar cedo se o gasto com o modelo sair do esperado, por exemplo por uso excessivo ou loop em um cliente.

**Contagem de requisições da API.** O fluxo é:

1. Um middleware da API (`backend/app/request_logging.py`) registra **um evento JSON por requisição HTTP**, de qualquer rota, incluindo `/health` e a documentação.
2. O driver `awslogs` do Docker envia esses logs ao grupo `/central-faq-rag/production/api` no CloudWatch, em Ohio, com retenção de 14 dias.
3. Um filtro de métrica, criado pelo Terraform, soma os eventos `api_request` na métrica `TotalRequisicoesAPI`.
4. O alarme compara essa métrica com um limite definido manualmente e avisa por e-mail.

Alguns detalhes importantes:

- A métrica existe porque a contagem de tráfego do ALB **não equivale** às chamadas feitas internamente à API.
- O evento de contagem registra o método HTTP, mas **não a URL, o corpo, tokens nem a identidade do usuário**.
- O alarme apenas notifica: **não cria nem bloqueia instâncias**.
- Períodos sem logs podem aparecer como "sem dados", e falhas ou atrasos no envio dos logs podem afetar a contagem.
- O grupo de logs também recebe outros logs do processo, que podem conter informações adicionais. Logs e métricas podem gerar custo.

## Decisões de arquitetura e trade-offs

O projeto foi construído em uma **conta gratuita da AWS, para estudo**. Parte das decisões abaixo reflete o que estava disponível nessa conta, e isso está explícito de propósito.

| Decisão | Escolha | Motivo | Trade-off |
| --- | --- | --- | --- |
| Rede | VPC dedicada, separada da principal | Isolar a rede do projeto e controlar seus acessos | Mais recursos de rede para manter (NAT, sub-redes, security groups); a VPC não isola todos os riscos da conta |
| Instância | EC2 `m7i-flex.large` | Era o modelo disponível na conta gratuita capaz de rodar o Ollama com qualidade melhor. Nos testes com instâncias da família t (como a t3), a resposta por LLM demorava demais | É o maior item de custo fixo (cerca de US$ 70/mês na estimativa de referência) |
| Embeddings | Ollama (`nomic-embed-text`) na própria EC2 | A busca semântica não envia dados a nenhum serviço gerador | Exige uma instância com mais CPU e memória |
| Geração de resposta | Amazon Bedrock com Nova Micro | Estava disponível na conta de teste e é o modelo recomendado pela AWS para texto e RAG | A pergunta e os trechos recuperados saem da EC2 para o Bedrock |
| Escala | Instância única, sem Auto Scaling | Suficiente para o tamanho do MVP | Sem alta disponibilidade; uma segunda EC2 exigiria banco vetorial compartilhado e tratamento de sessões do Streamlit |
| Vetores | ChromaDB em volume Docker na EC2 | Mantém o MVP simples, com tudo da busca no mesmo host | Os vetores vivem no disco da instância; exigem backup e recuperação planejados |
| Acesso administrativo | Systems Manager, sem SSH | EC2 sem IP público e sem porta administrativa aberta | A API e o RDS não têm acesso direto para depuração (ver Roadmap) |
| Entrada | ALB com HTTP restrito por IP | Suficiente para estudo, sem domínio nem certificado | Sem HTTPS: não usar dados reais sensíveis |

### Onde está o custo

Na estimativa de referência (30/11/2026, Ohio, antes de créditos e impostos), a **infraestrutura fixa soma cerca de US$ 150/mês**, e a maior parte vem da EC2, do NAT Gateway e do ALB. A geração com Nova Micro custa uma fração disso: cerca de **US$ 0,11 para 1.000 perguntas**, no exemplo de 2.000 tokens de entrada e 300 de saída por pergunta. Em um projeto assim, o custo está em manter os recursos ligados, não em chamar o modelo. Os cálculos completos estão em [Ambientes e implantação](04-ambientes.md).

## Roadmap

Melhorias identificadas durante o desenvolvimento, agrupadas por tema.

### Escalabilidade

- [ ] **Migrar para o Amazon ECS**, com um serviço e um container por tarefa (interface, API, embeddings e banco vetorial), permitindo escalar cada parte de forma independente.
- [ ] Separar o banco vetorial em um serviço compartilhado, requisito para rodar mais de uma réplica da aplicação.

### Acesso e depuração

- [ ] **Túnel pelo Systems Manager até o RDS**, usando a EC2 como caminho, para acompanhar o banco de usuários no pgAdmin sem tornar o RDS público.
- [ ] **Túnel pelo Systems Manager até a API (porta 8000)** para usar o Swagger no ambiente AWS, com os dados reais da EC2. Hoje o Swagger só é usado localmente, sem relação com os dados do ambiente AWS.

### Segurança

- [ ] HTTPS com ACM e domínio próprio no ALB.
- [ ] Avaliar VPC endpoints (por exemplo, para o S3) para reduzir o tráfego pelo NAT Gateway.
- [ ] Revisão de identidade, permissões IAM e fluxo de cadastro de usuários, hoje feito por procedimento administrativo.

### Dados e confiabilidade

- [ ] Backup testado do volume do ChromaDB e rotina de recuperação do índice.
- [ ] Reconciliação entre S3, PostgreSQL e ChromaDB, que hoje não compartilham uma transação única.
- [ ] OCR para PDFs escaneados.

### Qualidade do RAG

- [ ] Limiar mínimo de relevância para evitar respostas baseadas em trechos fracos.
- [ ] Conjunto de perguntas de teste para avaliar respostas e fontes.
- [ ] Busca híbrida (semântica e por palavras-chave) e reranking dos trechos.

### Entrega

- [ ] **Automatizar a atualização da aplicação na EC2.** O deploy já parte do Terraform, executado no container de ferramentas, que mantém a infraestrutura e o pacote de release. O passo que falta é aplicar a nova versão na instância em execução (atualizar os arquivos e reconstruir os containers afetados) como parte desse mesmo fluxo, por exemplo disparando o Systems Manager ao final do `apply`. Depois disso, o fluxo pode ser encapsulado em um pipeline de CI/CD.
- [ ] **Proteger os vetores do ChromaDB durante as atualizações.** Os vetores ficam em volume Docker no disco da EC2, então recriar a instância pode apagar o índice. Para tornar o deploy seguro:
  - mover os dados do ChromaDB para um **volume EBS separado**, com `delete_on_termination = false`, para que a recriação da EC2 apenas reanexe o disco;
  - criar **snapshots automáticos** desse volume (Data Lifecycle Manager ou AWS Backup, configurados no Terraform);
  - criar uma **rotina de reindexação**, que relê o texto extraído no PostgreSQL e gera os embeddings de novo, já que os vetores são dados derivados.

## Como começar

Comece pelo **[Guia de execução por ambiente](README-EXECUCAO.md)**, que explica como subir o projeto localmente e na AWS.

## Documentação

| Documento | Conteúdo |
| --- | --- |
| [README-EXECUCAO.md](README-EXECUCAO.md) | Guia de execução por ambiente (comece por aqui) |
| [01-visao-do-produto.md](01-visao-do-produto.md) | Visão do produto |
| [02-arquitetura.md](02-arquitetura.md) | Arquitetura e componentes |
| [03-api-e-fluxos.md](03-api-e-fluxos.md) | Rotas da API e fluxos |
| [04-ambientes.md](04-ambientes.md) | Ambientes, implantação e estimativa de custo |
| [05-design-streamlit.md](05-design-streamlit.md) | Design inicial da interface |
| [infrastructure/README.md](infrastructure/README.md) | Ambiente AWS com Terraform |

## Limitações e avisos

- **Ambiente de estudo:** o acesso ao Streamlit na AWS usa **HTTP (sem HTTPS)**, restrito por IP. Não utilize dados reais ou sensíveis sem HTTPS e uma revisão de segurança.
- **Privacidade na geração:** no modo RAG na AWS, a pergunta e os trechos recuperados são enviados ao Amazon Bedrock. A aplicação não treina modelos com os documentos.
- **PDFs escaneados** (somente imagem) não são suportados: OCR não está implementado.
- **Sem transação única** entre S3, PostgreSQL e ChromaDB: falhas parciais na publicação podem exigir reconciliação.
- **Instância única:** não há Auto Scaling; o ChromaDB fica em volume da própria EC2. A evolução prevista (ECS, túneis de acesso, HTTPS, backups) está no [Roadmap](#roadmap).
- **Custos:** a infraestrutura AWS gera custo enquanto estiver ligada (estimativa de referência em [Ambientes e implantação](04-ambientes.md)). O orçamento do Bedrock é apenas um alerta e não bloqueia o uso.
- **Antes de um uso empresarial:** HTTPS, revisão de identidade e permissões, backups testados, recuperação de índices e avaliação de custos, privacidade e disponibilidade.
- **Nunca publique** no repositório arquivos `.env`, state do Terraform, planos, credenciais ou arquivos de variáveis particulares.
