import streamlit as st
from google import genai
from google.genai import types
import yfinance as yf
import time


st.set_page_config(page_title="Comitê de Análise", page_icon="📈", layout="wide")

st.markdown("""
<style>
.header-terminal {
    background: linear-gradient(90deg, #0E1117 0%, #161B22 100%);
    border-left: 4px solid #00C805;
    padding: 16px 20px;u
    border-radius: 6px;
    margin-bottom: 20px;
}
.header-terminal h2 {
    margin: 0;
    font-size: 1.5rem;
    font-weight: 700;
    color: #F0F6FC;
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
    modelo_escolhido = st.selectbox("Motor de IA", ["gemini-3.5-flash-lite", "gemini-3.5-flash"], index=0)

    st.divider()
    st.caption("**Padrão de Tickers:**\n• B3: `VALE3`, `PETR4`\n• Forex: `EURUSD=X`, `USDBRL=X`\n• Ouro/Índices: `GC=F`, `^BVSP`")
    if st.button("Nova Análise / Limpar", use_container_width=True):
        st.session_state.ata_reuniao = None
        st.session_state.mensagens_chat = []
        st.session_state.relatorios_individuais = None
        st.session_state.contexto_auto = ""
        st.session_state.metricas_ativo = None
        st.rerun()

import requests

def buscar_dados_ativo(ticker_str):
    try:
        ticker_limpo = ticker_str.strip().upper()
        if len(ticker_limpo) in [5, 6] and ticker_limpo[-1].isdigit() and "." not in ticker_limpo and "=" not in ticker_limpo:
            ticker_limpo += ".SA"

        url = "https://query1.finance." + "yahoo" + ".com/v8/finance/chart/" + ticker_limpo + "?range=3mo&interval=1d"

        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=10)
        dados = resp.json()
        resultado = dados.get("chart", {}).get("result")

        if not resultado:
            return None, None, f"Ativo '{ticker_limpo}' não encontrado."

        meta = resultado[0].get("meta", {})
        quotes = resultado[0].get("indicators", {}).get("quote", [{}])[0]
        closes = [c for c in quotes.get("close", []) if c is not None]
        highs = [h for h in quotes.get("high", []) if h is not None]
        lows = [l for l in quotes.get("low", []) if l is not None]

        if not closes:
            return None, None, f"Sem histórico recente para '{ticker_limpo}'."

        preco_atual = closes[-1]
        preco_anterior = closes[-2] if len(closes) > 1 else preco_atual
        var_dia = ((preco_atual - preco_anterior) / preco_anterior) * 100
        mm20 = sum(closes[-20:]) / min(len(closes), 20)
        mm50 = sum(closes[-50:]) / min(len(closes), 50)
        max_3m = max(highs) if highs else preco_atual
        min_3m = min(lows) if lows else preco_atual
        nome = meta.get("shortName") or meta.get("symbol") or ticker_limpo

        pl_fmt, lpa, vpa, dy = "N/A", "N/A", "N/A", "N/A"
        if ticker_limpo.endswith(".SA"):
            simbolo_b3 = ticker_limpo.replace(".SA", "")
            token = st.secrets.get("BRAPI_TOKEN", "")
            url_brapi = "https://" + "brapi.dev" + "/api/quote/" + simbolo_b3 + "?fundamental=true"

            if token:
                url_brapi += f"&token={token}"
            try:
                rb = requests.get(url_brapi, timeout=6).json().get("results", [])
                if rb:
                    item = rb[0]
                    if item.get("priceEarnings"):
                        pl_fmt = f"{float(item['priceEarnings']):.2f}"
                    if item.get("earningsPerShare"):
                        lpa = f"{float(item['earningsPerShare']):.2f}"
                    if item.get("priceToBook"):
                        vpa = f"{float(item['priceToBook']):.2f}"
            except Exception:
                pass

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
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
        )

        texto = response.text if response.text else "Parecer indisponível nesta rodada."
        return texto, None

    except Exception as e:
        erro_str = str(e)
        if "429" in erro_str or "RESOURCE_EXHAUSTED" in erro_str:
            return None, "Limite da API atingido (Erro 429). Aguarde 1 minuto ou use uma Chave Reserva no menu lateral."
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
        ATIVOS_RAPIDOS = {
            "Digitar outro código...": "",
            "S&P 500 (Índice EUA)": "^GSPC",
            "Nasdaq (Índice EUA)": "^IXIC",
            "Dow Jones (Índice EUA)": "^DJI",
            "Ibovespa (Índice Brasil)": "^BVSP",
            "Ouro (Futuro)": "GC=F",
            "EUR/USD (Euro / Dólar)": "EURUSD=X",
            "GBP/USD (Libra / Dólar)": "GBPUSD=X",
            "USD/JPY (Dólar / Iene)": "USDJPY=X",
            "USD/CHF (Dólar / Franco Suíço)": "USDCHF=X",
            "AUD/USD (Dólar Australiano / USD)": "AUDUSD=X",
            "USD/BRL (Dólar / Real)": "USDBRL=X"
        }
        escolha_rapida = st.selectbox("Atalho Rápido de Ativos", list(ATIVOS_RAPIDOS.keys()))
        if escolha_rapida == "Digitar outro código...":
            ativo = st.text_input("Ticker do Ativo", placeholder="Ex: VALE3, PETR4, NVDA")
        else:
            ativo = ATIVOS_RAPIDOS[escolha_rapida]
            st.caption(f"Código selecionado: `{ativo}`")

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
        cor_var = "#00E676" if "+" in m["var"] else "#FF5252"
        st.markdown(f"""
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 10px 0 14px 0;">
            <div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid {cor_var}; border-radius: 8px; padding: 10px;">
                <div style="color: #94A3B8; font-size: 10px; text-transform: uppercase;">{m['ticker']}</div>
                <div style="color: #FAFAFA; font-size: 16px; font-weight: 800;">{m['preco']}</div>
                <div style="color: {cor_var}; font-size: 11px; font-weight: 700;">{m['var']}</div>
            </div>
            <div style="background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 10px;">
                <div style="color: #94A3B8; font-size: 10px; text-transform: uppercase;">P/L Atual</div>
                <div style="color: #FAFAFA; font-size: 16px; font-weight: 800; margin-top: 4px;">{m['pl']}</div>
            </div>
            <div style="background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 10px;">
                <div style="color: #94A3B8; font-size: 10px; text-transform: uppercase;">Status</div>
                <div style="color: #00E676; font-size: 13px; font-weight: 700; margin-top: 6px;">Pronto</div>
            </div>
        </div>
        """, unsafe_allow_html=True)


    iniciar = st.button("Executar Análise do Comitê", type="primary", use_container_width=True)

if iniciar:
    if not api_key_ativa or not ativo:
        st.warning("Verifique a chave da API e o ticker do ativo.")
        st.stop()
    if not contexto.strip():
        dados_buscados, metricas, err_yf = buscar_dados_ativo(ativo)
        if err_yf:
            st.warning(err_yf)
            st.stop()
        st.session_state.contexto_auto = dados_buscados
        st.session_state.metricas_ativo = metricas
        contexto = dados_buscados

    st.session_state.mensagens_chat = []
    client = genai.Client(api_key=api_key_ativa, http_options=types.HttpOptions(timeout=30000))

    entrada = f"Ativo: {ativo}\nViés: {direcao}\nContexto:\n{contexto}"
    if "Day Trade" in modo:
        with st.spinner("Processando mesa de decisão rápida..."):
            sys_dt = """Você é um comitê institucional de 6 especialistas em Day Trade. Use linguagem limpa, técnica e sem emojis. Estruture exatamente nestas 6 seções:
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
Pese os argumentos contra os alertas do Contraponto Crítico e conclua: EXECUTAR, AGUARDAR CONFIRMAÇÃO ou ABORTAR."""
            res, err = chamar_gemini(client, sys_dt, entrada, 0.2)
            if err:
                st.error(err)
                st.stop()
            st.session_state.ata_reuniao = f"DADOS:\n{entrada}\n\nPARECER:\n{res}"
            st.session_state.relatorios_individuais = {"modo": "rapido", "texto": res}
    else:
        barra = st.progress(0)
        with st.status("Executando análise do comitê...", expanded=True) as status:
            st.write("Etapa 1/2 — Auditando Macro, Fundamentos, Técnico e Contraponto Crítico...")
            sys_etapa1 = """
            Você é um comitê de 4 especialistas (Economista-Chefe, Analista Fundamentalista, Analista Técnico e Analista de Contraponto Crítico).
            Responda sem emojis e separe cada parecer usando EXATAMENTE estas tags:
            [MACRO]
            (análise macroeconômica)
            [FUND]
            (análise fundamentalista)
            [TEC]
            (análise técnica)
            [CRITICO]
            (contraponto cético apontando falhas, riscos ocultos e motivos para a tese dar errado)
            """
            res1, err = chamar_gemini(client, sys_etapa1, entrada, 0.3)
            if err:
                st.error(err)
                st.stop()
            barra.progress(50)

            def extrair_bloco(texto, tag, prox_tag=None):
                if tag not in texto:
                    return texto
                parte = texto.split(tag, 1)[1]
                if prox_tag and prox_tag in parte:
                    parte = parte.split(prox_tag, 1)[0]
                return parte.strip()

            r_macro = extrair_bloco(res1, "[MACRO]", "[FUND]")
            r_fund = extrair_bloco(res1, "[FUND]", "[TEC]")
            r_tec = extrair_bloco(res1, "[TEC]", "[CRITICO]")
            r_diabo = extrair_bloco(res1, "[CRITICO]")

            st.write("Etapa 2/2 — Calculando Gestão de Risco e Veredito Executivo...")
            sys_etapa2 = """
            Você é o Gestor de Risco e o Gestor Chefe do comitê. Leia o debate abaixo e responda sem emojis usando EXATAMENTE estas tags:
            [RISCO]
            (tamanho de posição, stop loss lógico e proteção frente às críticas)
            [DECISOR]
            (veredito executivo final: APROVADA, APROVADA COM RESSALVAS ou REPROVADA, respondendo aos pontos críticos)
            """
            res2, err = chamar_gemini(client, sys_etapa2, f"{entrada}\n\nDEBATE:\n{res1}", 0.2)
            if err:
                st.error(err)
                st.stop()
            barra.progress(100)
            status.update(label="Parecer consolidado com sucesso.", state="complete")

        r_risco = extrair_bloco(res2, "[RISCO]", "[DECISOR]")
        r_decisor = extrair_bloco(res2, "[DECISOR]")

        st.session_state.ata_reuniao = f"{entrada}\n\n{res1}\n\n{res2}"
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
        with aba1:
            st.markdown(dados["diabo"])
        with aba2:
            st.markdown(dados["risco"])
        with aba3:
            st.markdown(dados["fund"])
        with aba4:
            st.markdown(dados["macro"])
        with aba5:
            st.markdown(dados["tec"])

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
                prompt_mesa = f"Você representa uma mesa institucional de 6 especialistas (Macro, Fundamentalista, Técnico, Advogado do Diabo, Gestão de Risco e Gestor Decisor). Ata: {st.session_state.ata_reuniao}\nHistórico: {historico_txt}\nResponda de forma limpa, profissional e sem emojis. Se citar um especialista, comece com **[Nome do Especialista]:**."
                resposta_chat, err = chamar_gemini(client, prompt_mesa, pergunta_usuario, temperatura=0.4)
                if err:
                    st.error(err)
                else:
                    st.markdown(resposta_chat)
                    st.session_state.mensagens_chat.append({"role": "assistant", "content": resposta_chat})


