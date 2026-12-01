import os
import re
from collections import Counter
from datetime import datetime
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
# Lista controlada evita variações como "TI", "Tecnologia" e "Tecnologia da Informação"
# que fragmentariam filtros e gráficos.
AREAS = ["Tecnologia", "Jurídico", "Financeiro", "Recursos Humanos", "Comercial", "Operações", "Outras"]

st.set_page_config(page_title="Central FAQ", page_icon="📚", layout="wide")
st.markdown("""
<style>
/* Paleta corporativa aplicada sobre os componentes padrão do Streamlit. */
.stApp { background: #F6F8FB; }
[data-testid="stSidebar"] { background: #102A43; }
[data-testid="stSidebar"] * { color: #F8FAFC; }
h1, h2, h3 { color: #102A43; }
.stButton > button[kind="primary"] { background: #1D4ED8; border-color: #1D4ED8; color: #FFFFFF; }
.stButton > button[kind="secondary"] { border-color: #1D4ED8; color: #1D4ED8; }
[data-testid="stSidebar"] .stButton > button {
    background: transparent;
    border-color: #4C9AFF;
    color: #F8FAFC;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: #1D4ED8;
    border-color: #1D4ED8;
    color: #FFFFFF;
}
[data-testid="stMetricValue"] { color: #0F766E; }
[data-baseweb="tab-list"] { gap: 20px; }
button[data-baseweb="tab"] { color: #486581; }
button[data-baseweb="tab"][aria-selected="true"] { color: #1D4ED8; }
</style>
""", unsafe_allow_html=True)


def api(method: str, path: str, **kwargs):
    # Único ponto de comunicação HTTP do frontend com FastAPI. Injeta o JWT
    # automaticamente no header Authorization após o login.
    headers = kwargs.pop("headers", {})
    token = st.session_state.get("token")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        return requests.request(method, f"{API_URL}{path}", headers=headers, timeout=180, **kwargs)
    except requests.RequestException:
        return None


def fetch_faqs(mine: bool = False) -> list[dict]:
    # Reutilizado pela barra lateral, tela do gestor e gráficos de estatísticas.
    response = api("GET", "/faqs", params={"mine": str(mine).lower()} if mine else None)
    return response.json() if response and response.status_code == 200 else []


def error_message(response, fallback: str) -> str:
    """Extrai o detalhe da API sem exibir objetos internos do Streamlit."""
    if response is None:
        return f"{fallback} A API não respondeu."
    try:
        detail = response.json().get("detail")
        if detail:
            return f"{fallback} Detalhe: {detail}"
    except ValueError:
        pass
    return f"{fallback} Status HTTP: {response.status_code}."


def login_screen():
    # Tela exibida somente enquanto não existe token na sessão do Streamlit.
    left, middle, right = st.columns([1, 1.35, 1])
    with middle:
        st.title("📚 Central FAQ")
        st.caption("Base corporativa de conhecimento")
        with st.form("login"):
            email = st.text_input("E-mail")
            password = st.text_input("Senha", type="password")
            submit = st.form_submit_button("Entrar", type="primary", use_container_width=True)
        if submit:
            response = api("POST", "/auth/login", json={"email": email, "password": password})
            if response and response.status_code == 200:
                st.session_state.token = response.json()["access_token"]
                st.rerun()
            else:
                st.error("Não foi possível autenticar. Verifique se a API está disponível.")


if "token" not in st.session_state:
    login_screen()
    st.stop()

me = api("GET", "/auth/me")
# Mesmo que o token exista no navegador, a API confirma se continua válido.
if not me or me.status_code != 200:
    st.session_state.pop("token", None)
    st.rerun()
user = me.json()
is_manager = user["role"] in {"manager", "admin"}
all_faqs = fetch_faqs()
if "pdf_uploader_nonce" not in st.session_state:
    st.session_state.pdf_uploader_nonce = 0

with st.sidebar:
    # Informações persistentes de identidade e estado da base para o usuário.
    st.title("📚 Central FAQ")
    st.caption("Base corporativa de conhecimento")
    st.success("Base disponível")
    st.divider()
    st.markdown(f"**{user['name']}**")
    st.caption(f"{user['role'].title()} · {user['area']}")
    st.divider()
    st.metric("FAQs publicados", len(all_faqs))
    st.metric("Atualizados este mês", sum(faq["updated_at"][:7] == datetime.utcnow().strftime("%Y-%m") for faq in all_faqs))
    st.caption(f"API: {API_URL}")
    if st.button("Sair", use_container_width=True):
        st.session_state.pop("token", None)
        st.rerun()

st.title("Central de FAQs")
st.caption("Consulte respostas com fontes e versões publicadas pelas áreas.")
tabs = st.tabs(["🔎 Consultar", "📄 Meus documentos", "📊 Estatísticas"])

with tabs[0]:
    # A mesma pergunta pode seguir dois caminhos: busca vetorial pura ou RAG completo.
    question = st.text_input("O que você deseja saber?", placeholder="Ex.: Como solicito acesso a um sistema?")
    areas = ["Todas as áreas", *sorted({faq["area"] for faq in all_faqs})]
    categories = ["Todas as categorias", *sorted({faq["category"] for faq in all_faqs})]
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        area = st.selectbox("Área", areas)
    with col2:
        category = st.selectbox("Categoria", categories)
    with col3:
        top_k = st.slider("Fontes", 1, 5, 3)
    ask_col, search_col = st.columns(2)
    with ask_col:
        ask_clicked = st.button("✨ Perguntar ao assistente", type="primary", use_container_width=True)
    with search_col:
        similar_clicked = st.button("📋 Buscar documentos", use_container_width=True)

    if (ask_clicked or similar_clicked) and not question:
        st.warning("Digite uma pergunta para consultar a base.")
    if (ask_clicked or similar_clicked) and question:
        # Perguntar chama /query (inclui LLM); Buscar chama /query/similar (sem LLM).
        is_rag = ask_clicked
        endpoint = "/query" if is_rag else "/query/similar"
        with st.spinner("Consultando a base..."):
            response = api("POST", endpoint, json={
                "query": question,
                "top_k": top_k,
                "area": None if area == "Todas as áreas" else area,
                "category": None if category == "Todas as categorias" else category,
            })
        if not response or response.status_code != 200:
            st.error("Não foi possível concluir a consulta.")
        else:
            result = response.json()
            if is_rag:
                st.subheader("Resposta")
                st.info(result["answer"])
            else:
                st.subheader("Documentos similares")
            sources = result.get("sources", result.get("documents", []))
            with st.expander(f"Fontes utilizadas · {len(sources)}", expanded=True):
                for source in sources:
                    st.markdown(f"**{source['title']}** · {source['area']} · v{source['version']}")
                    st.caption(f"Relevância: {source['score']:.2f}")
                    st.write(source["snippet"])
                    st.divider()
    if not question:
        st.info("Use “Perguntar ao assistente” para receber uma resposta RAG ou “Buscar documentos” para consultar somente a busca semântica.")

with tabs[1]:
    if not is_manager:
        st.info("A área de documentos é destinada a gestores.")
    else:
        st.subheader("Publicar versão final")
        upload_tab, text_tab = st.tabs(["PDF", "Texto"])
        with upload_tab:
            # clear_on_submit e a chave dinâmica impedem que o PDF anterior permaneça selecionado.
            with st.form("upload_pdf", clear_on_submit=True):
                title = st.text_input("Título (opcional: será sugerido pelo nome do arquivo)", key="pdf_title")
                default_area = AREAS.index(user["area"]) if user["area"] in AREAS else 0
                area = st.selectbox("Área responsável", AREAS, index=default_area, key="pdf_area")
                category = st.text_input("Categoria", value="Geral", key="pdf_category")
                tags = st.text_input("Tags separadas por vírgula", key="pdf_tags")
                pdf = st.file_uploader(
                    "Versão final em PDF",
                    type=["pdf"],
                    key=f"pdf_file_{st.session_state.pdf_uploader_nonce}",
                )
                submit_pdf = st.form_submit_button("Publicar PDF", type="primary")
            if submit_pdf and pdf:
                suggested_title = re.sub(r"[_-]+", " ", pdf.name.rsplit(".", 1)[0]).strip().title()
                final_title = title.strip() or suggested_title
                if not area.strip():
                    st.error("Informe a área responsável antes de publicar.")
                    response = None
                else:
                    # Campos e arquivo são enviados no mesmo multipart/form-data.
                    # Isso evita que FastAPI receba um PDF sem seus metadados.
                    response = api(
                        "POST",
                        "/faqs/upload-pdf",
                        files={
                            "file": (pdf.name, pdf.getvalue(), "application/pdf"),
                            "title": (None, final_title),
                            "area": (None, area.strip()),
                            "category": (None, category.strip() or "Geral"),
                            "tags": (None, tags.strip()),
                        },
                    )
                if response and response.status_code == 201:
                    st.success("FAQ publicado e indexado.")
                    st.session_state.pdf_uploader_nonce += 1
                    st.rerun()
                elif response is not None:
                    st.error(error_message(response, "Falha ao publicar o PDF."))
        with text_tab:
            with st.form("publish_text"):
                title = st.text_input("Título", key="text_title")
                default_area = AREAS.index(user["area"]) if user["area"] in AREAS else 0
                area = st.selectbox("Área responsável", AREAS, index=default_area, key="text_area")
                category = st.text_input("Categoria", value="Geral", key="text_category")
                tags = st.text_input("Tags separadas por vírgula", key="text_tags")
                content = st.text_area("Pergunta, resposta e orientações finais", height=220)
                submit_text = st.form_submit_button("Publicar texto", type="primary")
            if submit_text:
                response = api("POST", "/faqs", json={"title": title, "area": area, "category": category, "tags": [tag.strip() for tag in tags.split(",") if tag.strip()], "content": content})
                if response and response.status_code == 201:
                    st.success("FAQ publicado e indexado.")
                    st.rerun()
                else:
                    st.error(error_message(response, "Falha ao publicar o FAQ."))

        st.subheader("Documentos enviados por mim")
        response = api("GET", "/faqs", params={"mine": "true"})
        if response and response.status_code == 200:
            for faq in response.json():
                row, action = st.columns([5, 1])
                with row:
                    st.markdown(f"**{faq['title']}** · {faq['area']} · v{faq['version']}")
                    st.caption(f"{faq['category']} · Atualizado em {faq['updated_at'][:10]}")
                with action:
                    if st.button("Arquivar", key=f"archive_{faq['id']}"):
                        deleted = api("DELETE", f"/faqs/{faq['id']}")
                        if deleted and deleted.status_code == 204:
                            st.rerun()
                        else:
                            st.error(error_message(deleted, "Não foi possível arquivar."))

with tabs[2]:
    # Os gráficos são derivados de FAQs publicados retornados pela API, não de valores fixos.
    faqs = all_faqs
    col1, col2, col3 = st.columns(3)
    col1.metric("FAQs publicados", len(faqs))
    col2.metric("Áreas participantes", len(set(faq["area"] for faq in faqs)))
    col3.metric("Atualizações no mês", sum(faq["updated_at"][:7] == datetime.utcnow().strftime("%Y-%m") for faq in faqs))
    if faqs:
        by_area = Counter(faq["area"] for faq in faqs)
        by_category = Counter(faq["category"] for faq in faqs)
        by_owner = Counter(faq["owner_name"] for faq in faqs)
        by_month = Counter(faq["updated_at"][:7] for faq in faqs)
        chart1, chart2 = st.columns(2)
        with chart1:
            st.subheader("FAQs por área")
            st.bar_chart(dict(by_area))
        with chart2:
            st.subheader("FAQs por categoria")
            st.bar_chart(dict(by_category))
        chart3, chart4 = st.columns(2)
        with chart3:
            st.subheader("Publicações por gestor")
            st.bar_chart(dict(by_owner))
        with chart4:
            st.subheader("Atualizações por mês")
            st.line_chart(dict(sorted(by_month.items())))
    else:
        st.info("Os gráficos serão preenchidos quando os primeiros FAQs forem publicados.")
