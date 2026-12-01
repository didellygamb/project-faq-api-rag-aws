# Visão do produto

[← Voltar ao README](README.md)

Este documento descreve **para quem o produto serve e o que ele faz**: o problema, os papéis de uso, as jornadas principais, o escopo do MVP e as regras de publicação. Para o funcionamento técnico, veja [Arquitetura](02-arquitetura.md) e [API e fluxos](03-api-e-fluxos.md).

## O problema e a proposta

Em uma empresa, os funcionários nem sempre conhecem as atividades e os processos das outras áreas. Para esclarecer dúvidas, precisam recorrer aos colegas dessas equipes, e novos colaboradores levam ainda mais tempo para encontrar essas informações.

A **Central FAQ RAG** centraliza esse conhecimento: cada gestor publica o FAQ da sua área, e todos os colaboradores consultam uma única base, por busca semântica ou por perguntas em linguagem natural.

## Público e papéis

| Papel | O que pode fazer |
| --- | --- |
| **Colaborador** | Consultar os FAQs publicados e visualizar as fontes das respostas. |
| **Gestor** | Enviar, listar e excluir (logicamente) os documentos enviados por ele, e publicar imediatamente a versão final. |
| **Administrador** | Gerenciar usuários e áreas, gerir os documentos de todos os gestores e visualizar estatísticas globais. |

> Na AWS, os usuários são cadastrados por procedimento administrativo: a API não possui endpoint de criação de usuários.

## Jornadas principais

**Gestor: publicar o FAQ da área**

1. Entra com e-mail corporativo e senha.
2. Envia um PDF, ou cadastra o FAQ em texto, informando área, título, categoria e tags.
3. Ao concluir o envio, o FAQ já fica publicado e disponível para consulta.
4. Acompanha seus documentos e as estatísticas no painel.

**Colaborador: tirar uma dúvida**

1. Entra com e-mail corporativo e senha.
2. Escreve a pergunta, podendo filtrar por área e categoria.
3. Escolhe entre **buscar documentos** (trechos mais parecidos, sem gerar resposta) ou **perguntar ao assistente** (resposta gerada a partir dos trechos).
4. Confere as **fontes** utilizadas na resposta.

## Escopo do MVP

- Upload de PDF e cadastro de FAQ em texto.
- Classificação por área, título, categoria, tags e data de publicação.
- Busca semântica, sem uso do modelo gerador.
- Perguntas RAG com geração de resposta: no ambiente local, por um modelo no Ollama; na AWS, pelo Amazon Bedrock (Nova Micro).
- Lista de fontes, estatísticas e painel simples do gestor.
- Exclusão lógica do documento, com remoção de seus trechos do índice vetorial.

## Regra de publicação

O gestor envia **somente a versão final**. Ao concluir o upload, o FAQ fica **publicado** e disponível para consulta, sem etapa de aprovação.

```mermaid
flowchart LR
    A[Gestor envia a versão final] --> B[FAQ publicado e disponível para consulta]
    B --> C{Atualização?}
    C -->|Sim| D[Nova versão publicada]
    D --> E[Versão anterior sai do RAG<br/>e permanece no histórico]
    C -->|Exclusão| F[Documento arquivado<br/>e trechos removidos do índice]
```

- **Atualização:** cria uma nova versão. A anterior deixa de ser recuperável pelo RAG, mas permanece no histórico.
- **Exclusão:** é lógica. O documento é arquivado e seus trechos saem do índice vetorial, mas o histórico no banco é mantido, e isso não significa a exclusão física do PDF.

## Limites atuais do MVP

O que ainda não está implementado, e que vale conhecer antes de usar:

- PDFs escaneados, que são só imagem, **não são suportados**: o OCR não está implementado.
- Não há **limite mínimo de relevância** nas consultas, nem paginação na listagem de FAQs.
- Não há endpoint de **criação de usuários**.
- O acesso na AWS usa **HTTP, sem HTTPS**: o ambiente é indicado apenas para estudo, sem dados reais sensíveis.

As melhorias previstas estão no [Roadmap](README.md#roadmap) do README.
