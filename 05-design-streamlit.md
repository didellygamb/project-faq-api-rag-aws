# Design inicial do Streamlit

## Direção visual

Reaproveitar a organização do projeto de estudo: barra lateral com estado, navegação em abas e painéis claros. Trocar a identidade de "Guardião dos Dados" por uma base de conhecimento corporativa sóbria, focada em consulta e origem das respostas.

## Paleta aprovada para o protótipo

- **Azul-marinho `#102A43`**: títulos, barra lateral e textos de maior hierarquia.
- **Azul `#1D4ED8`**: ação principal e tab ativa.
- **Azul-petróleo `#0F766E`**: confirmação, estado disponível e detalhes positivos.
- **Cinza-claro `#F6F8FB`**: plano de fundo.
- **Cinza `#D9E2EC`**: divisórias e bordas discretas.

Evitar gradientes, cores muito saturadas e cartões excessivos. A interface deve priorizar legibilidade e confiança no conteúdo.

## Navegação

- **Consultar**: pergunta RAG, busca semântica, filtros por área e categoria, fontes citadas.
- **Meus documentos**: área do gestor para upload, nova versão e exclusão dos próprios FAQs.
- **Estatísticas**: FAQs publicados por área, categoria, gestor e atualização recente.

## Regras de interface

- A aba "Meus documentos" aparece somente para gestor ou administrador.
- Mostrar título, área, versão, data e status em cada resultado.
- Destacar a origem das respostas e permitir abrir os detalhes da fonte.
- Não exibir controles de publicação ou exclusão para colaboradores.
