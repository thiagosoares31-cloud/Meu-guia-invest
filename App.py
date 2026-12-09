import html
import re
import time

import feedparser
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Análise Fundamentalista B3", page_icon="📈", layout="wide")

TICKERS_PADRAO = [
    "PETR4.SA", "VALE3.SA", "ITUB4.SA", "BBAS3.SA", "BBDC4.SA",
    "WEGE3.SA", "TAEE11.SA", "AXIA3.SA", "PRIO3.SA", "RENT3.SA",
    "B3SA3.SA", "SUZB3.SA", "GGBR4.SA", "ABEV3.SA", "EQTL3.SA",
    "SBSP3.SA", "RADL3.SA", "VIVT3.SA", "CMIG4.SA", "SANB11.SA",
]

# chave: (nome, valor que vale nota 0, valor que vale nota 10, peso, formato)
INDICADORES = {
    "trailingPE": ("P/L", 25.0, 6.0, 1.5, "x"),
    "priceToBook": ("P/VP", 5.0, 1.0, 1.0, "x"),
    "enterpriseToEbitda": ("EV/EBITDA", 15.0, 4.0, 1.0, "x"),
    "dividendYield": ("Dividend Yield", 0.0, 0.08, 1.5, "%"),
    "returnOnEquity": ("ROE", 0.0, 0.20, 1.5, "%"),
    "returnOnAssets": ("ROA", 0.0, 0.10, 1.0, "%"),
    "profitMargins": ("Margem Líquida", 0.0, 0.20, 1.0, "%"),
    "ebitdaMargins": ("Margem EBITDA", 0.05, 0.35, 0.5, "%"),
    "debtToEquity": ("Dívida/Patrimônio", 2.0, 0.3, 1.0, "x"),
    "currentRatio": ("Liquidez Corrente", 0.7, 2.0, 0.5, "x"),
}
NAO_SE_APLICA_A_BANCOS = {"enterpriseToEbitda", "ebitdaMargins", "debtToEquity", "currentRatio"}
MINIMO_INDICADORES = 5

SETORES_PT = {
    "Energy": "Petróleo e Gás",
    "Basic Materials": "Materiais Básicos",
    "Financial Services": "Financeiro",
    "Utilities": "Utilidade Pública",
    "Industrials": "Bens Industriais",
    "Consumer Defensive": "Consumo Não Cíclico",
    "Consumer Cyclical": "Consumo Cíclico",
    "Healthcare": "Saúde",
    "Communication Services": "Comunicações",
    "Technology": "Tecnologia",
    "Real Estate": "Imobiliário",
}

FEEDS = [
    "https://www.infomoney.com.br/feed/",
    "https://www.infomoney.com.br/mercados/feed/",
    "https://www.infomoney.com.br/business/feed/",
]

PALAVRAS_CHAVE = {
    "Bancos": ["banco", "bancos", "itaú", "bradesco", "santander", "banco do brasil",
               "bbas3", "itub4", "bbdc4", "sanb11", "crédito", "selic"],
    "Energia": ["energia", "elétrica", "elétricas", "eletrobras", "axia", "taesa",
                "equatorial", "cemig", "aneel", "transmissão"],
    "Petróleo": ["petróleo", "petrobras", "petr4", "prio", "brent", "opep",
                 "combustível", "combustíveis", "gasolina", "diesel"],
    "Varejo": ["varejo", "varejista", "varejistas", "consumo", "magazine luiza",
               "lojas renner", "raia drogasil", "assaí", "carrefour", "vendas"],
}


def numero(valor):
    """Converte para float; devolve None para vazio, texto inválido, NaN ou infinito."""
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return None
    if pd.isna(n) or n in (float("inf"), float("-inf")):
        return None
    return n


@st.cache_data(ttl=3600, show_spinner=False)
def buscar_dados(ticker):
    # Falhas geram exceção e, por isso, não ficam guardadas no cache
    info = yf.Ticker(ticker).info or {}
    preco = numero(info.get("currentPrice")) or numero(info.get("regularMarketPrice"))
    if preco is None:
        raise ValueError(f"Sem cotação para {ticker}")

    dados = {chave: numero(info.get(chave)) for chave in INDICADORES}

    # O Yahoo entrega estes dois em percentual (8.5 significa 8,5%)
    if dados["dividendYield"] is not None:
        dados["dividendYield"] /= 100
    else:
        dados["dividendYield"] = numero(info.get("trailingAnnualDividendYield"))
    if dados["debtToEquity"] is not None:
        dados["debtToEquity"] /= 100

    setor = info.get("sector")
    dados.update({
        "ticker": ticker,
        "nome": info.get("longName") or info.get("shortName") or ticker,
        "preco": preco,
        "setor": SETORES_PT.get(setor, setor or "Não informado"),
        "banco": "bank" in str(info.get("industry", "")).lower(),
    })
    return dados


@st.cache_data(ttl=3600, show_spinner=False)
def buscar_historico(ticker):
    historico = yf.Ticker(ticker).history(period="5y", auto_adjust=True)
    if historico.empty:
        raise ValueError("Histórico vazio")
    return historico


def calcular_nota(dados):
    detalhes, soma, pesos, usados = [], 0.0, 0.0, 0
    for chave, (nome, ruim, bom, peso, formato) in INDICADORES.items():
        valor = dados.get(chave)
        pontos, situacao = None, "Considerado"
        if dados["banco"] and chave in NAO_SE_APLICA_A_BANCOS:
            situacao = "Não se aplica a bancos"
        elif valor is None:
            situacao = "Sem dado"
        else:
            if dados["banco"] and chave == "returnOnAssets":
                ruim, bom = 0.0, 0.02
            negativo_ruim = chave in ("trailingPE", "priceToBook", "enterpriseToEbitda", "debtToEquity")
            if negativo_ruim and valor < 0:
                pontos = 0.0
            else:
                pontos = max(0.0, min(1.0, (valor - ruim) / (bom - ruim))) * 10
            soma += pontos * peso
            pesos += peso
            usados += 1
        detalhes.append({
            "Indicador": nome,
            "Valor": formatar(valor, formato),
            "Nota 0": formatar(ruim, formato),
            "Nota 10": formatar(bom, formato),
            "Peso": peso,
            "Pontos": None if pontos is None else round(pontos, 1),
            "Situação": situacao,
        })
    nota = round(soma / pesos, 1) if usados >= MINIMO_INDICADORES else None
    return nota, usados, detalhes


def formatar(valor, formato):
    if valor is None:
        return "N/D"
    if formato == "%":
        return f"{valor * 100:.1f}%".replace(".", ",")
    return f"{valor:.2f}x".replace(".", ",")


def normalizar(texto):
    ticker = texto.strip().upper()
    if ticker and not ticker.endswith(".SA"):
        ticker += ".SA"
    return ticker


@st.cache_data(ttl=900, show_spinner=False)
def buscar_noticias():
    noticias, vistos = [], set()
    for url in FEEDS:
        feed = feedparser.parse(url, agent="Mozilla/5.0")
        for item in feed.entries:
            link = item.get("link", "")
            if not link or link in vistos:
                continue
            vistos.add(link)
            resumo = html.unescape(re.sub(r"<[^>]+>", "", item.get("summary", "")))
            data = item.get("published_parsed")
            noticias.append({
                "titulo": html.unescape(item.get("title", "Sem título")),
                "link": link,
                "resumo": resumo.strip(),
                "ordem": time.strftime("%Y%m%d%H%M", data) if data else "",
                "data": time.strftime("%d/%m/%Y %H:%M UTC", data) if data else "",
            })
    if not noticias:
        raise ValueError("Nenhuma notícia retornada")
    return sorted(noticias, key=lambda n: n["ordem"], reverse=True)


def escapar(texto):
    return re.sub(r"([\\`*_\[\]$<>#])", r"\\\1", texto)


# Barra lateral
if "tickers" not in st.session_state:
    st.session_state.tickers = TICKERS_PADRAO.copy()

with st.sidebar:
    st.header("Carteira analisada")
    with st.form("novo_ticker", clear_on_submit=True):
        entrada = st.text_input("Adicionar tickers", placeholder="Ex.: ITSA4, BBSE3")
        enviado = st.form_submit_button("Adicionar")
    if enviado:
        for ticker in filter(None, map(normalizar, re.split(r"[,;\s]+", entrada))):
            if ticker in st.session_state.tickers:
                st.info(f"{ticker} já está na lista.")
                continue
            try:
                buscar_dados(ticker)
                st.session_state.tickers.append(ticker)
                st.success(f"{ticker} adicionado.")
            except Exception:
                st.error(f"Não encontrei {ticker}. Confira o código ou tente mais tarde.")

    remover = st.multiselect("Remover tickers", st.session_state.tickers)
    if st.button("Remover selecionados") and remover:
        st.session_state.tickers = [t for t in st.session_state.tickers if t not in remover]
        st.rerun()
    if st.button("Atualizar dados"):
        st.cache_data.clear()
        st.rerun()
    st.caption("Dados: Yahoo Finance e InfoMoney. Conteúdo educacional, não é recomendação.")

st.title("📈 Análise Fundamentalista B3")

resultados, falhas = {}, []
barra = st.progress(0.0, text="Carregando dados...")
total = len(st.session_state.tickers)
for i, ticker in enumerate(st.session_state.tickers, start=1):
    try:
        dados = buscar_dados(ticker)
        nota, usados, detalhes = calcular_nota(dados)
        resultados[ticker] = {**dados, "nota": nota, "usados": usados, "detalhes": detalhes}
    except Exception:
        falhas.append(ticker)
    barra.progress(i / total, text=f"Carregando {ticker}...")
barra.empty()

if falhas:
    st.warning(f"Sem dados no momento: {', '.join(falhas)}. Use 'Atualizar dados' em alguns minutos.")

aba_ranking, aba_raiox, aba_noticias = st.tabs(
    ["Ranking e comparador", "Raio-X e gráfico", "Notícias por setor"]
)

with aba_ranking:
    if not resultados:
        st.info("Nenhuma ação carregada.")
    else:
        linhas = []
        for ticker, r in resultados.items():
            linha = {
                "Ticker": ticker.replace(".SA", ""),
                "Setor": r["setor"],
                "Cotação": r["preco"],
                "Nota": r["nota"],
                "Cobertura": f"{r['usados']}/{6 if r['banco'] else 10}",
            }
            for chave, (nome, _, _, _, formato) in INDICADORES.items():
                valor = r[chave]
                if valor is not None and formato == "%":
                    valor *= 100
                linha[nome] = valor
            linhas.append(linha)
        tabela = pd.DataFrame(linhas)
        numericas = ["Cotação", "Nota"] + [v[0] for v in INDICADORES.values()]
        tabela[numericas] = tabela[numericas].apply(pd.to_numeric, errors="coerce")

        col1, col2 = st.columns(2)
        ordem = col1.selectbox(
            "Ordenar por", ["Melhor Nota", "Mais Baratas (Menor P/L)", "Maiores Dividendos"]
        )
        setores = col2.multiselect("Filtrar por setor", sorted(tabela["Setor"].unique()))
        if setores:
            tabela = tabela[tabela["Setor"].isin(setores)]

        if ordem == "Melhor Nota":
            tabela = tabela.sort_values("Nota", ascending=False, na_position="last")
        elif ordem == "Maiores Dividendos":
            tabela = tabela.sort_values("Dividend Yield", ascending=False, na_position="last")
        else:
            tabela = tabela.sort_values(
                "P/L", key=lambda s: s.where(s > 0), na_position="last"
            )

        config = {
            "Cotação": st.column_config.NumberColumn("Cotação (R$)", format="%.2f"),
            "Nota": st.column_config.ProgressColumn(
                "Nota", min_value=0, max_value=10, format="%.1f"
            ),
        }
        for nome, _, _, _, formato in INDICADORES.values():
            config[nome] = st.column_config.NumberColumn(
                format="%.1f%%" if formato == "%" else "%.2f"
            )
        st.dataframe(tabela, column_config=config, hide_index=True, width="stretch")
        st.download_button(
            "Baixar CSV",
            tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
            "ranking_b3.csv",
            "text/csv",
        )

    with st.expander("Como a nota é calculada"):
        st.write(
            "Cada indicador recebe de 0 a 10 pontos, em escala linear entre os limites abaixo. "
            "A nota final é a média ponderada dos indicadores disponíveis. "
            f"Com menos de {MINIMO_INDICADORES} indicadores, a ação fica sem nota. "
            "P/L, P/VP, EV/EBITDA e Dívida/Patrimônio negativos valem zero. "
            "Bancos usam 6 indicadores e ROA com nota máxima em 2%."
        )
        st.table(pd.DataFrame([
            {"Indicador": n, "Nota 0": formatar(a, f), "Nota 10": formatar(b, f), "Peso": p}
            for n, a, b, p, f in INDICADORES.values()
        ]))

with aba_raiox:
    if not resultados:
        st.info("Nenhuma ação carregada.")
    else:
        escolhido = st.selectbox(
            "Escolha a ação",
            list(resultados),
            format_func=lambda t: f"{t.replace('.SA', '')} - {resultados[t]['nome']}",
        )
        r = resultados[escolhido]
        c1, c2, c3 = st.columns(3)
        c1.metric("Cotação", f"R$ {r['preco']:.2f}".replace(".", ","))
        c2.metric("Nota", "Sem nota" if r["nota"] is None else f"{r['nota']:.1f} / 10")
        c3.metric("Setor", r["setor"])

        try:
            fechamento = buscar_historico(escolhido)["Close"].dropna()
            variacao = (fechamento.iloc[-1] / fechamento.iloc[0] - 1) * 100
            figura = go.Figure(go.Scatter(x=fechamento.index, y=fechamento, mode="lines"))
            figura.update_layout(
                title=f"Preço ajustado, até 5 anos ({variacao:+.1f}%)",
                yaxis_title="R$",
                hovermode="x unified",
                xaxis_rangeslider_visible=True,
                height=450,
            )
            st.plotly_chart(figura, width="stretch")
        except Exception:
            st.warning("Não foi possível carregar o histórico agora.")

        st.subheader("Pontuação por indicador")
        detalhes = pd.DataFrame(r["detalhes"])
        pontuados = detalhes.dropna(subset=["Pontos"])
        if not pontuados.empty:
            barras = go.Figure(go.Bar(
                x=pontuados["Pontos"], y=pontuados["Indicador"],
                orientation="h", text=pontuados["Pontos"],
            ))
            barras.update_layout(
                xaxis_range=[0, 11], yaxis_autorange="reversed", height=400
            )
            st.plotly_chart(barras, width="stretch")
        st.dataframe(detalhes, hide_index=True, width="stretch")

with aba_noticias:
    col1, col2 = st.columns(2)
    filtro = col1.selectbox("Setor", ["Todos"] + list(PALAVRAS_CHAVE))
    busca = col2.text_input("Palavra-chave (opcional)").strip().lower()
    try:
        noticias = buscar_noticias()
    except Exception:
        noticias = []
        st.error("O feed do InfoMoney não respondeu. Tente novamente em alguns minutos.")

    if filtro != "Todos":
        padrao = r"\b(" + "|".join(map(re.escape, PALAVRAS_CHAVE[filtro])) + r")\b"
        noticias = [
            n for n in noticias
            if re.search(padrao, f"{n['titulo']} {n['resumo']}".lower())
        ]
    if busca:
        noticias = [n for n in noticias if busca in f"{n['titulo']} {n['resumo']}".lower()]

    if not noticias:
        st.info("Nenhuma manchete encontrada com esse filtro.")
    for n in noticias[:30]:
        st.markdown(f"**[{escapar(n['titulo'])}]({n['link']})**")
        st.caption(n["data"])
