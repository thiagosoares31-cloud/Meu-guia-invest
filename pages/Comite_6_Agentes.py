import streamlit as st
from google import genai
from google.genai import types
import yfinance as yf

st.set_page_config(page_title="Comitê de 6 Agentes", page_icon="🏢", layout="wide")

st.title("🏢 Comitê de Investimentos (Sala de Reunião)")
st.markdown("Puxe os dados do mercado automaticamente, gere o parecer dos **6 agentes** e **discuta com eles**.")

if "ata_reuniao" not in st.session_state:
    st.session_state.ata_reuniao = None
if "mensagens_chat" not in st.session_state:
    st.session_state.mensagens_chat = []
if "relatorios_individuais" not in st.session_state:
    st.session_state.relatorios_individuais = None
if "contexto_auto" not in st.session_state:
    st.session_state.contexto_auto = ""

with st.sidebar:
    st.header("🔑 Configuração da API")
    chave_padrao = st.secrets.get("GEMINI_API_KEY", "")
    chave_reserva = st.text_input("Chave Reserva (Opcional)", type="password")
    api_key_ativa = chave_reserva if chave_reserva else chave_padrao
    
    modelo_escolhido = st.selectbox("Modelo Gemini", ["gemini-2.5-flash", "gemini-3.5-flash"], index=0)
    
    st.divider()
    st.caption("💡 **Dica de Tickers (Yahoo Finance):**\n- Ações Brasil: `VALE3.SA`, `PETR4.SA`\n- Forex: `EURUSD=X`, `USDBRL=X`\n- Ouro / Índices: `GC=F`, `^BVSP`")
    
    if st.button("🗑️ Limpar Reunião Atual", use_container_width=True):
        st.session_state.ata_reuniao = None
        st.session_state.mensagens_chat = []
        st.session_state.relatorios_individuais = None
        st.session_state.contexto_auto = ""
        st.rerun()

def buscar_dados_ativo(ticker_str):
    try:
        ticker_limpo = ticker_str.strip().upper()
        if len(ticker_limpo) in [5, 6] and ticker_limpo[-1].isdigit() and "." not in ticker_limpo and "=" not in ticker_limpo:
            ticker_limpo += ".SA"
            
        ativo_yf = yf.Ticker(ticker_limpo)
        hist = ativo_yf.history(period="3mo")
        
        if hist.empty:
            return None, f"Não encontrei dados para '{ticker_limpo}'. Verifique o código no Yahoo Finance."
            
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
            
        resumo = (
            f"Ativo: {nome} ({ticker_limpo})\n"
            f"Preço Atual: {preco_atual:.4f} (Variação 1d: {var_dia:+.2f}%)\n"
            f"Média Móvel 20d: {mm20:.4f} | Média Móvel 50d: {mm50:.4f}\n"
            f"Máxima 3 meses: {max_3m:.4f} | Mínima 3 meses: {min_3m:.4f}\n"
            f"Indicadores Fundamentalistas: P/L = {pl} | LPA = {lpa} | VPA = {vpa} | Dividend Yield = {dy}\n"
            f"Notas/Notícias adicionais do operador: "
        )
        return resumo, None
    except Exception as e:
        return None, f"Erro ao consultar Yahoo Finance: {str(e)}"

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
            return None, "⚠️ **Cota atingida (Erro 429):** Aguarde 1 minuto ou cole uma **Chave Reserva** na barra lateral."
        return None, f"❌ Erro na API: {erro_str}"

modo = st.radio(
    "Arquitetura do Comitê:",
    [
        "⚡ Modo Day Trade (6 em 1 Chamada - Rápido)",
        "🏢 Modo Swing Trade & Buy & Hold (6 Agentes Separados)"
    ]
)

col1, col2 = st.columns([1, 2])
with col1:
    ativo = st.text_input("Ticker do Ativo / Par", placeholder="Ex: VALE3, EURUSD=X, GC=F")
    if st.button("📥 Puxar Dados Automáticos", use_container_width=True):
        if ativo:
            with st.spinner("Buscando cotações e indicadores..."):
                dados_buscados, err_yf = buscar_dados_ativo(ativo)
                if err_yf:
                    st.warning(err_yf)
                else:
                    st.session_state.contexto_auto = dados_buscados
        else:
            st.warning("Digite o ticker primeiro.")
            
    direcao = st.selectbox("Viés Inicial", ["Avaliar Compra (Long)", "Avaliar Venda (Short)", "Análise Neutra"])

with col2:
    contexto = st.text_area(
        "Dados de Mercado e Notícias (Preenchido automaticamente ou editável)",
        value=st.session_state.contexto_auto,
        height=155,
        placeholder="Clique em 'Puxar Dados Automáticos' ao lado ou cole aqui o preço, notícias e suporte/resistência..."
    )

if st.button("🚀 Iniciar Reunião do Comitê", type="primary", use_container_width=True):
    if not api_key_ativa or not ativo or not contexto:
        st.warning("Verifique sua chave API e preencha o ativo e o contexto.")
        st.stop()

    st.session_state.mensagens_chat = []
    client = genai.Client(api_key=api_key_ativa)
    entrada = f"Ativo: {ativo}\nViés: {direcao}\nContexto:\n{contexto}"

    if "⚡" in modo:
        with st.spinner("⚡ Gerando debate rápido dos 6 agentes..."):
            sys_dt = """
            Você é um comitê de 6 especialistas em Day Trade:
            1. 🌍 Agente Macroeconômico
            2. 📰 Agente de Calendário & Notícias
            3. 📈 Agente Técnico (Price Action e Médias)
            4. 😈 Advogado do Diabo (Agente Pessimista - aponta todas as falhas e armadilhas)
            5. 🛡️ Agente de Gestão de Risco
            6. ⚖️ Agente Decisor (Gestor Final)
            Apresente o parecer curto e direto de cada um dos 6 em seções separadas e termine com o veredito claro.
            """
            res, err = chamar_gemini(client, sys_dt, entrada, 0.2)
            if err: st.error(err); st.stop()
            st.session_state.ata_reuniao = f"DADOS INICIAIS:\n{entrada}\n\nPARECER DO COMITÊ:\n{res}"
            st.session_state.relatorios_individuais = {"modo": "rapido", "texto": res}

    else:
        barra = st.progress(0)
        with st.status("Consultando os 6 agentes independentes...", expanded=True) as status:
            st.write("1/6 - Agente Macroeconômico...")
            r_macro, err = chamar_gemini(client, "Você é o Agente Macroeconômico (juros, câmbio, ciclo global). Seja técnico.", entrada)
            if err: st.error(err); st.stop()
            barra.progress(16)

            st.write("2/6 - Agente Fundamentalista...")
            r_fund, err = chamar_gemini(client, "Você é o Agente Fundamentalista (P/L, LPA, VPA, dividendos, caixa, vantagens competitivas).", entrada)
            if err: st.error(err); st.stop()
            barra.progress(33)

            st.write("3/6 - Agente Técnico...")
            r_tec, err = chamar_gemini(client, "Você é o Agente Técnico de prazos maiores (tendência, médias móveis, suportes, resistências).", entrada)
            if err: st.error(err); st.stop()
            barra.progress(50)

            ata_3 = f"{entrada}\n\nMACRO:\n{r_macro}\n\nFUNDAMENTALISTA:\n{r_fund}\n\nTÉCNICO:\n{r_tec}"
            st.write("4/6 - Advogado do Diabo auditando riscos...")
            r_diabo, err = chamar_gemini(client, "Você é o Advogado do Diabo (Pessimista). Destrua a tese, aponte falhas, riscos ocultos e armadilhas nos relatórios anteriores.", ata_3, 0.4)
            if err: st.error(err); st.stop()
            barra.progress(66)

            ata_4 = f"{ata_3}\n\nADVOGADO DO DIABO:\n{r_diabo}"
            st.write("5/6 - Agente de Gestão de Risco...")
            r_risco, err = chamar_gemini(client, "Você é o Agente de Gestão de Risco. Defina alocação, stop e proteção frente às críticas do Advogado do Diabo.", ata_4)
            if err: st.error(err); st.stop()
            barra.progress(83)

            ata_5 = f"{ata_4}\n\nRISCO:\n{r_risco}"
            st.write("6/6 - Agente Decisor...")
            r_decisor, err = chamar_gemini(client, "Você é o Gestor Decisor. Sintetize o debate, responda ao Advogado do Diabo e dê o veredito final.", ata_5)
            if err: st.error(err); st.stop()
            barra.progress(100)
            status.update(label="Reunião inicial concluída!", state="complete")

        st.session_state.ata_reuniao = f"{ata_5}\n\nVEREDITO DECISOR:\n{r_decisor}"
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
        st.markdown(dados["texto"])
    else:
        st.subheader("⚖️ Veredito do Agente Decisor")
        st.markdown(dados["decisor"])
        aba1, aba2, aba3, aba4, aba5 = st.tabs(["😈 Advogado do Diabo", "🛡️ Risco", "📊 Fundamentalista", "🌍 Macro", "📈 Técnico"])
        with aba1: st.markdown(dados["diabo"])
        with aba2: st.markdown(dados["risco"])
        with aba3: st.markdown(dados["fund"])
        with aba4: st.markdown(dados["macro"])
        with aba5: st.markdown(dados["tec"])

    st.divider()
    st.subheader("💬 Discutir com os Agentes (Mesa Redonda)")


    st.caption("Fale com todos ou chame pelo nome. Ex: 'Advogado do Diabo, qual o pior cenário?' ou 'Risco, quanto devo entrar?'")

    for msg in st.session_state.mensagens_chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    pergunta_usuario = st.chat_input("Faça uma pergunta ou conteste algum agente...")
    if pergunta_usuario:
        st.session_state.mensagens_chat.append({"role": "user", "content": pergunta_usuario})
        with st.chat_message("user"):
            st.markdown(pergunta_usuario)

        with st.chat_message("assistant"):
            with st.spinner("Os agentes estão debatendo sua pergunta..."):
                client = genai.Client(api_key=api_key_ativa)
                historico_txt = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in st.session_state.mensagens_chat[-6:]])

                prompt_mesa = f"""
                Você representa a mesa de 6 agentes de investimentos (Macro, Fundamentalista, Técnico, Advogado do Diabo, Gestão de Risco e Decisor).
                Ata completa da reunião:
                {st.session_state.ata_reuniao}

                Histórico recente do debate:
                {historico_txt}

                Responda à última mensagem do investidor como se fosse uma reunião real.
                - Se o investidor chamou um agente específico, responda incorporando a personalidade dele (comece com o emoji e nome dele em negrito).
                - Se for uma pergunta geral, faça 2 ou 3 agentes relevantes (incluindo sempre o Advogado do Diabo se houver otimismo) debaterem brevemente entre si.
                """

                resposta_chat, err = chamar_gemini(client, prompt_mesa, pergunta_usuario, temperatura=0.4)
                if err:
                    st.error(err)
                else:
                    st.markdown(resposta_chat)
                    st.session_state.mensagens_chat.append({"role": "assistant", "content": resposta_chat})

