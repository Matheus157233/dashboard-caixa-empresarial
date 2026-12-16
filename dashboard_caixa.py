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
from plotly.subplots import make_subplots

st.set_page_config(page_title="CaixaViva", page_icon="💰", layout="wide",
                   initial_sidebar_state="expanded")

VERDE, VERMELHO, ROXO = "#22c55e", "#ef4444", "#7c3aed"
WHATSAPP = "https://wa.me/5511941563832?text=Quero%20fazer%20upgrade%20do%20meu%20plano"
ARQ_LEMBRETES, ARQ_ANEXOS, ARQ_INAD = "lembretes.json", "anexos.json", "inadimplentes.json"


# ══════════════════════════════════════════════════════════════════════════════
#  ARMAZENAMENTO — JSON no GitHub (lembretes, anexos, inadimplentes)
#  Streamlit Cloud → Secrets:  GITHUB_TOKEN = "ghp_..."   GITHUB_REPO = "usuario/repo"
#  ⚠️ O repositório PRECISA ser privado: os JSONs têm dados financeiros dos clientes.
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
        # ⚠️ ideal: mover a senha/hash para st.secrets em vez de deixar no código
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

_PRO = {"fluxo", "pizza", "barras", "mensal", "top", "tabela", "filtro_avancado", "lembretes", "dre",
        "importar_extrato", "relatorio_avancado", "anexos"}
PLANOS = {
    "basico": {"fluxo", "pizza"},
    "profissional": _PRO,
    "empresarial": _PRO | {"resumo_hoje", "comparativo", "alertas", "tendencia", "dias_positivo", "meta",
                           "pdf", "ticket_medio", "resumo_semanal", "inadimplencia", "ponto_equilibrio",
                           "filiais", "previsao", "orcamento_categoria"},
}
NOMES_PLANO = {"basico": "⚡ Básico", "profissional": "🚀 Profissional", "empresarial": "💎 Empresarial"}

def tem(cliente, recurso): return recurso in PLANOS.get(cliente.get("plano", "basico"), set())


# ══════════════════════════════════════════════════════════════════════════════
#  ESTILO E COMPONENTES
# ══════════════════════════════════════════════════════════════════════════════
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif}
.kpi{border-radius:16px;padding:20px 22px;color:#fff;box-shadow:0 4px 20px rgba(0,0,0,.10)}
.kpi.green{background:linear-gradient(135deg,#15803d,#22c55e)}
.kpi.red{background:linear-gradient(135deg,#991b1b,#ef4444)}
.kpi.blue{background:linear-gradient(135deg,#1e40af,__COR__)}
.kpi.slate{background:linear-gradient(135deg,#334155,#64748b)}
.kpi.purple{background:linear-gradient(135deg,#4a1580,#7c3aed)}
.kpi.orange{background:linear-gradient(135deg,#92400e,#f59e0b)}
.kpi-label{font-size:11px;font-weight:700;opacity:.8;letter-spacing:1px;text-transform:uppercase}
.kpi-value{font-size:26px;font-weight:700;margin-top:6px;line-height:1.1}
.kpi-sub{font-size:12px;opacity:.75;margin-top:5px}
.banner{color:#fff;border-radius:12px;padding:14px 20px;margin:6px 0;display:flex;justify-content:space-between;align-items:center}
.banner small{font-size:11px;font-weight:700;opacity:.85;text-transform:uppercase}
.banner b{display:block;font-size:16px;margin-top:2px}
.banner span{font-size:20px;font-weight:800}
.lock{background:#f8fafc;border:2px dashed #e2e8f0;border-radius:12px;padding:18px;text-align:center;color:#475569}
.lock a{color:#16a34a;font-weight:700;text-decoration:none;margin-left:8px}
.item{background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:12px 16px;margin-bottom:8px;color:#0f172a}
.item a{color:__COR__;font-weight:600;text-decoration:none;font-size:12px}
.item-head{display:flex;justify-content:space-between;font-size:13px;font-weight:700}
.item-head span{color:#64748b;font-weight:600;font-size:12px}
.meta-bar-bg{background:#e2e8f0;border-radius:99px;height:18px;margin-top:8px;overflow:hidden}
.meta-bar-fill{height:18px;border-radius:99px;display:flex;align-items:center;justify-content:flex-end;padding-right:8px;font-size:11px;font-weight:700;color:#fff}
</style>"""

def inject_css(cor="#2563eb"):
    st.markdown(CSS.replace("__COR__", cor), unsafe_allow_html=True)

def kpi(col, cor, rotulo, valor, sub=""):
    col.markdown(f'<div class="kpi {cor}"><div class="kpi-label">{rotulo}</div>'
                 f'<div class="kpi-value">{valor}</div><div class="kpi-sub">{sub}</div></div>',
                 unsafe_allow_html=True)

def banner(cor, titulo, texto, valor=""):
    st.markdown(f'<div class="banner" style="background:{cor}"><div><small>{titulo}</small>'
                f'<b>{texto}</b></div><span>{valor}</span></div>', unsafe_allow_html=True)

def bloqueio(nome, plano):
    st.markdown(f'<div class="lock">🔒 <b>{nome}</b> — disponível no plano <b>{plano}</b>'
                f'<a href="{WHATSAPP}" target="_blank">⬆️ Fazer upgrade</a></div>', unsafe_allow_html=True)

def barra(prog, cor):
    return (f'<div class="meta-bar-bg"><div class="meta-bar-fill" '
            f'style="width:{min(prog, 100):.1f}%;background:{cor}">{prog:.0f}%</div></div>')

def estilo(fig, altura=280, **extra):
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=8, b=0),
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02), **extra)
    return fig

def fmt(v): return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
def pct(v, t): return f"{v / t * 100:.1f}%" if t else "—"
def somar(d, tipo): return d.loc[d["tipo"] == tipo, "valor"].sum()
def qtd(d, tipo): return int((d["tipo"] == tipo).sum())
def eixo_reais(**kw): return dict(tickprefix="R$ ", gridcolor="#f1f5f9", **kw)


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
    _, col, _ = st.columns([1, 1.2, 1])
    with col:
        st.markdown("<div style='text-align:center;margin-top:60px'><div style='font-size:40px'>💰</div>"
                    "<h2 style='margin:0'>CaixaViva</h2>"
                    "<p style='color:#64748b'>Dashboard financeiro em tempo real</p></div>", unsafe_allow_html=True)
        with st.form("login"):
            usuario = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            entrou = st.form_submit_button("Entrar →", use_container_width=True, type="primary")
        if entrou:
            u = CLIENTES.get(usuario.strip())
            if u and u["senha_hash"] == _h(senha.strip()):
                st.session_state.usuario = usuario.strip(); st.rerun()
            st.error("Usuário ou senha incorretos.")
        st.caption("Acesso exclusivo para clientes")

def barra_lateral(cliente):
    with st.sidebar:
        st.markdown(f"### 👤 {cliente['nome']}")
        st.caption(f"Plano {NOMES_PLANO[cliente.get('plano', 'basico')]}")
        st.divider()
        if tem(cliente, "filtro_avancado"):
            opcoes, idx = ["Hoje", "Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias",
                           "Este mês", "Mês anterior", "Todo o histórico"], 2
        else:
            opcoes, idx = ["Últimos 7 dias", "Últimos 30 dias"], 1
        periodo = st.selectbox("📅 Período", opcoes, index=idx)
        if len(opcoes) == 2: st.caption("🔒 Mais períodos no plano Profissional")
        ini, fim = calcular_periodo(periodo)

        meta, alerta_pct = 0, 60
        if tem(cliente, "meta"):
            with st.expander("🎯 Meta e alertas"):
                meta = st.number_input("Faturamento alvo do mês (R$)", min_value=0, step=1000,
                                       value=int(cliente.get("meta_mensal", 0)), key="meta")
                alerta_pct = st.slider("Alertar se saídas passarem de (% das entradas)", 10, 95,
                                       int(cliente.get("alerta_saidas_pct", 60)), 5, key="alerta_pct")
        st.divider()
        if st.button("↺ Atualizar dados", use_container_width=True):
            load_data.clear(); _ler_cache.clear(); st.rerun()
        with st.expander("🔄 Atualização automática"):
            auto = st.toggle("Ativar", value=True)
            intervalo = st.slider("A cada (seg)", 10, 120, 30) if auto else 30
        if st.button("🚪 Sair", use_container_width=True):
            st.session_state.clear(); st.rerun()
        st.caption(f"🕐 {datetime.now().strftime('%H:%M:%S')}")
    return ini, fim, meta, alerta_pct, auto, intervalo


# ══════════════════════════════════════════════════════════════════════════════
#  GRÁFICOS REUTILIZÁVEIS
# ══════════════════════════════════════════════════════════════════════════════
def grafico_diario(d, tendencia=False):
    diario = d.groupby(["dia", "tipo"])["valor"].sum().unstack(fill_value=0).reset_index()
    fig = go.Figure()
    for tipo, cor, fill in [("Entrada", VERDE, "rgba(34,197,94,.13)"), ("Saída", VERMELHO, "rgba(239,68,68,.13)")]:
        if tipo not in diario.columns: continue
        fig.add_trace(go.Scatter(x=diario["dia"], y=diario[tipo], name=tipo, line=dict(color=cor, width=2.5),
                                 fill="tozeroy", fillcolor=fill,
                                 hovertemplate=f"<b>{tipo}</b><br>%{{x}}<br>R$ %{{y:,.2f}}<extra></extra>"))
        if tendencia:
            x = np.arange(len(diario))
            fig.add_trace(go.Scatter(x=diario["dia"], y=np.poly1d(np.polyfit(x, diario[tipo].values, 1))(x),
                                     name=f"Tendência de {tipo.lower()}s", line=dict(color=cor, width=1.5, dash="dot")))
    estilo(fig, 280, yaxis=eixo_reais(), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)

def pizza(d, tipo, cores, col):
    dados = d[d["tipo"] == tipo].groupby("categoria")["valor"].sum().reset_index()
    if dados.empty:
        col.info(f"Sem registros de {tipo.lower()}s."); return
    fig = px.pie(dados, values="valor", names="categoria", hole=0.44, color_discrete_sequence=cores,
                 title=f"{'📈' if tipo == 'Entrada' else '📉'} {tipo}s por categoria")
    fig.update_traces(textposition="inside", textinfo="percent+label",
                      hovertemplate="<b>%{label}</b><br>R$ %{value:,.2f}<br>%{percent}<extra></extra>")
    fig.update_layout(height=320, margin=dict(l=0, r=0, t=36, b=0), showlegend=False, paper_bgcolor="rgba(0,0,0,0)")
    col.plotly_chart(fig, use_container_width=True)

def barras_h(dados, x, y, cor, altura=240, titulo=None):
    fig = px.bar(dados, x=x, y=y, orientation="h", color_discrete_sequence=[cor],
                 labels={x: "", y: ""}, title=titulo)
    fig.update_traces(text=[fmt(v) for v in dados[x]], textposition="outside")
    fig.update_layout(height=altura, margin=dict(l=0, r=80, t=36 if titulo else 8, b=0), showlegend=False,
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
    t["tipo"] = t["tipo"].map(lambda x: "✅ Entrada" if x == "Entrada" else "🔴 Saída")
    if "valor" in t.columns: t["valor"] = t["valor"].map(fmt)
    return t.reset_index(drop=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 1 — VISÃO GERAL
# ══════════════════════════════════════════════════════════════════════════════
def aba_visao_geral(cliente, df, df_all):
    st.subheader("Fluxo de caixa diário")
    grafico_diario(df) if tem(cliente, "fluxo") else bloqueio("Fluxo de caixa diário", "Básico")

    st.subheader("Para onde vai o dinheiro")
    if tem(cliente, "pizza"):
        c1, c2 = st.columns(2)
        pizza(df, "Entrada", px.colors.sequential.Greens_r, c1)
        pizza(df, "Saída", px.colors.sequential.Reds_r, c2)
    else:
        bloqueio("Composição por categoria", "Básico")

    st.subheader("Resumo mensal e saldo")
    if not tem(cliente, "mensal"):
        bloqueio("Resumo mensal", "Profissional"); return
    st.caption("Considera todo o histórico da planilha, independente do período escolhido.")
    piv = df_all.groupby(["mes", "tipo"])["valor"].sum().unstack(fill_value=0).reset_index().sort_values("mes")
    piv["Saldo"] = piv.get("Entrada", 0) - piv.get("Saída", 0)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for tipo, cor in [("Entrada", VERDE), ("Saída", VERMELHO)]:
        if tipo in piv.columns:
            fig.add_trace(go.Bar(x=piv["mes"], y=piv[tipo], name=tipo, marker_color=cor, opacity=.85), secondary_y=False)
    fig.add_trace(go.Scatter(x=piv["mes"], y=piv["Saldo"], name="Saldo", mode="lines+markers+text",
                             line=dict(color=cliente["cor"], width=3, dash="dot"),
                             text=[fmt(v) for v in piv["Saldo"]], textposition="top center",
                             textfont=dict(size=10, color=cliente["cor"])), secondary_y=True)
    estilo(fig, 320, barmode="group")
    fig.update_yaxes(tickprefix="R$ ", gridcolor="#f1f5f9", secondary_y=False)
    fig.update_yaxes(tickprefix="R$ ", showgrid=False, secondary_y=True)
    st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 2 — CATEGORIAS E DRE
# ══════════════════════════════════════════════════════════════════════════════
def aba_categorias_dre(cliente, df, ini, fim):
    if tem(cliente, "barras"):
        st.subheader("Entradas vs saídas por categoria")
        barras_categoria(df)
    if tem(cliente, "top"):
        st.subheader("Top 6 categorias")
        c1, c2 = st.columns(2)
        for col, tipo, cor in [(c1, "Entrada", VERDE), (c2, "Saída", VERMELHO)]:
            top = df[df["tipo"] == tipo].groupby("categoria")["valor"].sum().sort_values().tail(6).reset_index()
            if top.empty: col.info(f"Sem dados de {tipo.lower()}s.")
            else: col.plotly_chart(barras_h(top, "valor", "categoria", cor, 250, f"{tipo}s"), use_container_width=True)
    if not (tem(cliente, "barras") or tem(cliente, "top")):
        bloqueio("Análise por categoria", "Profissional")

    st.subheader("DRE simplificado")
    if not tem(cliente, "dre"):
        bloqueio("DRE simplificado", "Profissional"); return
    st.caption(f"Período: {ini.strftime('%d/%m/%Y')} → {fim.strftime('%d/%m/%Y')}")
    receita = somar(df, "Entrada")
    desp = df[df["tipo"] == "Saída"].groupby("categoria")["valor"].sum().sort_values(ascending=False)
    resultado = receita - desp.sum()
    c1, c2, c3 = st.columns(3)
    kpi(c1, "green", "💰 Receita bruta", fmt(receita), "total de entradas")
    kpi(c2, "red", "📉 Total de despesas", fmt(desp.sum()), f"{len(desp)} categorias")
    kpi(c3, "blue" if resultado >= 0 else "red", "📊 Resultado líquido", fmt(resultado),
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
        banner("linear-gradient(135deg,#7f1d1d,#ef4444)", "⚠️ Alerta de saídas",
               f"As saídas do mês já são {sai_m / ent_m * 100:.1f}% das entradas (limite: {alerta_pct}%).")

    st.subheader("Hoje")
    ent_h, sai_h = somar(d_hoje, "Entrada"), somar(d_hoje, "Saída")
    c1, c2, c3 = st.columns(3)
    kpi(c1, "green", "📈 Entradas hoje", fmt(ent_h), f"{qtd(d_hoje, 'Entrada')} lançamentos")
    kpi(c2, "red", "📉 Saídas hoje", fmt(sai_h), f"{qtd(d_hoje, 'Saída')} lançamentos")
    kpi(c3, "blue" if ent_h >= sai_h else "red", "💼 Saldo hoje", fmt(ent_h - sai_h),
        "✅ Dia positivo" if ent_h >= sai_h else "⚠️ Dia negativo")

    if tem(cliente, "meta") and meta > 0:
        st.subheader("Meta de faturamento do mês")
        prog = ent_m / meta * 100
        cor = VERDE if prog >= 100 else "#f59e0b" if prog >= 60 else VERMELHO
        st.markdown(f"**{fmt(ent_m)}** de {fmt(meta)}" + barra(prog, cor), unsafe_allow_html=True)
        st.caption("✅ Meta atingida!" if prog >= 100 else f"Faltam {fmt(meta - ent_m)} para a meta")

    if tem(cliente, "dias_positivo"):
        st.subheader("Projeção para o fim do mês")
        st.caption("Estimativa pela média diária do mês até agora.")
        me, ms = ent_m / passados, sai_m / passados
        saldo_p = (me - ms) * total_dias
        c1, c2, c3 = st.columns(3)
        kpi(c1, "orange", "📆 Dias restantes", total_dias - passados, f"de {total_dias} dias no mês")
        kpi(c2, "purple", "📈 Entradas previstas", fmt(me * total_dias), f"média {fmt(me)}/dia")
        kpi(c3, "blue" if saldo_p >= 0 else "red", "💼 Saldo previsto", fmt(saldo_p),
            "✅ Mês positivo" if saldo_p >= 0 else "⚠️ Risco de fechar negativo")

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
        kpi(c1, "green", "📈 Entradas", fmt(ent_s), f"{v:+.1f}% vs semana anterior")
        kpi(c2, "red", "📉 Saídas", fmt(sai_s), f"{qtd(d_sem, 'Saída')} lançamentos")
        kpi(c3, "blue" if ent_s >= sai_s else "red", "💼 Saldo", fmt(ent_s - sai_s),
            "✅ Semana positiva" if ent_s >= sai_s else "⚠️ Semana negativa")

    if tem(cliente, "ponto_equilibrio"):
        st.subheader("Ponto de equilíbrio do mês")
        cob = min(ent_m / sai_m * 100, 100) if sai_m else 100
        c1, c2, c3 = st.columns(3)
        kpi(c1, "red", "📉 Saídas do mês (a cobrir)", fmt(sai_m))
        kpi(c2, "green", "📈 Entradas do mês", fmt(ent_m),
            "✅ Equilíbrio atingido!" if ent_m >= sai_m else f"Faltam {fmt(sai_m - ent_m)}")
        kpi(c3, "blue" if cob >= 100 else "orange", "📊 Cobertura", f"{cob:.0f}%", "das saídas cobertas")

    if tem(cliente, "orcamento_categoria"):
        st.subheader("Orçamento por categoria (saídas do mês)")
        cats = sorted(d_mes[d_mes["tipo"] == "Saída"]["categoria"].dropna().unique())
        if not cats:
            st.info("Nenhuma categoria de saída no mês para definir orçamento.")
        else:
            with st.expander("⚙️ Definir orçamento por categoria"):
                st.caption("Os valores valem só durante esta sessão.")
                for cat in cats:
                    st.number_input(f"{cat} (R$)", min_value=0, step=100, key=f"orc_{cat}")
            gasto = d_mes[d_mes["tipo"] == "Saída"].groupby("categoria")["valor"].sum()
            for cat in cats:
                orc, g = st.session_state.get(f"orc_{cat}", 0), gasto.get(cat, 0)
                if orc > 0:
                    p = g / orc * 100
                    cor = VERMELHO if p >= 100 else "#f59e0b" if p >= 80 else VERDE
                    st.markdown(f"<div class='item'><div class='item-head'>{cat}<span>{fmt(g)} de {fmt(orc)}</span></div>"
                                f"{barra(p, cor)}</div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div class='item'>💤 <b>{cat}</b> — sem orçamento (gasto atual: {fmt(g)})</div>",
                                unsafe_allow_html=True)

    if tem(cliente, "tendencia"):
        st.subheader("Tendência do mês")
        if d_mes["dia"].nunique() >= 3: grafico_diario(d_mes, tendencia=True)
        else: st.info("Precisa de pelo menos 3 dias com lançamentos no mês.")


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 4 — ANÁLISES (Empresarial): ticket médio, previsão, filiais
# ══════════════════════════════════════════════════════════════════════════════
def aba_analises(cliente, df, df_all, ini, fim, hoje):
    if not any(tem(cliente, r) for r in ("ticket_medio", "previsao", "filiais")):
        bloqueio("Análises avançadas (ticket médio, previsão, filiais)", "Empresarial"); return

    if tem(cliente, "ticket_medio"):
        st.subheader("Ticket médio por dia")
        t = df[df["tipo"] == "Entrada"].groupby("dia").agg(total=("valor", "sum"), qtd=("valor", "count")).reset_index()
        if t.empty: st.info("Sem entradas no período.")
        else:
            t["ticket"] = t["total"] / t["qtd"]
            fig = go.Figure()
            fig.add_trace(go.Bar(x=t["dia"], y=t["total"], name="Total de entradas", marker_color=VERDE, opacity=.6))
            fig.add_trace(go.Scatter(x=t["dia"], y=t["ticket"], name="Ticket médio", mode="lines+markers", yaxis="y2",
                                     line=dict(color="#f59e0b", width=2.5),
                                     hovertemplate="<b>Ticket médio</b><br>%{x}<br>R$ %{y:,.2f}<extra></extra>"))
            estilo(fig, 280, yaxis=eixo_reais(), yaxis2=dict(tickprefix="R$ ", overlaying="y", side="right", showgrid=False))
            st.plotly_chart(fig, use_container_width=True)
            st.caption(f"Ticket médio do período: **{fmt(t['ticket'].mean())}**")

    if tem(cliente, "previsao"):
        st.subheader("Previsão de caixa — próximos 30 dias")
        if len(df_all) < 7: st.info("Precisa de pelo menos 7 lançamentos para gerar a previsão.")
        else:
            janela = max(min(30, (hoje - df_all["dia"].min()).days + 1), 1)
            rec = df_all[df_all["dia"] > hoje - timedelta(days=janela)]
            me, ms = somar(rec, "Entrada") / janela, somar(rec, "Saída") / janela
            datas = [hoje + timedelta(days=i) for i in range(1, 31)]
            acum = [(me - ms) * (i + 1) for i in range(30)]
            c1, c2, c3 = st.columns(3)
            kpi(c1, "green", "📈 Entradas/dia (média)", fmt(me), f"últimos {janela} dias")
            kpi(c2, "red", "📉 Saídas/dia (média)", fmt(ms), f"últimos {janela} dias")
            kpi(c3, "blue" if acum[-1] >= 0 else "red", "💼 Saldo em 30 dias", fmt(acum[-1]), "projeção")
            fig = go.Figure(go.Scatter(x=datas, y=acum, name="Saldo acumulado previsto", fill="tozeroy",
                                       line=dict(color=cliente["cor"], width=3)))
            estilo(fig, 260, yaxis=eixo_reais(), hovermode="x unified")
            st.plotly_chart(fig, use_container_width=True)
            st.caption("Projeção linear pela média recente, sem sazonalidade. Valores aproximados.")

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
        if sem_planilha: st.caption(f"⚠️ Sem planilha válida: {', '.join(sem_planilha)}")
        if not dados: return
        for d in dados.values(): d["saldo"] = d["entradas"] - d["saidas"]
        for col, (nome, d) in zip(st.columns(len(dados)), dados.items()):
            kpi(col, "green" if d["saldo"] >= 0 else "red", f"🏢 {nome}", fmt(d["saldo"]),
                f"↑ {fmt(d['entradas'])} | ↓ {fmt(d['saidas'])}")
        nomes = list(dados)
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Entradas", x=nomes, y=[dados[n]["entradas"] for n in nomes], marker_color=VERDE))
        fig.add_trace(go.Bar(name="Saídas", x=nomes, y=[dados[n]["saidas"] for n in nomes], marker_color=VERMELHO))
        estilo(fig, 300, barmode="group", yaxis=eixo_reais())
        st.plotly_chart(fig, use_container_width=True)
        melhor = max(dados, key=lambda n: dados[n]["saldo"])
        st.success(f"🏆 Melhor filial no período: **{melhor}** (saldo {fmt(dados[melhor]['saldo'])})")


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 5 — CONTAS: a pagar (lembretes) e a receber (inadimplência)
# ══════════════════════════════════════════════════════════════════════════════
def aba_contas(cliente, usuario, entradas, hoje):
    st.subheader("A pagar — lembretes")
    if not tem(cliente, "lembretes"):
        bloqueio("Lembretes de pagamentos", "Profissional")
    else:
        with st.expander("➕ Cadastrar novo pagamento futuro"):
            with st.form("novo_pagamento", clear_on_submit=True):
                a, b, c = st.columns(3)
                desc = a.text_input("Descrição", placeholder="Ex: Aluguel, Fornecedor...")
                valor = b.number_input("Valor (R$)", min_value=0.0, step=50.0, format="%.2f")
                venc = c.date_input("Vencimento", min_value=hoje)
                if st.form_submit_button("💾 Salvar lembrete", use_container_width=True, type="primary"):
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
            status = ("Vencido" if dias < 0 else "🔴 Vence hoje" if dias == 0
                      else f"⚠️ {dias}d" if dias <= 3 else f"🟢 {dias}d")
            c1, c2, c3, c4, c5 = st.columns([3, 2, 2, 2, 1])
            c1.write(f"**{p['descricao']}**"); c2.write(p["vencimento"].strftime("%d/%m/%Y"))
            c3.write(fmt(p["valor"])); c4.write(status)
            if c5.button("🗑️", key=f"del_l_{p['id']}", help="Remover") and remover(ARQ_LEMBRETES, usuario, p["id"]):
                st.rerun()

    st.subheader("A receber — inadimplência")
    if not tem(cliente, "inadimplencia"):
        bloqueio("Controle de inadimplência", "Empresarial"); return
    inad = itens(ARQ_INAD, usuario)
    total = sum(i["valor"] for i in inad)
    c1, c2 = st.columns(2)
    kpi(c1, "red", "⚠️ Total em aberto", fmt(total), f"{len(inad)} entradas não recebidas")
    kpi(c2, "slate", "📊 % do faturamento", pct(total, entradas), "em risco no período")
    with st.expander("➕ Adicionar entrada não recebida"):
        with st.form("nova_inad", clear_on_submit=True):
            a, b, c = st.columns(3)
            desc = a.text_input("Cliente/descrição", placeholder="Ex: João Silva")
            valor = b.number_input("Valor (R$)", min_value=0.0, step=50.0, format="%.2f")
            venc = c.date_input("Vencimento")
            if st.form_submit_button("➕ Adicionar", use_container_width=True) and desc and valor > 0:
                if adicionar(ARQ_INAD, usuario, {"desc": desc, "valor": valor, "data": venc.isoformat()}):
                    st.rerun()
    for i in inad:
        c1, c2, c3, c4 = st.columns([3, 2, 2, 1])
        c1.write(f"**{i['desc']}**"); c2.write(date.fromisoformat(i["data"]).strftime("%d/%m/%Y"))
        c3.write(fmt(i["valor"]))
        if c4.button("✅", key=f"rec_{i['id']}", help="Marcar como recebido") and remover(ARQ_INAD, usuario, i["id"]):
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
            kpi(c1, "green", "📈 Entradas filtradas", fmt(e)); kpi(c2, "red", "📉 Saídas filtradas", fmt(s))
            kpi(c3, "blue", "💼 Saldo filtrado", fmt(e - s))
            barras_categoria(d, key="chart_rel")
            st.download_button("⬇️ Baixar relatório filtrado (CSV)", use_container_width=True,
                               data=tabela_lancamentos(d).to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"relatorio_filtrado_{datetime.now():%Y%m%d}.csv", mime="text/csv",
                               key="dl_rel")

    st.subheader("Relatório em PDF")
    if not tem(cliente, "pdf"):
        bloqueio("Exportar relatório em PDF", "Empresarial"); return
    if st.button("📥 Gerar relatório em PDF", use_container_width=True, type="primary"):
        try: st.session_state["pdf_bytes"] = gerar_pdf(cliente, df, ini, fim)
        except ImportError: st.info("Para ativar o PDF, adicione `fpdf2` no `requirements.txt`.")
    if "pdf_bytes" in st.session_state:   # guardado na sessão para o botão de baixar não sumir no rerun
        st.download_button("⬇️ Baixar PDF", data=st.session_state["pdf_bytes"], use_container_width=True,
                           file_name=f"relatorio_{datetime.now():%Y%m%d}.pdf", mime="application/pdf")


# ══════════════════════════════════════════════════════════════════════════════
#  ABA 7 — EXTRATO E ANEXOS
# ══════════════════════════════════════════════════════════════════════════════
def ler_extrato(arquivo):
    if arquivo.name.lower().endswith(".ofx"):
        try: from ofxparse import OfxParser
        except ImportError:
            st.info("Para importar OFX, adicione `ofxparse` no `requirements.txt`."); return None
        linhas = [{"data": pd.to_datetime(t.date).tz_localize(None), "descricao": t.memo or t.payee or "Sem descrição",
                   "categoria": "A categorizar", "tipo": "Entrada" if float(t.amount) >= 0 else "Saída",
                   "valor": abs(float(t.amount))}
                  for conta in OfxParser.parse(arquivo).accounts for t in conta.statement.transactions]
        return pd.DataFrame(linhas)
    df = _normalizar(pd.read_csv(arquivo, sep=None, engine="python"))   # detecta ; ou ,
    if "data" in df.columns: df["data"] = pd.to_datetime(df["data"], dayfirst=True, errors="coerce")
    if "valor" in df.columns: df["valor"] = _valor_br(df["valor"])
    if "tipo" not in df.columns and "valor" in df.columns:
        df["tipo"] = np.where(df["valor"] >= 0, "Entrada", "Saída"); df["valor"] = df["valor"].abs()
    if "categoria" not in df.columns: df["categoria"] = "A categorizar"
    return df

def aba_extrato_anexos(cliente, usuario, df):
    st.subheader("Importar extrato bancário (CSV / OFX)")
    if not tem(cliente, "importar_extrato"):
        bloqueio("Importar extrato bancário", "Profissional")
    else:
        st.caption("Envie o extrato para organizar aqui e baixe o CSV já formatado para colar na planilha do CaixaViva.")
        arq = st.file_uploader("Extrato (.csv ou .ofx)", type=["csv", "ofx", "txt"], key="uploader_extrato")
        if arq is not None:
            try:
                imp = ler_extrato(arq)
                if imp is not None:
                    imp = imp.dropna(subset=["data"]) if "data" in imp.columns else imp.iloc[0:0]
                    if imp.empty: st.warning("Não foi possível identificar lançamentos válidos no arquivo.")
                    else:
                        e, s = somar(imp, "Entrada"), somar(imp, "Saída")
                        st.success(f"✅ {len(imp)} lançamentos lidos.")
                        c1, c2, c3 = st.columns(3)
                        kpi(c1, "green", "📈 Entradas no arquivo", fmt(e)); kpi(c2, "red", "📉 Saídas no arquivo", fmt(s))
                        kpi(c3, "blue", "💼 Saldo do arquivo", fmt(e - s))
                        pronto = tabela_lancamentos(imp)
                        st.dataframe(pronto, use_container_width=True, height=300)
                        csv = imp[[c for c in ["data", "descricao", "categoria", "tipo", "valor"] if c in imp.columns]].copy()
                        csv["data"] = csv["data"].dt.strftime("%d/%m/%Y")
                        st.download_button("⬇️ Baixar CSV pronto para colar na planilha", use_container_width=True,
                                           data=csv.to_csv(index=False).encode("utf-8-sig"),
                                           file_name=f"extrato_importado_{datetime.now():%Y%m%d_%H%M}.csv",
                                           mime="text/csv", key="dl_extrato")
            except Exception as e:
                st.error("Erro ao ler o arquivo. Confira o formato e tente novamente."); st.code(str(e))

    st.subheader("Anexos de lançamentos")
    if not tem(cliente, "anexos"):
        bloqueio("Anexos de lançamentos", "Profissional"); return
    st.caption("Vincule o link de um comprovante (Drive, Dropbox...) a um lançamento. Só o link é guardado.")
    anexos = itens(ARQ_ANEXOS, usuario)
    recentes = df.sort_values("data", ascending=False).head(50)
    rotulos = [f"{r['data']:%d/%m/%Y} — {r.get('descricao', '')} — {fmt(r['valor'])}" for _, r in recentes.iterrows()]
    with st.expander("➕ Anexar comprovante a um lançamento", expanded=not anexos):
        if not rotulos: st.info("Nenhum lançamento no período para anexar.")
        else:
            with st.form("novo_anexo", clear_on_submit=True):
                escolha = st.selectbox("Lançamento", rotulos)
                nome = st.text_input("Nome do anexo", placeholder="Ex: Nota fiscal 1234")
                link = st.text_input("Link do comprovante", placeholder="https://drive.google.com/...")
                if st.form_submit_button("💾 Salvar anexo", use_container_width=True, type="primary"):
                    if link.startswith("http"):
                        if adicionar(ARQ_ANEXOS, usuario, {"lancamento": escolha, "url": link, "nome": nome or "Anexo"}):
                            st.rerun()
                    else:
                        st.warning("Cole um link válido (começando com http).")
    if not anexos: st.info("Nenhum anexo cadastrado ainda.")
    for a in sorted(anexos, key=lambda x: x["id"], reverse=True):
        c1, c2 = st.columns([9, 1])
        c1.markdown(f'<div class="item"><div class="item-head">📄 {a["nome"]}</div>'
                    f'<a href="{a["url"]}" target="_blank">🔗 {a["lancamento"]}</a></div>', unsafe_allow_html=True)
        if c2.button("🗑️", key=f"del_a_{a['id']}", help="Remover") and remover(ARQ_ANEXOS, usuario, a["id"]):
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  PÁGINA PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════
def dashboard(cliente, usuario, ini, fim, meta, alerta_pct):
    hoje = datetime.today().date()   # "hoje" real; o fim do período escolhido é `fim`
    try:
        df_all = load_data(cliente["sheet_url"])
    except Exception as e:
        st.error("Erro ao carregar a planilha. Verifique se ela está com acesso público.")
        st.code(str(e)); return

    st.title("📊 Dashboard de Caixa")
    st.caption(f"{cliente['nome']}  •  {ini.strftime('%d/%m/%Y')} → {fim.strftime('%d/%m/%Y')}  •  "
               f"atualizado às {datetime.now():%H:%M:%S}")
    if cliente.get("admin"):
        with st.expander("🔍 Diagnóstico dos dados (admin)"):
            st.write(f"Linhas: `{len(df_all)}` | Colunas: `{list(df_all.columns)}` | "
                     f"Tipos: `{df_all['tipo'].unique().tolist()}`")
            st.dataframe(df_all.head(5))

    df = df_all[(df_all["dia"] >= ini) & (df_all["dia"] <= fim)].copy()
    if df.empty:
        st.warning("Nenhum registro no período. Adicione dados na planilha ou escolha outro período."); return

    if tem(cliente, "lembretes"):   # vencimentos próximos no topo, onde não passam despercebidos
        for p in lembretes_do(usuario):
            dias = (p["vencimento"] - hoje).days
            if 0 <= dias <= 3:
                titulo, cor = (("⚠️ Vence hoje", "#991b1b") if dias == 0 else ("⚠️ Vence amanhã", "#92400e") if dias == 1
                               else (f"🔔 Vence em {dias} dias", "#1e40af"))
                banner(cor, titulo, p["descricao"], fmt(p["valor"]))

    ent, sai = somar(df, "Entrada"), somar(df, "Saída")
    saldo = ent - sai
    st.markdown(f"No período você **recebeu {fmt(ent)}** e **gastou {fmt(sai)}**: "
                f"{'sobraram' if saldo >= 0 else 'faltaram'} **{fmt(abs(saldo))}**.")
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "green", "📈 Entradas", fmt(ent), f"{qtd(df, 'Entrada')} lançamentos")
    kpi(c2, "red", "📉 Saídas", fmt(sai), f"{qtd(df, 'Saída')} lançamentos")
    kpi(c3, "blue" if saldo >= 0 else "red", "💼 Saldo (entradas − saídas)", fmt(saldo),
        "✅ Positivo" if saldo >= 0 else "⚠️ Negativo")
    kpi(c4, "slate", "🧮 Gasto sobre entradas", pct(sai, ent), f"{len(df)} registros no período")
    st.write("")

    abas = st.tabs(["📊 Visão geral", "🗂️ Categorias e DRE", "💎 Mês atual", "🔍 Análises",
                    "💳 Contas", "🧾 Lançamentos e relatórios", "📥 Extrato e anexos"])
    with abas[0]: aba_visao_geral(cliente, df, df_all)
    with abas[1]: aba_categorias_dre(cliente, df, ini, fim)
    with abas[2]: aba_mes_atual(cliente, df_all, meta, alerta_pct, hoje)
    with abas[3]: aba_analises(cliente, df, df_all, ini, fim, hoje)
    with abas[4]: aba_contas(cliente, usuario, ent, hoje)
    with abas[5]: aba_lancamentos_relatorios(cliente, df, ini, fim)
    with abas[6]: aba_extrato_anexos(cliente, usuario, df)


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
