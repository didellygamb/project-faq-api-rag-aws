"""Protótipo visual da Central FAQ RAG; não conectado à API."""

import streamlit as st

st.set_page_config(page_title="Central FAQ RAG", page_icon="📚", layout="wide")

st.markdown(
    """
    <style>
    .stApp { background: #F6F8FB; }
    [data-testid="stSidebar"] { background: #102A43; }
    [data-testid="stSidebar"] * { color: #F8FAFC; }
    h1, h2, h3 { color: #102A43; }
    .stButton > button[kind="primary"] {
        background: #1D4ED8;
        border-color: #1D4ED8;
        color: #FFFFFF;
    }
    .stButton > button[kind="secondary"] {
        border-color: #1D4ED8;
        color: #1D4ED8;
    }
    [data-testid="stMetricValue"] { color: #0F766E; }
    [data-baseweb="tab-list"] { gap: 20px; }
    button[data-baseweb="tab"] { color: #486581; }
    button[data-baseweb="tab"][aria-selected="true"] { color: #1D4ED8; }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.title("📚 Central FAQ")
    st.caption("Base corporativa de conhecimento")
    st.success("Base disponível")
    st.divider()
    st.caption("Usuário: Ana Lima")
    st.caption("Perfil: Gestora · Tecnologia")
    st.divider()
    st.metric("FAQs publicados", "128")
    st.metric("Atualizados este mês", "17")

st.title("Central de FAQs")
st.caption("Consulte respostas confiáveis, com fontes e versões publicadas pelas áreas.")

tab_consulta, tab_documentos, tab_stats = st.tabs(["🔎 Consultar", "📄 Meus documentos", "📊 Estatísticas"])

with tab_consulta:
    pergunta = st.text_input("O que você deseja saber?", placeholder="Ex.: Como solicito acesso a um sistema?")
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        st.selectbox("Área", ["Todas as áreas", "Tecnologia", "RH", "Financeiro", "Comercial"])
    with col2:
        st.selectbox("Categoria", ["Todas", "Acessos", "Processos", "Políticas", "Benefícios"])
    with col3:
        st.slider("Fontes", 1, 5, 3)

    a, b = st.columns(2)
    with a:
        st.button("Perguntar ao assistente", type="primary", use_container_width=True)
    with b:
        st.button("Buscar documentos", use_container_width=True)

    st.subheader("Resposta")
    st.info("As solicitações de acesso devem ser registradas no portal de serviços. A aprovação do gestor é necessária para perfis administrativos.")
    with st.expander("Fontes utilizadas · 2", expanded=True):
        st.markdown("**Solicitação de acessos corporativos** · Tecnologia · v3")
        st.caption("Atualizado em 12 nov 2026 · Publicado por Ana Lima")
        st.write("O colaborador deve abrir uma solicitação no portal e informar o sistema e o perfil requerido.")
        st.divider()
        st.markdown("**Política de gestão de identidades** · Tecnologia · v2")
        st.caption("Atualizado em 03 out 2026 · Publicado por Marcos Silva")

with tab_documentos:
    st.subheader("Publicar novo FAQ")
    with st.form("novo_faq"):
        titulo = st.text_input("Título")
        area = st.selectbox("Área responsável", ["Tecnologia", "RH", "Financeiro", "Comercial"])
        categoria = st.text_input("Categoria", placeholder="Ex.: Acessos")
        arquivo = st.file_uploader("Versão final em PDF", type=["pdf"])
        texto = st.text_area("Ou escreva o FAQ", placeholder="Pergunta, resposta e orientações finais...")
        st.form_submit_button("Publicar versão final", type="primary")

    st.subheader("Documentos enviados por mim")
    st.dataframe(
        [
            {"Título": "Solicitação de acessos corporativos", "Versão": "v3", "Publicado em": "12/11/2026", "Status": "Publicado"},
            {"Título": "VPN para trabalho remoto", "Versão": "v2", "Publicado em": "28/10/2026", "Status": "Publicado"},
        ],
        use_container_width=True,
        hide_index=True,
    )

with tab_stats:
    col1, col2, col3 = st.columns(3)
    col1.metric("FAQs publicados", "128")
    col2.metric("Áreas participantes", "7")
    col3.metric("Atualizações no mês", "17")
    st.subheader("FAQs por área")
    st.bar_chart({"Tecnologia": 42, "RH": 27, "Financeiro": 20, "Comercial": 18, "Outras": 21})
