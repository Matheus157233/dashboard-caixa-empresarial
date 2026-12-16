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
