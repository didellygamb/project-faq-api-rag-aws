# API e fluxos

[← Voltar ao README](README.md)

Este documento descreve **o que a API faz**: as rotas existentes, como funcionam o login e as permissões, e os passos dos principais fluxos (publicar um PDF e consultar). Para a visão dos componentes e da rede, veja [Arquitetura](02-arquitetura.md).

## Papel da API

A FastAPI recebe as requisições do Streamlit, verifica o usuário e coordena o PostgreSQL, o armazenamento de PDFs, o ChromaDB e os modelos. Na AWS, ela se comunica internamente com os demais containers e com o RDS, o S3 e o Bedrock.

```text
Usuário → Streamlit → API → serviços e bancos → API → Streamlit → usuário
```

## Rotas existentes

| Método | Rota | Finalidade | Acesso |
| --- | --- | --- | --- |
| GET | `/health` | Verifica se a API responde. | Sem login |
| POST | `/auth/login` | Recebe e-mail e senha e retorna um JWT. | Sem login |
| GET | `/auth/me` | Retorna os dados do usuário autenticado. | Autenticado |
| GET | `/faqs` | Lista os FAQs publicados; aceita `area` e `mine`. | Autenticado (`mine` exige gestor ou admin) |
| POST | `/faqs` | Publica um FAQ em texto. | Gestor ou admin |
| POST | `/faqs/upload-pdf` | Publica um FAQ extraído de PDF. | Gestor ou admin |
| POST | `/faqs/{faq_id}/versions` | Publica uma nova versão textual. | Proprietário gestor ou admin |
| DELETE | `/faqs/{faq_id}` | Arquiva o FAQ e remove seus trechos do índice. | Proprietário gestor ou admin |
| POST | `/query/similar` | Busca trechos semelhantes, sem o LLM gerador. | Autenticado |
| POST | `/query` | Busca trechos e gera uma resposta RAG. | Autenticado |

Observações sobre o código atual:

- `GET /faqs` retorna a lista **sem paginação**.
- O filtro `mine=true` atende à listagem dos documentos do gestor. Por isso, **não existem** as rotas `GET /faqs/{faq_id}` nem `/manager/faqs`.
- **Não há endpoint de criação de usuários.** Na AWS, os usuários são cadastrados por procedimento administrativo.

## Login e autorização

1. `POST /auth/login` recebe um JSON com `email` e `password`.
2. A API busca o usuário no PostgreSQL e verifica a senha com bcrypt.
3. Se os dados estiverem corretos, retorna `access_token` e `token_type: bearer`.
4. As rotas protegidas recebem `Authorization: Bearer <token>`. A API valida o JWT e carrega o usuário do banco. O token **expira em oito horas**.
5. As operações de gestão exigem o perfil `manager` ou `admin`.

| Perfil | Permissões |
| --- | --- |
| Usuário autenticado | Consultar FAQs. |
| `manager` | Gerir apenas os **próprios** documentos. |
| `admin` | Gerir também os documentos de outros usuários. |

Credenciais inválidas produzem erro de autenticação, e o acesso sem o perfil adequado é recusado. `/health`, o login e a documentação (`/docs`) **não exigem autenticação**.

## Publicação de PDF

```mermaid
sequenceDiagram
    actor G as Gestor
    participant ST as Streamlit
    participant API as FastAPI
    participant S3 as S3 ou volume local
    participant PG as PostgreSQL
    participant OL as Ollama
    participant CH as ChromaDB
    G->>ST: envia o PDF e os metadados
    ST->>API: POST /faqs/upload-pdf
    API->>API: verifica o gestor e o arquivo
    API->>API: extrai o texto
    API->>S3: salva o PDF original
    API->>PG: cria o FAQ, a versão e o texto
    API->>API: divide o texto em trechos
    API->>OL: gera os embeddings
    OL-->>API: vetores
    API->>CH: armazena trechos e vetores
    API->>PG: confirma o registro
    API-->>ST: FAQ publicado
```

**Requisição:** o upload usa `multipart/form-data`, com os campos `file`, `title`, `area`, `category` e `tags`.

**Regras do arquivo:**

- Aceita PDFs **com texto extraível**, de **até 10 MB**.
- PDFs escaneados, que são só imagem, precisam de OCR, que **não está implementado**.

**Onde cada coisa é guardada:** o PDF original fica fora do PostgreSQL (no S3 na AWS, ou em volume no ambiente local). O PostgreSQL registra o texto extraído e seus metadados.

**Limites e cuidados:**

- S3, PostgreSQL e ChromaDB **não compartilham uma transação única**. Falhas parciais podem exigir reconciliação.
- Ao **arquivar** um FAQ, o histórico no banco é mantido e os trechos são removidos do índice. Isso **não significa exclusão física do PDF**.

## Consultas

```mermaid
sequenceDiagram
    actor U as Usuário
    participant API as FastAPI
    participant OL as Ollama
    participant CH as ChromaDB
    participant LLM as LLM gerador
    U->>API: pergunta
    API->>OL: gera o embedding da pergunta
    OL-->>API: vetor
    API->>CH: busca trechos similares
    CH-->>API: trechos
    alt Busca semântica - POST /query/similar
        API-->>U: trechos similares
    else Resposta RAG - POST /query
        API->>LLM: pergunta e trechos
        LLM-->>API: resposta
        API-->>U: resposta e fontes
    end
```

| | Busca semântica | Resposta RAG |
| --- | --- | --- |
| Rota | `POST /query/similar` | `POST /query` |
| Usa o Ollama para o vetor da pergunta | Sim | Sim |
| Usa o LLM gerador | **Não** | Sim |
| Retorno | `documents` e `model_used` | `answer`, `sources` e `model_used` |

**Qual é o LLM gerador?** Na AWS, é o **Nova Micro no Bedrock**, e a pergunta e os trechos recuperados são enviados ao serviço. No ambiente local, é o Ollama, por padrão.

**Parâmetros e limites:**

- `top_k` controla o número de trechos buscados, e pode haver filtros de área e categoria.
- **Não há limite mínimo de relevância configurado.**
- O valor de relevância **não é a probabilidade** de a resposta estar correta.
- O contrato de `/query/similar` não inclui o tempo total da consulta.

## Swagger (documentação interativa)

O FastAPI gera automaticamente o Swagger a partir da aplicação definida em `backend/app/main.py`, no caminho `/docs`. Ele lista as rotas, seus parâmetros e respostas, e permite enviar requisições à API.

| Ambiente | Como acessar |
| --- | --- |
| **Local** | Com a API ativa, abra `http://localhost:8000/docs`. Para usar as rotas protegidas, faça login e informe o token no Swagger. |
| **AWS** | Não é acessível pelo ALB. A API escuta na porta 8000 apenas na rede interna dos containers, e o ALB encaminha o tráfego ao Streamlit na porta 8501. Acrescentar `/docs` ao endereço do ALB não abre o Swagger. É necessário um caminho seguro adicional, como um túnel autorizado. |

**Atenção:** as operações do Swagger chamam a API do ambiente ao qual ele está conectado e **podem alterar dados reais** desse ambiente. O Swagger local usa apenas os dados locais, que não estão sincronizados com os da AWS.

## Monitoramento das requisições

O middleware da API registra **um evento para cada requisição HTTP recebida**, incluindo `/health` e `/docs`. Na AWS, o Docker envia os logs ao CloudWatch, e um filtro alimenta a métrica `CentralFAQ/API / TotalRequisicoesAPI`.

O evento de contagem não inclui URL, corpo, senha, token nem identidade. Outros logs do processo podem conter informações adicionais. O alarme de volume é criado manualmente.

O fluxo completo, os alarmes e as limitações estão em [Ambientes e implantação](04-ambientes.md#monitoramento-e-alarmes).
