import base64
import calendar
import hashlib
import json
import time
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="CaixaViva", page_icon="💰", layout="wide",
                   initial_sidebar_state="expanded")

VERDE, VERMELHO, ROXO = "#0E9F7E", "#E5534B", "#7c3aed"
WHATSAPP = "https://wa.me/5511941563832?text=Quero%20fazer%20upgrade%20do%20meu%20plano"
ARQ_LEMBRETES, ARQ_INAD = "lembretes.json", "inadimplentes.json"


# ══════════════════════════════════════════════════════════════════════════════
#  ARMAZENAMENTO — JSON no GitHub (lembretes e inadimplentes)
#  Streamlit Cloud Secrets:  GITHUB_TOKEN = "ghp_..."   GITHUB_REPO = "usuario/repo"
#  O repositório PRECISA ser privado: os JSONs têm dados financeiros dos clientes.
# ══════════════════════════════════════════════════════════════════════════════
def _hdr(): return {"Authorization": f"token {st.secrets['GITHUB_TOKEN']}",
                    "Accept": "application/vnd.github.v3+json"}
def _url(arq): return f"https://api.github.com/repos/{st.secrets['GITHUB_REPO']}/contents/{arq}"

def _ler(arq):
    r = requests.get(_url(arq), headers=_hdr(), timeout=10)
    if r.status_code == 404: return {}, ""
    r.raise_for_status()
    j = r.json()
    txt = base64.b64decode(j["content"]).decode("utf-8")
    return (json.loads(txt) if txt.strip() else {}), j["sha"]

@st.cache_data(ttl=30, show_spinner=False)
def _ler_cache(arq): return _ler(arq)   # evita chamar a API do GitHub a cada refresh

def _gravar(arq, dados, sha):
    corpo = {"message": "Atualiza dados",
             "content": base64.b64encode(json.dumps(dados, ensure_ascii=False, indent=2).encode()).decode()}
    if sha: corpo["sha"] = sha
    requests.put(_url(arq), headers=_hdr(), json=corpo, timeout=10).raise_for_status()
    _ler_cache.clear()

def itens(arq, usuario):
    try: return _ler_cache(arq)[0].get(usuario, [])
    except Exception: return []

def adicionar(arq, usuario, item):
    try:
        dados, sha = _ler(arq)
        dados.setdefault(usuario, []).append({"id": int(time.time() * 1000), **item})
        _gravar(arq, dados, sha); return True
    except Exception as e:
        st.error(f"Erro ao salvar: {e}"); return False

def remover(arq, usuario, item_id):
    try:
        dados, sha = _ler(arq)
        dados[usuario] = [i for i in dados.get(usuario, []) if i["id"] != item_id]
        _gravar(arq, dados, sha); return True
    except Exception as e:
        st.error(f"Erro ao remover: {e}"); return False

def lembretes_do(usuario):
    return [{**l, "vencimento": date.fromisoformat(l["vencimento"])} for l in itens(ARQ_LEMBRETES, usuario)]


# ══════════════════════════════════════════════════════════════════════════════
#  CLIENTES E PLANOS  —  adicione/edite aqui
# ══════════════════════════════════════════════════════════════════════════════
def _h(s): return hashlib.sha256(s.encode()).hexdigest()

CLIENTES = {
    "JRTS": {
        # ideal: mover a senha/hash para st.secrets em vez de deixar no código
        "senha_hash": _h("JRTS1234"), "nome": "Empresa Demo Empresarial",
        "sheet_url": "https://docs.google.com/spreadsheets/d/1C9nreFqzailyyoilLe1OqJ-21uW5p_8UP6lMSaUn1-s/export?format=csv&gid=0",
        "cor": ROXO, "plano": "empresarial", "meta_mensal": 30000, "alerta_saidas_pct": 60,
        "admin": False,  # True mostra o painel de diagnóstico dos dados
        "filiais": {
            "Matriz": "https://docs.google.com/spreadsheets/d/1C9nreFqzailyyoilLe1OqJ-21uW5p_8UP6lMSaUn1-s/export?format=csv&gid=0",
            "Filial 1": "",   # cole aqui a URL da planilha da filial
        },
    },
}

_PRO = {"fluxo", "top", "barras", "mensal", "tabela", "filtro_avancado", "lembretes", "dre",
        "relatorio_avancado"}
PLANOS = {
    "basico": {"fluxo", "top"},
    "profissional": _PRO,
    "empresarial": _PRO | {"resumo_hoje", "comparativo", "alertas", "dias_positivo", "meta", "pdf",
                           "resumo_semanal", "inadimplencia", "ponto_equilibrio", "filiais", "previsao",
                           "orcamento_categoria"},
}
NOMES_PLANO = {"basico": "Básico", "profissional": "Profissional", "empresarial": "Empresarial"}

def tem(cliente, recurso): return recurso in PLANOS.get(cliente.get("plano", "basico"), set())


# ══════════════════════════════════════════════════════════════════════════════
#  ESTILO E COMPONENTES
# ══════════════════════════════════════════════════════════════════════════════
TINTA, AMBAR, GRADE = "#FFFFFF", "#E8A317", "#303030"
FONTE = dict(family="Albert Sans, system-ui, sans-serif", color=TINTA, size=13)
TONS = {"green": "var(--jade)", "red": "var(--coral)", "blue": "var(--acento)", "slate": "#98A5B1",
        "purple": "var(--acento)", "orange": "var(--ambar)"}

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Albert+Sans:wght@400;500;600;700&family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700;12..96,800&display=swap');
:root{--tinta:#17233B;--papel:#F3F5F4;--sup:#FFFFFF;--linha:#DDE3E6;--mudo:#5C6B7A;--jade:#0E9F7E;--coral:#E5534B;--ambar:#E8A317;--acento:__COR__;
--display:'Bricolage Grotesque','Albert Sans',system-ui,sans-serif;--corpo:'Albert Sans',system-ui,sans-serif}
html,body,.stApp,[class*="css"]{font-family:var(--corpo)}
.stApp{background:var(--papel);color:var(--tinta)}
.stApp p,.stApp label,.stApp li{color:var(--tinta)}
.stApp [data-testid="stCaptionContainer"] p{color:var(--mudo)}
.block-container{padding-top:2.4rem;max-width:1180px}
header[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.stApp :focus-visible{outline:2px solid var(--acento);outline-offset:2px}
.stApp h1,.stApp h2,.stApp h3{font-family:var(--display);color:var(--tinta);letter-spacing:-.02em}
.stApp h3{font-size:1.2rem;font-weight:700;margin-top:1.8rem}

/* barra lateral */
section[data-testid="stSidebar"]{background:var(--sup);border-right:1px solid var(--linha)}
.brand{display:flex;align-items:center;gap:10px;font-family:var(--display);font-weight:800;font-size:1.4rem;letter-spacing:-.02em;color:var(--tinta)}
.brand i{width:14px;height:14px;border-radius:50%;background:var(--acento);box-shadow:0 0 0 5px color-mix(in srgb,var(--acento) 24%,transparent)}
.empresa{margin:18px 0 6px;font-weight:700;font-size:1rem}
.plano{display:inline-block;font-size:.8rem;font-weight:600;padding:2px 11px;border-radius:99px;color:var(--tinta);background:color-mix(in srgb,var(--acento) 16%,white)}

/* abas, botões, campos */
.stTabs [data-baseweb="tab-list"]{gap:4px;border-bottom:1px solid var(--linha)}
.stTabs [data-baseweb="tab"]{height:46px;padding:0 14px;background:transparent}
.stTabs [data-baseweb="tab"] p{font-weight:600;color:var(--mudo)}
.stTabs [aria-selected="true"] p{color:var(--tinta)}
.stTabs [data-baseweb="tab-highlight"]{background:var(--acento);height:3px}
.stTabs [data-baseweb="tab-border"]{display:none}
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:10px;border:1px solid var(--linha);background:var(--sup);font-weight:600;padding:.5rem 1rem}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stFormSubmitButton"]>button:hover{border-color:var(--tinta)}
.stApp [data-testid^="stBaseButton-primary"],.stApp button[kind^="primary"]{background:var(--tinta);border-color:var(--tinta)}
.stApp [data-testid^="stBaseButton-primary"] p,.stApp button[kind^="primary"] p{color:#fff}
.stApp div[data-baseweb="input"]>div,.stApp div[data-baseweb="select"]>div{border-radius:10px;border-color:var(--linha);background:var(--sup)}
.stApp [data-testid="stExpander"] details{background:var(--sup);border:1px solid var(--linha);border-radius:14px}
.stApp [data-testid="stDataFrame"]{border:1px solid var(--linha);border-radius:12px;overflow:hidden}
.stApp [data-testid="stAlert"]{border-radius:12px}

/* hero: a régua do caixa */
.hero{background:var(--sup);border:1px solid var(--linha);border-radius:22px;padding:30px 34px 26px;margin:0 0 16px}
.hero-titulo{font-family:var(--display);font-weight:700;font-size:2.15rem;line-height:1.14;letter-spacing:-.025em;max-width:30ch}
.hero-sub{color:var(--mudo);margin:8px 0 24px}
.regua{display:flex;height:20px;border-radius:7px;overflow:hidden;background:var(--jade)}
.regua-saiu{height:100%;background:var(--coral);animation:crescer .9s cubic-bezier(.2,.7,.2,1)}
@keyframes crescer{from{width:0}}
@media (prefers-reduced-motion:reduce){.regua-saiu{animation:none}}
.regua-leg{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-top:11px;font-size:.94rem}
.pt{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px;vertical-align:1px}
.hero-stats{display:grid;grid-template-columns:repeat(3,1fr);margin-top:26px;padding-top:20px;border-top:1px solid var(--linha)}
.hero-stats .stat+.stat{border-left:1px solid var(--linha);padding-left:26px}
@media (max-width:700px){.hero{padding:22px 20px}.hero-titulo{font-size:1.6rem}.hero-stats{grid-template-columns:1fr;gap:16px}.hero-stats .stat+.stat{border-left:none;padding-left:0}}

/* números, avisos, etiquetas */
.stat-v{font-family:var(--display);font-weight:700;font-size:1.7rem;letter-spacing:-.02em;line-height:1.15;font-variant-numeric:tabular-nums}
.stat-l{font-size:.92rem;color:var(--mudo);margin-top:3px}
.stat-s{font-size:.83rem;color:var(--mudo);margin-top:2px}
.aviso{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:12px 18px;border-radius:12px;border:1px solid;border-left-width:5px;margin:8px 0}
.aviso b{display:block;font-size:1rem}
.aviso small{font-size:.84rem;color:var(--mudo)}
.aviso .valor{font-family:var(--display);font-weight:700;font-size:1.2rem}
.aviso.perigo{border-color:#F3C4C0;border-left-color:var(--coral);background:#FDF1F0}
.aviso.atencao{border-color:#F3DDAF;border-left-color:var(--ambar);background:#FEF7E6}
.aviso.info{border-color:#C9D8EE;border-left-color:#3B6FB6;background:#F1F6FC}
.chip{display:inline-block;padding:2px 11px;border-radius:99px;font-size:.82rem;font-weight:600}
.chip.ok{background:#E3F5EF;color:#0A6F57}.chip.perigo{background:#FDE8E6;color:#A8302A}
.chip.atencao{background:#FDF1D6;color:#8A5A00}.chip.mudo{background:#EDF0F2;color:#5C6B7A}
.lock{border:1.5px dashed var(--linha);border-radius:14px;padding:18px;text-align:center;color:var(--mudo)}
.lock a{color:var(--acento);font-weight:700;text-decoration:none;margin-left:8px}
.item{background:var(--sup);border:1px solid var(--linha);border-radius:12px;padding:12px 16px;margin-bottom:8px}
.item-head{display:flex;justify-content:space-between;font-weight:700}
.item-head span{color:var(--mudo);font-weight:500;font-size:.88rem}
.meta-linha{font-size:1rem}
.barra{height:10px;background:#E5EAED;border-radius:99px;overflow:hidden;margin-top:8px}
.barra i{display:block;height:100%;border-radius:99px}
.barra-txt{text-align:right;font-size:.82rem;color:var(--mudo);margin-top:3px}

/* login */
.stApp .login-art{background:var(--tinta);border-radius:24px;padding:44px 40px;min-height:540px;display:flex;flex-direction:column;justify-content:space-between}
.stApp .login-art .brand,.stApp .login-art h1{color:#fff}
.stApp .login-art h1{font-size:2.4rem;line-height:1.1;font-weight:800;margin:0 0 14px;max-width:16ch}
.stApp .login-art p,.stApp .login-art .regua-leg{color:#C5D0DB}
.stApp .login-art .regua{background:var(--jade);margin-top:22px}
/* Tema escuro: fundo preto e textos brancos */
:root{
  color-scheme:dark !important;
  --tinta:#FFFFFF !important;
  --papel:#000000 !important;
  --sup:#111111 !important;
  --linha:#303030 !important;
  --mudo:#B8B8B8 !important;
  --text-color:#FFFFFF !important;
  --background-color:#000000 !important;
  --secondary-background-color:#111111 !important;
  --primary-color:__COR__ !important;
}
html,body,[data-testid="stAppViewContainer"],.stApp,
[data-testid="stMain"],[data-testid="stMainBlockContainer"],
.block-container{
  background:#000000 !important;
  color:#FFFFFF !important;
}
[data-testid="stSidebar"],[data-testid="stSidebar"] > div{
  background:#080808 !important;
  color:#FFFFFF !important;
  border-color:#303030 !important;
}
.stApp p,.stApp label,.stApp li,.stApp h1,.stApp h2,.stApp h3,
.stApp h4,.stApp h5,.stApp h6,.stApp span,.stApp div,
.stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stWidgetLabel"],
.stApp [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stCaptionContainer"] p,
.stApp [data-testid="stRadio"] label,
.stApp [data-testid="stCheckbox"] label{
  color:#FFFFFF;
}
.stApp [data-testid="stCaptionContainer"] p,.stApp small,
.stApp .stat-l,.stApp .stat-s,.stApp .hero-sub,
.stApp .aviso small,.stApp .item-head span{
  color:#B8B8B8 !important;
}
.stApp [data-testid="stVerticalBlockBorderWrapper"],
.stApp [data-testid="stExpander"] details,
.stApp [data-testid="stPopover"],
.stApp [data-testid="stDataFrame"],
.stApp [data-testid="stTable"],
.stApp .hero,.stApp .item{
  background:#111111 !important;
  color:#FFFFFF !important;
  border-color:#303030 !important;
}
.stApp input,.stApp textarea,.stApp [data-baseweb="select"] input,
.stApp [data-baseweb="input"] > div,.stApp [data-baseweb="select"] > div{
  color:#FFFFFF !important;
  background:#161616 !important;
  border-color:#444444 !important;
  -webkit-text-fill-color:#FFFFFF !important;
}
.stApp [data-baseweb="select"] *,
.stApp [data-baseweb="popover"] *,
.stApp [role="listbox"] *{
  color:#FFFFFF !important;
  background-color:#161616 !important;
}
.stTabs [data-baseweb="tab"] p{color:#B8B8B8 !important}
.stTabs [aria-selected="true"] p{color:#FFFFFF !important}
.stButton>button,.stDownloadButton>button,
[data-testid="stFormSubmitButton"]>button{
  color:#FFFFFF !important;
  background:#1B1B1B !important;
  border-color:#444444 !important;
}
.stApp [data-testid^="stBaseButton-primary"],
.stApp button[kind^="primary"]{
  color:#FFFFFF !important;
  background:__COR__ !important;
  border-color:__COR__ !important;
}
.stApp [data-testid^="stBaseButton-primary"] *,
.stApp button[kind^="primary"] *{color:#FFFFFF !important}
.stApp .login-art{background:#111111 !important}
.stApp .login-art,.stApp .login-art *{color:#FFFFFF !important}
.stApp .login-art p,.stApp .login-art .regua-leg{color:#D0D0D0 !important}
.stApp .chip.ok{color:#0A6F57 !important}
.stApp .chip.perigo{color:#A8302A !important}
.stApp .chip.atencao{color:#8A5A00 !important}
.stApp .chip.mudo{color:#5C6B7A !important}
.stApp .aviso.perigo{background:#2A1110 !important}
.stApp .aviso.atencao{background:#2A210D !important}
.stApp .aviso.info{background:#101D2B !important}
</style>"""

def inject_css(cor="#F2B13D"):
    st.markdown(CSS.replace("__COR__", cor), unsafe_allow_html=True)

def stat_html(cor, rotulo, valor, sub=""):
    tom = TONS.get(cor, "#98A5B1")
    extra = f'<div class="stat-s">{sub}</div>' if sub else ""
    return (f'<div class="stat"><div class="stat-v">{valor}</div>'
            f'<div class="stat-l"><i class="pt" style="background:{tom}"></i>{rotulo}</div>{extra}</div>')

def kpi(col, cor, rotulo, valor, sub=""):
    col.markdown(stat_html(cor, rotulo, valor, sub), unsafe_allow_html=True)

def banner(tom, titulo, texto="", valor=""):
    v = f'<span class="valor">{valor}</span>' if valor else ""
    t = f"<small>{texto}</small>" if texto else ""
    st.markdown(f'<div class="aviso {tom}"><div><b>{titulo}</b>{t}</div>{v}</div>', unsafe_allow_html=True)

def chip(texto, tom="mudo"): return f'<span class="chip {tom}">{texto}</span>'

def bloqueio(nome, plano):
    st.markdown(f'<div class="lock"><b>{nome}</b>: disponível no plano <b>{plano}</b>.'
                f'<a href="{WHATSAPP}" target="_blank">Fazer upgrade</a></div>', unsafe_allow_html=True)

def barra(prog, cor):
    return (f'<div class="barra"><i style="width:{min(prog, 100):.1f}%;background:{cor}"></i></div>'
            f'<div class="barra-txt">{prog:.0f}%</div>')

def estilo(fig, altura=280, **extra):
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=8, b=0), font=FONTE,
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02),
                      hoverlabel=dict(font_family="Albert Sans", bgcolor="#FFFFFF"), **extra)
    fig.update_xaxes(showgrid=False, linecolor=GRADE)
    return fig

def fmt(v): return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
def pct(v, t): return f"{v / t * 100:.1f}%" if t else "—"
def somar(d, tipo): return d.loc[d["tipo"] == tipo, "valor"].sum()
def qtd(d, tipo): return int((d["tipo"] == tipo).sum())
def eixo_reais(**kw): return dict(tickprefix="R$ ", gridcolor=GRADE, zeroline=False, **kw)


# ══════════════════════════════════════════════════════════════════════════════
#  DADOS
# ══════════════════════════════════════════════════════════════════════════════
def _normalizar(df):
    df.columns = df.columns.str.strip()
    col_map = {}
    for c in df.columns:
        cl = c.lower()
        if   "data"  in cl:                 col_map[c] = "data"
        elif "escri" in cl or "desc" in cl or "hist" in cl: col_map[c] = "descricao"
        elif "egori" in cl:                 col_map[c] = "categoria"
        elif "tipo"  in cl:                 col_map[c] = "tipo"
        elif "alor"  in cl:                 col_map[c] = "valor"
    return df.rename(columns=col_map)

def _valor_br(s):
    return pd.to_numeric(s.astype(str).str.replace("R$", "", regex=False).str.replace(".", "", regex=False)
                         .str.replace(",", ".", regex=False).str.strip(), errors="coerce").fillna(0)

@st.cache_data(ttl=15, show_spinner=False)
def load_data(url):
    df = _normalizar(pd.read_csv(url))
    df["data"] = pd.to_datetime(df["data"], dayfirst=True, errors="coerce")
    df["valor"] = _valor_br(df["valor"])
    t = df["tipo"].astype(str).str.strip().str.lower()   # aceita "Saida", "saídas", "entradas"...
    df["tipo"] = np.where(t.str.startswith("entr"), "Entrada", np.where(t.str.startswith("sa"), "Saída", t.str.title()))
    df = df.dropna(subset=["data"])
    df["mes"] = df["data"].dt.to_period("M").astype(str)
    df["dia"] = df["data"].dt.date
    return df

def calcular_periodo(opcao):
    hoje = datetime.today().date()
    if opcao == "Hoje":            return hoje, hoje
    if opcao == "Últimos 7 dias":  return hoje - timedelta(days=7), hoje
    if opcao == "Últimos 30 dias": return hoje - timedelta(days=30), hoje
    if opcao == "Últimos 90 dias": return hoje - timedelta(days=90), hoje
    if opcao == "Este mês":        return hoje.replace(day=1), hoje
    if opcao == "Mês anterior":
        fim = hoje.replace(day=1) - timedelta(days=1)
        return fim.replace(day=1), fim
    return datetime(2000, 1, 1).date(), hoje


# ══════════════════════════════════════════════════════════════════════════════
#  LOGIN E BARRA LATERAL
# ══════════════════════════════════════════════════════════════════════════════
def tela_login():
    esq, dir_ = st.columns([1.15, 1], gap="large")
    with esq:
        st.markdown(
            '<div class="login-art"><div class="brand"><i></i>CaixaViva</div>'
            '<div><h1>Quanto entrou, quanto saiu e quanto sobrou.</h1>'
            '<p>Seu caixa atualizado direto da planilha, sem fórmula e sem relatório manual.</p></div>'
            '<div><div class="regua" role="img" aria-label="Exemplo: 62% das entradas já saíram">'
            '<div class="regua-saiu" style="width:62%"></div></div>'
            '<div class="regua-leg"><span>Saiu 62%</span><span>Sobrou 38%</span></div></div></div>',
            unsafe_allow_html=True)
    with dir_:
        st.write(""); st.write("")
        st.markdown("### Entrar na sua conta")
        with st.form("login"):
            usuario = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            entrou = st.form_submit_button("Entrar", use_container_width=True, type="primary")
        if entrou:
            u = CLIENTES.get(usuario.strip())
            if u and u["senha_hash"] == _h(senha.strip()):
                st.session_state.usuario = usuario.strip(); st.rerun()
            st.error("Usuário ou senha incorretos. Confira e tente de novo.")
        st.caption("Acesso exclusivo para clientes.")

def barra_lateral(cliente):
    with st.sidebar:
        plano = NOMES_PLANO[cliente.get("plano", "basico")]
        st.markdown(f'<div class="brand"><i></i>CaixaViva</div>'
                    f'<div class="empresa">{cliente["nome"]}</div>'
                    f'<span class="plano">Plano {plano}</span>', unsafe_allow_html=True)
        st.divider()
        if tem(cliente, "filtro_avancado"):
            opcoes, idx = ["Hoje", "Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias",
                           "Este mês", "Mês anterior", "Todo o histórico"], 2
        else:
            opcoes, idx = ["Últimos 7 dias", "Últimos 30 dias"], 1
        periodo = st.selectbox("Período", opcoes, index=idx)
        if len(opcoes) == 2: st.caption("Mais períodos no plano Profissional.")
        ini, fim = calcular_periodo(periodo)

        meta, alerta_pct = 0, 60
        if tem(cliente, "meta"):
            with st.expander("Meta e alertas"):
                meta = st.number_input("Faturamento alvo do mês (R$)", min_value=0, step=1000,
                                       value=int(cliente.get("meta_mensal", 0)), key="meta")
                alerta_pct = st.slider("Avisar quando as saídas passarem de (% das entradas)", 10, 95,
                                       int(cliente.get("alerta_saidas_pct", 60)), 5, key="alerta_pct")
        st.divider()
        if st.button("Atualizar dados", use_container_width=True):
            load_data.clear(); _ler_cache.clear(); st.rerun()
        with st.expander("Atualização automática"):
            auto = st.toggle("Ativar", value=True)
            intervalo = st.slider("A cada (seg)", 10, 120, 30) if auto else 30
        if st.button("Sair", use_container_width=True):
            st.session_state.clear(); st.rerun()
        st.caption(f"Atualizado às {datetime.now():%H:%M:%S}")
    return ini, fim, meta, alerta_pct, auto, intervalo


# ══════════════════════════════════════════════════════════════════════════════
#  GRÁFICOS REUTILIZÁVEIS
# ══════════════════════════════════════════════════════════════════════════════
def grafico_diario(d):
    diario = d.groupby(["dia", "tipo"])["valor"].sum().unstack(fill_value=0).reset_index()
    fig = go.Figure()
    for tipo, cor, fill in [("Entrada", VERDE, "rgba(34,197,94,.13)"), ("Saída", VERMELHO, "rgba(239,68,68,.13)")]:
        if tipo not in diario.columns: continue
        fig.add_trace(go.Scatter(x=diario["dia"], y=diario[tipo], name=tipo, line=dict(color=cor, width=2.5),
                                 fill="tozeroy", fillcolor=fill,
                                 hovertemplate=f"<b>{tipo}</b><br>%{{x}}<br>R$ %{{y:,.2f}}<extra></extra>"))
    estilo(fig, 280, yaxis=eixo_reais(), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)

def top_categorias(d, altura=250):
    c1, c2 = st.columns(2)
    for col, tipo, cor in [(c1, "Entrada", VERDE), (c2, "Saída", VERMELHO)]:
        top = d[d["tipo"] == tipo].groupby("categoria")["valor"].sum().sort_values().tail(6).reset_index()
        if top.empty: col.info(f"Sem dados de {tipo.lower()}s.")
        else: col.plotly_chart(barras_h(top, "valor", "categoria", cor, altura, f"{tipo}s"), use_container_width=True)

def barras_h(dados, x, y, cor, altura=240, titulo=None):
    fig = px.bar(dados, x=x, y=y, orientation="h", color_discrete_sequence=[cor],
                 labels={x: "", y: ""}, title=titulo)
    fig.update_traces(text=[fmt(v) for v in dados[x]], textposition="outside")
    fig.update_layout(height=altura, margin=dict(l=0, r=80, t=36 if titulo else 8, b=0), showlegend=False, font=FONTE,
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", xaxis=eixo_reais())
    return fig

def barras_categoria(d, altura=290, key=None):
    comp = d.groupby(["categoria", "tipo"])["valor"].sum().reset_index()
    fig = px.bar(comp, x="categoria", y="valor", color="tipo", barmode="group", text_auto=".2s",
                 color_discrete_map={"Entrada": VERDE, "Saída": VERMELHO}, labels={"valor": "", "categoria": "", "tipo": ""})
    fig.update_traces(textposition="outside", hovertemplate="<b>%{x}</b><br>R$ %{y:,.2f}<extra></extra>")
    estilo(fig, altura, yaxis=eixo_reais())
    st.plotly_chart(fig, use_container_width=True, key=key)

def tabela_lancamentos(d):
    cols = [c for c in ["data", "descricao", "categoria", "tipo", "valor"] if c in d.columns]
    t = d[cols].sort_values("data", ascending=False).copy()
    t["data"] = t["data"].dt.strftime("%d/%m/%Y")
    t["tipo"] = t["tipo"].map(lambda x: "Entrada" if x == "Entrada" else "Saída")
    if "valor" in t.columns: t["valor"] = t["valor"].map(fmt)
    return t.reset_index(drop=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 1 — VISÃO GERAL
# ══════════════════════════════════════════════════════════════════════════════
def aba_visao_geral(cliente, df, df_all):
    st.subheader("Fluxo de caixa diário")
    grafico_diario(df) if tem(cliente, "fluxo") else bloqueio("Fluxo de caixa diário", "Básico")

    st.subheader("Onde mais entra e onde mais sai (top 6 categorias)")
    top_categorias(df) if tem(cliente, "top") else bloqueio("Top categorias", "Básico")

    st.subheader("Resumo mensal")
    if not tem(cliente, "mensal"):
        bloqueio("Resumo mensal", "Profissional"); return
    st.caption("Considera todo o histórico da planilha, independente do período escolhido.")
    piv = df_all.groupby(["mes", "tipo"])["valor"].sum().unstack(fill_value=0).reset_index().sort_values("mes")
    ent, sai = piv.get("Entrada", 0), piv.get("Saída", 0)
    tipos = [t for t in ("Entrada", "Saída") if t in piv.columns]
    longo = piv.melt(id_vars="mes", value_vars=tipos, var_name="tipo", value_name="valor")
    fig = px.bar(longo, x="mes", y="valor", color="tipo", barmode="group",
                 color_discrete_map={"Entrada": VERDE, "Saída": VERMELHO}, labels={"valor": "", "mes": "", "tipo": ""})
    estilo(fig, 300, yaxis=eixo_reais())
    st.plotly_chart(fig, use_container_width=True)
    tab = pd.DataFrame({"Mês": piv["mes"], "Entradas": ent, "Saídas": sai, "Saldo": ent - sai})
    for c in ("Entradas", "Saídas", "Saldo"): tab[c] = tab[c].map(fmt)
    st.dataframe(tab, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 2 — CATEGORIAS E DRE
# ══════════════════════════════════════════════════════════════════════════════
def aba_categorias_dre(cliente, df, ini, fim):
    st.subheader("Entradas vs saídas por categoria")
    if tem(cliente, "barras"): barras_categoria(df)
    else: bloqueio("Entradas vs saídas por categoria", "Profissional")

    st.subheader("DRE simplificado")
    if not tem(cliente, "dre"):
        bloqueio("DRE simplificado", "Profissional"); return
    st.caption(f"Período: {ini.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}")
    receita = somar(df, "Entrada")
    desp = df[df["tipo"] == "Saída"].groupby("categoria")["valor"].sum().sort_values(ascending=False)
    resultado = receita - desp.sum()
    c1, c2, c3 = st.columns(3)
    kpi(c1, "green", "Receita bruta", fmt(receita), "total de entradas")
    kpi(c2, "red", "Total de despesas", fmt(desp.sum()), f"{len(desp)} categorias")
    kpi(c3, "blue" if resultado >= 0 else "red", "Resultado líquido", fmt(resultado),
        f"margem de {resultado / receita * 100:.1f}%" if receita else "—")
    if desp.empty:
        st.info("Nenhuma despesa registrada no período."); return
    tab = desp.reset_index(); tab.columns = ["Categoria", "Valor"]
    tab["% da receita"] = tab["Valor"].map(lambda v: pct(v, receita))
    tab["Valor"] = tab["Valor"].map(fmt)
    st.dataframe(tab, use_container_width=True, hide_index=True)
    st.plotly_chart(barras_h(desp.reset_index(), "valor", "categoria", VERMELHO, max(220, 32 * len(desp))),
                    use_container_width=True)
    st.caption("DRE simplificado: entradas = receita e saídas = despesas, sem separar custo fixo/variável ou impostos.")


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 3 — MÊS ATUAL (Empresarial)
# ══════════════════════════════════════════════════════════════════════════════
def aba_mes_atual(cliente, df_all, meta, alerta_pct, hoje):
    if not tem(cliente, "resumo_hoje"):
        bloqueio("Painel do mês atual", "Empresarial"); return
    ini_mes = hoje.replace(day=1)
    fim_ant = ini_mes - timedelta(days=1)
    entre = lambda a, b: df_all[(df_all["dia"] >= a) & (df_all["dia"] <= b)]
    d_hoje, d_mes, d_ant = entre(hoje, hoje), entre(ini_mes, hoje), entre(fim_ant.replace(day=1), fim_ant)
    ent_m, sai_m = somar(d_mes, "Entrada"), somar(d_mes, "Saída")
    ent_a, sai_a = somar(d_ant, "Entrada"), somar(d_ant, "Saída")
    passados = (hoje - ini_mes).days + 1
    total_dias = calendar.monthrange(hoje.year, hoje.month)[1]

    if tem(cliente, "alertas") and ent_m > 0 and sai_m / ent_m * 100 >= alerta_pct:
        banner("perigo", "Alerta de saídas",
               f"As saídas do mês já são {sai_m / ent_m * 100:.1f}% das entradas (limite: {alerta_pct}%).")

    st.subheader("Hoje")
    ent_h, sai_h = somar(d_hoje, "Entrada"), somar(d_hoje, "Saída")
    c1, c2, c3 = st.columns(3)
    kpi(c1, "green", "Entradas hoje", fmt(ent_h), f"{qtd(d_hoje, 'Entrada')} lançamentos")
    kpi(c2, "red", "Saídas hoje", fmt(sai_h), f"{qtd(d_hoje, 'Saída')} lançamentos")
    kpi(c3, "blue" if ent_h >= sai_h else "red", "Saldo hoje", fmt(ent_h - sai_h),
        "Dia positivo" if ent_h >= sai_h else "Dia negativo")

    if tem(cliente, "meta") and meta > 0:
        st.subheader("Meta de faturamento do mês")
        prog = ent_m / meta * 100
        cor = VERDE if prog >= 100 else AMBAR if prog >= 60 else VERMELHO
        st.markdown(f"<div class='meta-linha'><b>{fmt(ent_m)}</b> de {fmt(meta)}</div>" + barra(prog, cor), unsafe_allow_html=True)
        st.caption("Meta atingida!" if prog >= 100 else f"Faltam {fmt(meta - ent_m)} para a meta")

    if tem(cliente, "dias_positivo"):
        st.subheader("Projeção para o fim do mês")
        st.caption("Estimativa pela média diária do mês até agora.")
        me, ms = ent_m / passados, sai_m / passados
        saldo_p = (me - ms) * total_dias
        c1, c2, c3 = st.columns(3)
        kpi(c1, "orange", "Dias restantes", total_dias - passados, f"de {total_dias} dias no mês")
        kpi(c2, "purple", "Entradas previstas", fmt(me * total_dias), f"média {fmt(me)}/dia")
        kpi(c3, "blue" if saldo_p >= 0 else "red", "Saldo previsto", fmt(saldo_p),
            "Mês positivo" if saldo_p >= 0 else "Risco de fechar negativo")

    if tem(cliente, "comparativo"):
        st.subheader("Este mês vs mês anterior")
        var = lambda a, b: (a - b) / b * 100 if b else 0
        v_e, v_s = var(ent_m, ent_a), var(sai_m, sai_a)
        c1, c2 = st.columns(2)
        kpi(c1, "green" if v_e >= 0 else "red", "Entradas", fmt(ent_m), f"{v_e:+.1f}% | anterior: {fmt(ent_a)}")
        kpi(c2, "red" if v_s >= 0 else "green", "Saídas", fmt(sai_m), f"{v_s:+.1f}% | anterior: {fmt(sai_a)}")

    if tem(cliente, "resumo_semanal"):
        st.subheader("Esta semana")
        ini_sem = hoje - timedelta(days=hoje.weekday())
        d_sem = entre(ini_sem, hoje)
        d_sem_ant = entre(ini_sem - timedelta(days=7), ini_sem - timedelta(days=1))
        ent_s, sai_s, ent_sa = somar(d_sem, "Entrada"), somar(d_sem, "Saída"), somar(d_sem_ant, "Entrada")
        v = (ent_s - ent_sa) / ent_sa * 100 if ent_sa else 0
        c1, c2, c3 = st.columns(3)
        kpi(c1, "green", "Entradas", fmt(ent_s), f"{v:+.1f}% vs semana anterior")
        kpi(c2, "red", "Saídas", fmt(sai_s), f"{qtd(d_sem, 'Saída')} lançamentos")
        kpi(c3, "blue" if ent_s >= sai_s else "red", "Saldo", fmt(ent_s - sai_s),
            "Semana positiva" if ent_s >= sai_s else "Semana negativa")

    if tem(cliente, "ponto_equilibrio"):
        st.subheader("Ponto de equilíbrio do mês")
        cob = min(ent_m / sai_m * 100, 100) if sai_m else 100
        c1, c2, c3 = st.columns(3)
        kpi(c1, "red", "Saídas do mês (a cobrir)", fmt(sai_m))
        kpi(c2, "green", "Entradas do mês", fmt(ent_m),
            "Equilíbrio atingido!" if ent_m >= sai_m else f"Faltam {fmt(sai_m - ent_m)}")
        kpi(c3, "blue" if cob >= 100 else "orange", "Cobertura", f"{cob:.0f}%", "das saídas cobertas")

    if tem(cliente, "orcamento_categoria"):
        st.subheader("Orçamento por categoria (saídas do mês)")
        cats = sorted(d_mes[d_mes["tipo"] == "Saída"]["categoria"].dropna().unique())
        if not cats:
            st.info("Nenhuma categoria de saída no mês para definir orçamento.")
        else:
            with st.expander("Definir orçamento por categoria"):
                st.caption("Os valores valem só durante esta sessão.")
                for cat in cats:
                    st.number_input(f"{cat} (R$)", min_value=0, step=100, key=f"orc_{cat}")
            gasto = d_mes[d_mes["tipo"] == "Saída"].groupby("categoria")["valor"].sum()
            for cat in cats:
                orc, g = st.session_state.get(f"orc_{cat}", 0), gasto.get(cat, 0)
                if orc > 0:
                    p = g / orc * 100
                    cor = VERMELHO if p >= 100 else AMBAR if p >= 80 else VERDE
                    st.markdown(f"<div class='item'><div class='item-head'>{cat}<span>{fmt(g)} de {fmt(orc)}</span></div>"
                                f"{barra(p, cor)}</div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div class='item'><b>{cat}</b> — sem orçamento (gasto atual: {fmt(g)})</div>",
                                unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 4 — ANÁLISES (Empresarial): previsão e filiais
# ══════════════════════════════════════════════════════════════════════════════
def aba_analises(cliente, df, df_all, ini, fim, hoje):
    if not any(tem(cliente, r) for r in ("previsao", "filiais")):
        bloqueio("Análises avançadas (previsão, filiais)", "Empresarial"); return

    if tem(cliente, "previsao"):
        st.subheader("Previsão de caixa — próximos 30 dias")
        if len(df_all) < 7:
            st.info("Precisa de pelo menos 7 lançamentos para gerar a previsão.")
        else:
            janela = max(min(30, (hoje - df_all["dia"].min()).days + 1), 1)
            rec = df_all[df_all["dia"] > hoje - timedelta(days=janela)]
            me, ms = somar(rec, "Entrada") / janela, somar(rec, "Saída") / janela
            saldo30 = (me - ms) * 30
            c1, c2, c3 = st.columns(3)
            kpi(c1, "green", "Entradas por dia (média)", fmt(me), f"últimos {janela} dias")
            kpi(c2, "red", "Saídas por dia (média)", fmt(ms), f"últimos {janela} dias")
            kpi(c3, "blue" if saldo30 >= 0 else "red", "Saldo previsto em 30 dias", fmt(saldo30),
                "Deve sobrar" if saldo30 >= 0 else "Deve faltar")
            st.caption("Estimativa simples: mantém a média recente por mais 30 dias, sem considerar sazonalidade.")

    if tem(cliente, "filiais"):
        st.subheader("Comparativo entre filiais")
        filiais = cliente.get("filiais", {})
        if not filiais:
            st.info("Nenhuma filial cadastrada no campo `filiais` do cliente."); return
        dados, sem_planilha = {}, []
        for nome, url in filiais.items():
            if not (isinstance(url, str) and url.startswith("http")):
                sem_planilha.append(nome); continue
            try:
                f = load_data(url); f = f[(f["dia"] >= ini) & (f["dia"] <= fim)]
                dados[nome] = {"entradas": somar(f, "Entrada"), "saidas": somar(f, "Saída"), "registros": len(f)}
            except Exception:
                sem_planilha.append(nome)
        if sem_planilha: st.caption(f"Sem planilha válida: {', '.join(sem_planilha)}")
        if not dados: return
        for d in dados.values(): d["saldo"] = d["entradas"] - d["saidas"]
        for col, (nome, d) in zip(st.columns(len(dados)), dados.items()):
            kpi(col, "green" if d["saldo"] >= 0 else "red", f"{nome}", fmt(d["saldo"]),
                f"{fmt(d['entradas'])} | {fmt(d['saidas'])}")
        nomes = list(dados)
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Entradas", x=nomes, y=[dados[n]["entradas"] for n in nomes], marker_color=VERDE))
        fig.add_trace(go.Bar(name="Saídas", x=nomes, y=[dados[n]["saidas"] for n in nomes], marker_color=VERMELHO))
        estilo(fig, 300, barmode="group", yaxis=eixo_reais())
        st.plotly_chart(fig, use_container_width=True)
        melhor = max(dados, key=lambda n: dados[n]["saldo"])
        st.success(f"Melhor filial no período: **{melhor}** (saldo {fmt(dados[melhor]['saldo'])})")


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 5 — CONTAS: a pagar (lembretes) e a receber (inadimplência)
# ══════════════════════════════════════════════════════════════════════════════
def aba_contas(cliente, usuario, entradas, hoje):
    st.subheader("A pagar — lembretes")
    if not tem(cliente, "lembretes"):
        bloqueio("Lembretes de pagamentos", "Profissional")
    else:
        with st.expander("Cadastrar novo pagamento futuro"):
            with st.form("novo_pagamento", clear_on_submit=True):
                a, b, c = st.columns(3)
                desc = a.text_input("Descrição", placeholder="Ex: Aluguel, Fornecedor...")
                valor = b.number_input("Valor (R$)", min_value=0.0, step=50.0, format="%.2f")
                venc = c.date_input("Vencimento", min_value=hoje)
                if st.form_submit_button("Salvar lembrete", use_container_width=True, type="primary"):
                    if desc and valor > 0:
                        if adicionar(ARQ_LEMBRETES, usuario, {"descricao": desc, "valor": valor,
                                                              "vencimento": venc.isoformat()}):
                            st.rerun()
                    else:
                        st.warning("Preencha a descrição e o valor.")
        lembretes = lembretes_do(usuario)
        if not lembretes: st.info("Nenhum pagamento cadastrado.")
        for p in sorted(lembretes, key=lambda x: x["vencimento"]):
            dias = (p["vencimento"] - hoje).days
            status = (("Vencido", "mudo") if dias < 0 else ("Vence hoje", "perigo") if dias == 0
                      else (f"{dias} dias", "atencao") if dias <= 3 else (f"{dias} dias", "ok"))
            c1, c2, c3, c4, c5 = st.columns([3, 2, 2, 2, 1])
            c1.write(f"**{p['descricao']}**"); c2.write(p["vencimento"].strftime("%d/%m/%Y"))
            c3.write(fmt(p["valor"])); c4.markdown(chip(*status), unsafe_allow_html=True)
            if c5.button("", key=f"del_l_{p['id']}", help="Remover") and remover(ARQ_LEMBRETES, usuario, p["id"]):
                st.rerun()

    st.subheader("A receber — inadimplência")
    if not tem(cliente, "inadimplencia"):
        bloqueio("Controle de inadimplência", "Empresarial"); return
    inad = itens(ARQ_INAD, usuario)
    total = sum(i["valor"] for i in inad)
    c1, c2 = st.columns(2)
    kpi(c1, "red", "Total em aberto", fmt(total), f"{len(inad)} entradas não recebidas")
    kpi(c2, "slate", "% do faturamento", pct(total, entradas), "em risco no período")
    with st.expander("Adicionar entrada não recebida"):
        with st.form("nova_inad", clear_on_submit=True):
            a, b, c = st.columns(3)
            desc = a.text_input("Cliente/descrição", placeholder="Ex: João Silva")
            valor = b.number_input("Valor (R$)", min_value=0.0, step=50.0, format="%.2f")
            venc = c.date_input("Vencimento")
            if st.form_submit_button("Adicionar", use_container_width=True) and desc and valor > 0:
                if adicionar(ARQ_INAD, usuario, {"desc": desc, "valor": valor, "data": venc.isoformat()}):
                    st.rerun()
    for i in inad:
        c1, c2, c3, c4 = st.columns([3, 2, 2, 1])
        c1.write(f"**{i['desc']}**"); c2.write(date.fromisoformat(i["data"]).strftime("%d/%m/%Y"))
        c3.write(fmt(i["valor"]))
        if c4.button("", key=f"rec_{i['id']}", help="Marcar como recebido") and remover(ARQ_INAD, usuario, i["id"]):
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 6 — LANÇAMENTOS E RELATÓRIOS
# ══════════════════════════════════════════════════════════════════════════════
def _t(s): return str(s).encode("latin-1", "replace").decode("latin-1")   # Helvetica só aceita latin-1

def gerar_pdf(cliente, df, ini, fim):
    from fpdf import FPDF
    pdf = FPDF(); pdf.add_page()
    def linha(txt, bold=False, tam=11, centro=False):
        pdf.set_font("Helvetica", "B" if bold else "", tam)
        pdf.cell(0, 8, _t(txt), new_x="LMARGIN", new_y="NEXT", align="C" if centro else "L")
    ent, sai = somar(df, "Entrada"), somar(df, "Saída")
    linha("Relatório de Caixa", True, 20, True); linha(cliente["nome"], centro=True)
    linha(f"Período: {ini.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}", centro=True); pdf.ln(6)
    linha("Resumo financeiro", True, 13)
    for txt in (f"Total de entradas: {fmt(ent)}", f"Total de saídas: {fmt(sai)}",
                f"Saldo do período: {fmt(ent - sai)}", f"Registros: {len(df)}"): linha(txt)
    for tipo, titulo in (("Entrada", "Entradas por categoria"), ("Saída", "Saídas por categoria")):
        pdf.ln(4); linha(titulo, True, 13)
        for cat, val in df[df["tipo"] == tipo].groupby("categoria")["valor"].sum().items():
            linha(f"  {cat}: {fmt(val)}")
    return bytes(pdf.output())

def aba_lancamentos_relatorios(cliente, df, ini, fim):
    if not (tem(cliente, "tabela") or tem(cliente, "relatorio_avancado") or tem(cliente, "pdf")):
        bloqueio("Lançamentos e relatórios", "Profissional"); return

    if tem(cliente, "tabela"):
        st.subheader("Lançamentos")
        c1, c2 = st.columns([1, 2])
        tipo = c1.radio("Tipo", ["Todos", "Entrada", "Saída"], horizontal=True)
        busca = c2.text_input("Buscar", placeholder="descrição ou categoria")
        t = df if tipo == "Todos" else df[df["tipo"] == tipo]
        if busca:
            mask = pd.Series(False, index=t.index)
            for c in ("descricao", "categoria"):
                if c in t.columns: mask |= t[c].astype(str).str.contains(busca, case=False, na=False)
            t = t[mask]
        mostrar_todos = st.checkbox(f"Mostrar todos os {len(t)} registros (padrão: 15 mais recentes)")
        st.dataframe(tabela_lancamentos(t if mostrar_todos else t.sort_values("data", ascending=False).head(15)),
                     use_container_width=True, height=380)

    if tem(cliente, "relatorio_avancado"):
        st.subheader("Relatório filtrado por categoria")
        cats = sorted(df["categoria"].dropna().unique().tolist())
        tipos = [t for t in ["Entrada", "Saída"] if t in df["tipo"].unique()]
        c1, c2 = st.columns(2)
        cats_sel = c1.multiselect("Categorias", cats, default=cats, key="rel_cats")
        tipos_sel = c2.multiselect("Tipo", tipos, default=tipos, key="rel_tipos")
        d = df[df["categoria"].isin(cats_sel) & df["tipo"].isin(tipos_sel)]
        if d.empty:
            st.info("Selecione ao menos uma categoria e um tipo.")
        else:
            e, s = somar(d, "Entrada"), somar(d, "Saída")
            c1, c2, c3 = st.columns(3)
            kpi(c1, "green", "Entradas filtradas", fmt(e)); kpi(c2, "red", "Saídas filtradas", fmt(s))
            kpi(c3, "blue", "Saldo filtrado", fmt(e - s))
            barras_categoria(d, key="chart_rel")
            st.download_button("Baixar relatório filtrado (CSV)", use_container_width=True,
                               data=tabela_lancamentos(d).to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"relatorio_filtrado_{datetime.now():%Y%m%d}.csv", mime="text/csv",
                               key="dl_rel")

    st.subheader("Relatório em PDF")
    if not tem(cliente, "pdf"):
        bloqueio("Exportar relatório em PDF", "Empresarial"); return
    if st.button("Gerar relatório em PDF", use_container_width=True, type="primary"):
        try: st.session_state["pdf_bytes"] = gerar_pdf(cliente, df, ini, fim)
        except ImportError: st.info("Para ativar o PDF, adicione `fpdf2` no `requirements.txt`.")
    if "pdf_bytes" in st.session_state:   # guardado na sessão para o botão de baixar não sumir no rerun
        st.download_button("Baixar PDF", data=st.session_state["pdf_bytes"], use_container_width=True,
                           file_name=f"relatorio_{datetime.now():%Y%m%d}.pdf", mime="application/pdf")


def hero(cliente, df, ini, fim):
    """Resumo em linguagem simples + régua do caixa: quanto do que entrou já saiu."""
    ent, sai = somar(df, "Entrada"), somar(df, "Saída")
    saldo = ent - sai
    de = max(ini, df["dia"].min())
    usado = 100.0 if (ent <= 0 and sai > 0) else min(sai / ent * 100, 100) if ent > 0 else 0.0
    ponto_c, ponto_j = '<i class="pt" style="background:var(--coral)"></i>', '<i class="pt" style="background:var(--jade)"></i>'
    if saldo >= 0:
        titulo = f"Seu caixa está no azul: sobraram {fmt(saldo)} no período."
        resto = f" ({pct(sai, ent)} do que entrou)" if ent > 0 else ""
        leg_esq = f"<span>{ponto_c}Já saiu <b>{fmt(sai)}</b>{resto}</span>"
        leg_dir = f"<span>{ponto_j}Sobra <b>{fmt(saldo)}</b></span>"
    else:
        titulo = f"Seu caixa está no vermelho: faltaram {fmt(-saldo)} no período."
        leg_esq = f"<span>{ponto_c}Saiu <b>{fmt(sai)}</b>, mais do que os <b>{fmt(ent)}</b> que entraram</span>"
        leg_dir = ""
    aria = f"Das entradas, {usado:.0f}% já saíram"
    stats = (stat_html("green", "Entradas", fmt(ent), f"{qtd(df, 'Entrada')} lançamentos")
             + stat_html("red", "Saídas", fmt(sai), f"{qtd(df, 'Saída')} lançamentos")
             + stat_html("blue" if saldo >= 0 else "red", "Saldo", fmt(saldo), "entradas menos saídas"))
    st.markdown(
        f'<div class="hero"><div class="hero-titulo">{titulo}</div>'
        f'<div class="hero-sub">{cliente["nome"]}, de {de:%d/%m/%Y} a {fim:%d/%m/%Y}.</div>'
        f'<div class="regua" role="img" aria-label="{aria}"><div class="regua-saiu" style="width:{usado:.1f}%"></div></div>'
        f'<div class="regua-leg">{leg_esq}{leg_dir}</div><div class="hero-stats">{stats}</div></div>',
        unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  PÁGINA PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════
def dashboard(cliente, usuario, ini, fim, meta, alerta_pct):
    hoje = datetime.today().date()   # "hoje" real; o fim do período escolhido é `fim`
    try:
        df_all = load_data(cliente["sheet_url"])
    except Exception as e:
        st.error("Não foi possível carregar a planilha. Confira se ela está com acesso público.")
        st.code(str(e)); return

    if cliente.get("admin"):
        with st.expander("Diagnóstico dos dados (admin)"):
            st.write(f"Linhas: `{len(df_all)}` | Colunas: `{list(df_all.columns)}` | "
                     f"Tipos: `{df_all['tipo'].unique().tolist()}`")
            st.dataframe(df_all.head(5))

    df = df_all[(df_all["dia"] >= ini) & (df_all["dia"] <= fim)].copy()
    if df.empty:
        st.warning("Nenhum lançamento neste período. Escolha outro período ou adicione dados na planilha."); return

    hero(cliente, df, ini, fim)

    if tem(cliente, "lembretes"):   # vencimentos próximos aparecem logo abaixo do resumo
        for p in lembretes_do(usuario):
            dias = (p["vencimento"] - hoje).days
            if 0 <= dias <= 3:
                titulo, tom = (("Vence hoje", "perigo") if dias == 0 else ("Vence amanhã", "atencao") if dias == 1
                               else (f"Vence em {dias} dias", "info"))
                banner(tom, p["descricao"], titulo, fmt(p["valor"]))
    st.write("")
    ent = somar(df, "Entrada")

    abas = st.tabs(["Visão geral", "Categorias e DRE", "Mês atual", "Análises",
                    "Contas", "Lançamentos e relatórios"])
    with abas[0]: aba_visao_geral(cliente, df, df_all)
    with abas[1]: aba_categorias_dre(cliente, df, ini, fim)
    with abas[2]: aba_mes_atual(cliente, df_all, meta, alerta_pct, hoje)
    with abas[3]: aba_analises(cliente, df, df_all, ini, fim, hoje)
    with abas[4]: aba_contas(cliente, usuario, ent, hoje)
    with abas[5]: aba_lancamentos_relatorios(cliente, df, ini, fim)


inject_css()
if not st.session_state.get("usuario"):
    tela_login()
    st.stop()

usuario = st.session_state.usuario
cliente = CLIENTES[usuario]
inject_css(cliente["cor"])
ini, fim, meta, alerta_pct, auto, intervalo = barra_lateral(cliente)

# Fragment: o auto-refresh atualiza só esta parte, preservando a aba aberta e a barra lateral
@st.fragment(run_every=intervalo if auto else None)
def render_dashboard():
    dashboard(cliente, usuario, ini, fim, meta, alerta_pct)

render_dashboard()
