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

FEEDS = {
    "InfoMoney Mercados": "https://www.infomoney.com.br/mercados/feed/",
    "InfoMoney Onde Investir": "https://www.infomoney.com.br/onde-investir/feed/",
    "Money Times Mercados": "https://www.moneytimes.com.br/mercados/feed/",
}

# Aplicado ao título, ao link e às etiquetas da notícia
BLOQUEIO = re.compile(
    r"\b(mega[- ]?sena|loterias?|lotof[áa]cil|lotomania|quina|dupla[- ]sena|timemania|"
    r"dia de sorte|super sete|esportes?|futebol|brasileir[ãa]o|libertadores|"
    r"copa do (mundo|brasil)|champions league|campeonato|sele[çc][ãa]o brasileira|"
    r"nba|nfl|f[óo]rmula[- ]1|olimp[íi]adas?|tenista|flamengo|corinthians|palmeiras)\b",
    re.IGNORECASE,
)

# A ordem define o desempate entre categorias
CATEGORIAS = {
    "Dividendos": r"\b(dividendos?|proventos?|jcp|juros sobre (o )?capital|dividend yield|data[- ]com)\b",
    "Petróleo e Commodities": (
        r"\b(petr[óo]leo|petrobras|petr[34]|prio3?|brent|wti|opep|commodit(y|ies)|"
        r"min[ée]rio|vale3|ouro|soja|milho|caf[ée]|celulose|a[çc]o|g[áa]s natural|diesel|gasolina)\b"
    ),
    "Bancos": (
        r"\b(bancos?(?! central)|banc[áa]ri[oa]s?|ita[úu]|itub4|bradesco|bbdc[34]|santander|"
        r"sanb11|banco do brasil|bbas3|btg|nubank|inadimpl[êe]ncia)\b"
    ),
    "Selic e Macroeconomia": (
        r"\b(selic|copom|banco central|juros|infla[çc][ãa]o|ipca|igp-m|pib|c[âa]mbio|d[óo]lar|"
        r"fed|fiscal|focus|tesouro|payroll|desemprego|economia|tarifas?)\b"
    ),
}
EMPRESAS = (
    r"\b([a-z]{4}(3|4|5|6|11)|a[çc][ãa]o|a[çc][õo]es|ibovespa|bolsa|b3|empresas?|lucro|"
    r"preju[íi]zo|balan[çc]o|resultados?|ebitda|receita|ipo|opa|fus[ãa]o|aquisi[çc][ãa]o)\b"
)
ORDEM_CATEGORIAS = [
    "Ações e Empresas", "Selic e Macroeconomia", "Dividendos",
    "Petróleo e Commodities", "Bancos",
]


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


def classificar(titulo, resumo):
    # O título tem prioridade; o resumo só decide se o título não bastar
    for texto in (titulo.lower(), resumo.lower()):
        pontos = {c: len(re.findall(p, texto)) for c, p in CATEGORIAS.items()}
        melhor = max(pontos, key=pontos.get)
        if pontos[melhor]:
            return melhor
        if re.search(EMPRESAS, texto):
            return "Ações e Empresas"
    return None


@st.cache_data(ttl=900, show_spinner=False)
def buscar_noticias():
    noticias, vistos, falhas = [], set(), []
    for fonte, url in FEEDS.items():
        feed = feedparser.parse(url, agent="Mozilla/5.0")
        if not feed.entries:
            falhas.append(fonte)
        for item in feed.entries:
            link = item.get("link", "")
            titulo = html.unescape(item.get("title", "")).strip()
            if not link or not titulo or link in vistos or titulo.lower() in vistos:
                continue
            vistos.update({link, titulo.lower()})
            etiquetas = " ".join(t.get("term") or "" for t in item.get("tags", []))
            if BLOQUEIO.search(f"{titulo} {etiquetas} {link.replace('-', ' ')}"):
                continue
            resumo = html.unescape(re.sub(r"<[^>]+>", "", item.get("summary", ""))).strip()
            # Remove o rodapé "O post ... apareceu primeiro em ..."
            resumo = re.split(r"(O post|The post) ", resumo)[0].strip()
            categoria = classificar(titulo, resumo)
            if categoria is None:
                continue
            data = item.get("published_parsed")
            noticias.append({
                "titulo": titulo,
                "link": link,
                "resumo": resumo,
                "categoria": categoria,
                "fonte": fonte,
                "ordem": time.strftime("%Y%m%d%H%M", data) if data else "",
                "data": time.strftime("%d/%m/%Y %H:%M UTC", data) if data else "",
            })
    if not noticias:
        raise ValueError("Nenhuma notícia retornada")
    return sorted(noticias, key=lambda n: n["ordem"], reverse=True), falhas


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
    st.caption("Dados: Yahoo Finance, InfoMoney e Money Times. Não é recomendação.")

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
    ["Ranking e comparador", "Raio-X e gráfico", "Notícias de mercado"]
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
    busca = st.text_input("Buscar nas notícias", placeholder="Ex.: Petrobras, IPCA").strip().lower()
    try:
        noticias, fontes_com_falha = buscar_noticias()
    except Exception:
        noticias, fontes_com_falha = [], []
        st.error("Os feeds não retornaram notícias. Tente novamente em alguns minutos.")

    if fontes_com_falha:
        st.warning(f"Sem resposta de: {', '.join(fontes_com_falha)}.")
    if busca:
        noticias = [n for n in noticias if busca in f"{n['titulo']} {n['resumo']}".lower()]

    grupos = {c: [n for n in noticias if n["categoria"] == c] for c in ORDEM_CATEGORIAS}
    abas = st.tabs(ORDEM_CATEGORIAS)
    for aba, (categoria, itens) in zip(abas, grupos.items()):
        with aba:
            st.caption(f"{len(itens)} notícia(s)")
            if not itens:
                st.info("Nenhuma notícia nesta categoria agora.")
            for n in itens[:20]:
                st.markdown(f"**[{escapar(n['titulo'])}]({n['link']})**")
                st.caption(f"{n['fonte']} | {n['data']}")
