import streamlit as st
from google import genai
from google.genai import types
import yfinance as yf

st.set_page_config(page_title="Comitê de Análise", page_icon="📈", layout="wide")

st.markdown("""
<style>
    .header-terminal {
        background: linear-gradient(90deg, #0E1117 0%, #161B22 100%);
        border-left: 4px solid #00C805;
        padding: 16px 20px;
        border-radius: 6px;
        margin-bottom: 20px;
    }
    .header-terminal h2 {
        margin: 0;
        font-size: 1.5rem;
        font-weight: 700;
        color: #F0F6FC;
        letter-spacing: -0.5px;
    }
    .header-terminal p {
        margin: 4px 0 0 0;
        font-size: 0.88rem;
        color: #8B949E;
    }
    .badge-mesa {
        display: inline-block;
        background-color: rgba(0, 200, 5, 0.12);
        color: #00C805;
        font-size: 0.72rem;
        font-weight: 600;
        padding: 2px 8px;
        border-radius: 4px;
        margin-bottom: 6px;
        text-transform: uppercase;
        letter-spacing: 0.8px;
    }
</style>

<div class="header-terminal">
    <div class="badge-mesa">Mesa de Análise Multiagente</div>
    <h2>Comitê de Decisão & Risco</h2>
    <p>Avaliação cruzada entre Macro, Fundamentos, Técnico, Contraponto Crítico e Gestão de Risco.</p>
</div>
""", unsafe_allow_html=True)

if "ata_reuniao" not in st.session_state:
    st.session_state.ata_reuniao = None
if "mensagens_chat" not in st.session_state:
    st.session_state.mensagens_chat = []
if "relatorios_individuais" not in st.session_state:
    st.session_state.relatorios_individuais = None
if "contexto_auto" not in st.session_state:
    st.session_state.contexto_auto = ""
if "metricas_ativo" not in st.session_state:
    st.session_state.metricas_ativo = None

with st.sidebar:
    st.markdown("### Configuração da API")
    chave_padrao = st.secrets.get("GEMINI_API_KEY", "")
    chave_reserva = st.text_input("Chave Reserva (Opcional)", type="password")
    api_key_ativa = chave_reserva if chave_reserva else chave_padrao
    modelo_escolhido = st.selectbox("Motor de IA", ["gemini-2.5-flash", "gemini-3.5-flash"], index=0)
    st.divider()
    st.caption("**Padrão de Tickers:**\n• B3: `VALE3`, `PETR4`, `BBAS3`\n• Forex: `EURUSD=X`, `USDBRL=X`\n• Commodities/Índices: `GC=F`, `^BVSP`")
    if st.button("Nova Análise / Limpar", use_container_width=True):
        st.session_state.ata_reuniao = None
        st.session_state.mensagens_chat = []
        st.session_state.relatorios_individuais = None
        st.session_state.contexto_auto = ""
        st.session_state.metricas_ativo = None
        st.rerun()

def buscar_dados_ativo(ticker_str):
    try:
        ticker_limpo = ticker_str.strip().upper()
        if len(ticker_limpo) in [5, 6] and ticker_limpo[-1].isdigit() and "." not in ticker_limpo and "=" not in ticker_limpo:
            ticker_limpo += ".SA"
        ativo_yf = yf.Ticker(ticker_limpo)
        hist = ativo_yf.history(period="3mo")
        if hist.empty:
            return None, None, f"Ativo '{ticker_limpo}' não encontrado."
        preco_atual = hist["Close"].iloc[-1]
        preco_anterior = hist["Close"].iloc[-2] if len(hist) > 1 else preco_atual
        var_dia = ((preco_atual - preco_anterior) / preco_anterior) * 100
        mm20 = hist["Close"].tail(20).mean()
        mm50 = hist["Close"].tail(50).mean()
        max_3m = hist["High"].max()
        min_3m = hist["Low"].min()
        info = ativo_yf.info
        nome = info.get("shortName", ticker_limpo)
        pl = info.get("trailingPE", "N/A")
        lpa = info.get("trailingEps", "N/A")
        vpa = info.get("bookValue", "N/A")
        dy = info.get("dividendYield", "N/A")
        if isinstance(dy, (int, float)):
            dy = f"{dy * 100:.2f}%"
        pl_fmt = f"{pl:.2f}" if isinstance(pl, (int, float)) else str(pl)
        metricas = {
            "ticker": ticker_limpo,
            "nome": nome,
            "preco": f"{preco_atual:.2f}" if ".SA" in ticker_limpo else f"{preco_atual:.4f}",
            "var": f"{var_dia:+.2f}%",
            "pl": pl_fmt
        }
        resumo = (
            f"Ativo: {nome} ({ticker_limpo})\n"
            f"Cotação Atual: {metricas['preco']} (Variação 1d: {var_dia:+.2f}%)\n"
            f"Média Móvel 20d: {mm20:.4f} | Média Móvel 50d: {mm50:.4f}\n"
            f"Máxima 3M: {max_3m:.4f} | Mínima 3M: {min_3m:.4f}\n"
            f"Indicadores: P/L = {pl_fmt} | LPA = {lpa} | VPA = {vpa} | DY = {dy}\n"
            f"Observações adicionais: "
        )
        return resumo, metricas, None
    except Exception as e:
        return None, None, f"Erro ao consultar mercado: {str(e)}"

def chamar_gemini(client, prompt_sistema, prompt_usuario, temperatura=0.3):
    try:
        response = client.models.generate_content(
            model=modelo_escolhido,
            contents=prompt_usuario,
            config=types.GenerateContentConfig(
                system_instruction=prompt_sistema,
                temperature=temperatura,
            )
        )
        return response.text, None
    except Exception as e:
        erro_str = str(e)
        if "429" in erro_str or "RESOURCE_EXHAUSTED" in erro_str:
            return None, "Limite de requisições da API atingido (Erro 429). Aguarde 1 minuto ou insira uma Chave Reserva no menu lateral."
        return None, f"Erro na API: {erro_str}"
        with st.container(border=True):
    modo = st.radio(
        "Perfil da Operação",
        [
            "Day Trade — Análise Rápida (6 Agentes em 1 chamada)",
            "Swing Trade & Buy & Hold — Comitê Profundo (6 Agentes independentes)"
        ],
        horizontal=True
    )

    col1, col2 = st.columns([1, 2])
    with col1:
        ativo = st.text_input("Ticker do Ativo", placeholder="Ex: VALE3, EURUSD=X")
        if st.button("Carregar Cotação e Indicadores", use_container_width=True):
            if ativo:
                with st.spinner("Sincronizando dados..."):
                    dados_buscados, metricas, err_yf = buscar_dados_ativo(ativo)
                    if err_yf:
                        st.warning(err_yf)
                    else:
                        st.session_state.contexto_auto = dados_buscados
                        st.session_state.metricas_ativo = metricas
            else:
                st.warning("Informe o ticker primeiro.")
        direcao = st.selectbox("Direção Avaliada", ["Compra (Long)", "Venda (Short)", "Neutra / Diagnóstico"])

    with col2:
        contexto = st.text_area(
            "Dossiê de Mercado (Automático ou Editável)",
            value=st.session_state.contexto_auto,
            height=155,
            placeholder="Clique em 'Carregar Cotação e Indicadores' ou insira o cenário atual..."
        )

    if st.session_state.metricas_ativo:
        m = st.session_state.metricas_ativo
        c1, c2, c3 = st.columns(3)
        c1.metric(label=m["ticker"], value=m["preco"], delta=m["var"])
        c2.metric(label="P/L Atual", value=m["pl"])
        c3.metric(label="Status", value="Dados Sincronizados")

    iniciar = st.button("Executar Análise do Comitê", type="primary", use_container_width=True)

if iniciar:
    if not api_key_ativa or not ativo or not contexto:
        st.warning("Verifique a chave da API, o ticker e o dossiê de mercado.")
        st.stop()

    st.session_state.mensagens_chat = []
    client = genai.Client(api_key=api_key_ativa)
    entrada = f"Ativo: {ativo}\nViés: {direcao}\nContexto:\n{contexto}"

    if "Day Trade" in modo:
        with st.spinner("Processando mesa de decisão rápida..."):
            sys_dt = """
            Você é um comitê institucional de 6 especialistas em Day Trade. Use linguagem limpa, técnica e sem emojis.
            Estruture exatamente nestas 6 seções:

            #### 1. Mesa Macroeconômica
            Avalie DXY, juros, liquidez e impacto imediato no ativo.

            #### 2. Mesa de Fluxo & Calendário
            Aponte riscos de eventos econômicos hoje e volatilidade esperada.

            #### 3. Mesa Técnica (Price Action)
            Analise estrutura de preço, médias móveis, suportes, resistências e gatilho.

            #### 4. Contraponto Crítico (Advogado do Diabo)
            Sua única missão é apontar falhas na tese, armadilhas de liquidez, divergências e motivos para a operação dar errado.

            #### 5. Gestão de Risco
            Defina ponto técnico de invalidação (Stop Loss), relação risco/retorno e alerta de exposição.

            #### 6. Veredito do Gestor
            Pese os argumentos contra os alertas do Contraponto Crítico e conclua: EXECUTAR, AGUARDAR CONFIRMAÇÃO ou ABORTAR.
            """
            res, err = chamar_gemini(client, sys_dt, entrada, 0.2)
            if err:
                st.error(err)
                st.stop()
            st.session_state.ata_reuniao = f"DADOS:\n{entrada}\n\nPARECER:\n{res}"
            st.session_state.relatorios_individuais = {"modo": "rapido", "texto": res}

    else:
        barra = st.progress(0)
        with st.status("Executando rodadas independentes do comitê...", expanded=True) as status:
            st.write("1/6 — Analisando cenário macroeconômico...")
            r_macro, err = chamar_gemini(client, "Você é o Economista-Chefe (juros, câmbio, ciclo). Responda de forma limpa, institucional e sem emojis.", entrada)
            if err: st.error(err); st.stop()
            barra.progress(16)

            st.write("2/6 — Auditando fundamentos e múltiplos...")
            r_fund, err = chamar_gemini(client, "Você é o Analista Fundamentalista (P/L, LPA, VPA, dividendos, caixa, qualidade). Responda de forma limpa, institucional e sem emojis.", entrada)
            if err: st.error(err); st.stop()
            barra.progress(33)

            st.write("3/6 — Mapeando estrutura técnica...")
            r_tec, err = chamar_gemini(client, "Você é o Analista Técnico de prazos maiores (tendência, médias, suportes). Responda de forma limpa, institucional e sem emojis.", entrada)
            if err: st.error(err); st.stop()
            barra.progress(50)

            ata_3 = f"{entrada}\n\nMACRO:\n{r_macro}\n\nFUNDAMENTALISTA:\n{r_fund}\n\nTÉCNICO:\n{r_tec}"
            st.write("4/6 — Aplicando contraponto crítico (Advogado do Diabo)...")
            r_diabo, err = chamar_gemini(client, "Você é o Advogado do Diabo (Analista Cético). Critique os relatórios anteriores, aponte vieses otimistas, riscos ocultos e cenários de falha. Seja técnico e direto, sem emojis.", ata_3, 0.4)
            if err: st.error(err); st.stop()
            barra.progress(66)

            ata_4 = f"{ata_3}\n\nCONTRAPONTO CRÍTICO:\n{r_diabo}"
            st.write("5/6 — Calculando parâmetros de risco...")
            r_risco, err = chamar_gemini(client, "Você é o Gestor de Risco. Defina alocação, stop e proteção frente às críticas do Contraponto Crítico. Sem emojis.", ata_4)
            if err: st.error(err); st.stop()
            barra.progress(83)

            ata_5 = f"{ata_4}\n\nRISCO:\n{r_risco}"
            st.write("6/6 — Consolidando veredito executivo...")
            r_decisor, err = chamar_gemini(client, "Você é o Gestor Chefe. Sintetize o debate, responda ao Contraponto Crítico e emita o veredito final (APROVADA, APROVADA COM RESSALVAS ou REPROVADA). Sem emojis.", ata_5)
            if err: st.error(err); st.stop()
            barra.progress(100)
            status.update(label="Parecer consolidado com sucesso.", state="complete")

        st.session_state.ata_reuniao = f"{ata_5}\n\nVEREDITO:\n{r_decisor}"
        st.session_state.relatorios_individuais = {
            "modo": "completo",
            "decisor": r_decisor,
            "diabo": r_diabo,
            "risco": r_risco,
            "fund": r_fund,
            "macro": r_macro,
            "tec": r_tec
        }

if st.session_state.relatorios_individuais:
    dados = st.session_state.relatorios_individuais
    if dados["modo"] == "rapido":
        with st.container(border=True):
            st.markdown(dados["texto"])
    else:
        st.markdown("### Veredito Executivo")
        with st.container(border=True):
            st.markdown(dados["decisor"])
        aba1, aba2, aba3, aba4, aba5 = st.tabs([
            "Contraponto (Adv. Diabo)",
            "Gestão de Risco",
            "Fundamentalista",
            "Macroeconômico",
            "Técnico"
        ])
        with aba1: st.markdown(dados["diabo"])
        with aba2: st.markdown(dados["risco"])
        with aba3: st.markdown(dados["fund"])
        with aba4: st.markdown(dados["macro"])
        with aba5: st.markdown(dados["tec"])

    st.divider()
    st.markdown("### Mesa Redonda com os Especialistas")
    st.caption("Questione o comitê ou direcione sua pergunta (ex: 'Advogado do Diabo, qual o principal risco?' ou 'Risco, qual o stop ideal?').")

    for msg in st.session_state.mensagens_chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    pergunta_usuario = st.chat_input("Envie sua pergunta para a mesa...")
    if pergunta_usuario:
        st.session_state.mensagens_chat.append({"role": "user", "content": pergunta_usuario})
        with st.chat_message("user"):
            st.markdown(pergunta_usuario)

        with st.chat_message("assistant"):
            with st.spinner("Consultando especialistas..."):
                client = genai.Client(api_key=api_key_ativa)
                historico_txt = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in st.session_state.mensagens_chat[-6:]])
                prompt_mesa = f"""
                Você representa uma mesa institucional de 6 especialistas (Macro, Fundamentalista, Técnico, Advogado do Diabo, Gestão de Risco e Gestor Decisor).
                Ata da reunião:
                {st.session_state.ata_reuniao}

                Histórico recente:
                {historico_txt}

                Responda à última pergunta do investidor de forma limpa, profissional e sem emojis.
                - Se o investidor citar um especialista específico, responda apenas como ele (iniciando com **[Nome do Especialista]:**).
                - Se for uma pergunta aberta, faça 2 ou 3 especialistas relevantes debaterem de forma objetiva.
                """
                resposta_chat, err = chamar_gemini(client, prompt_mesa, pergunta_usuario, temperatura=0.4)
                if err:
                    st.error(err)
                else:
                    st.markdown(resposta_chat)
                    st.session_state.mensagens_chat.append({"role": "assistant", "content": resposta_chat})

