import html
import re
import time
from urllib.parse import quote

import feedparser
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Análise Fundamentalista B3", page_icon="📈", layout="wide")

ESTILO_VERDE = "background-color: rgba(0, 230, 118, 0.16); color: #4ADE80; font-weight: bold"

CSS_CABECALHO = """
<style>
.block-container { padding-top: 2.5rem !important; }
.topo {
	display: flex; align-items: center; gap: 10px;
	padding: 28px 0 10px 0; margin-bottom: 8px;
	border-bottom: 1px solid rgba(250, 204, 21, 0.28);
	font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
.topo .marca {
	background: #FACC15; color: #09090B; font-weight: 800; font-size: 0.78rem;
	padding: 2px 7px; border-radius: 4px; letter-spacing: 0.04em;
}
.topo .nome {
	color: #E4E4E7; font-size: 1rem; font-weight: 600; letter-spacing: 0.01em;
}
.topo .info {
	margin-left: auto; color: #71717A; font-size: 0.68rem;
	letter-spacing: 0.08em; text-transform: uppercase; white-space: nowrap;
}
.topo .ponto {
	display: inline-block; width: 6px; height: 6px; border-radius: 50%;
	background: #00E676; margin-right: 5px; vertical-align: middle;
}
</style>
<div class="topo">
	<span class="marca">B3</span>
	<span class="nome">Análise Fundamentalista</span>
	<span class="info"><span class="ponto"></span>Yahoo Finance</span>
</div>
"""


def cabecalho():
	st.markdown(CSS_CABECALHO, unsafe_allow_html=True)


TICKERS_PADRAO = [
	"PETR4.SA", "VALE3.SA", "ITUB4.SA", "BBAS3.SA", "BBDC4.SA",
	"WEGE3.SA", "TAEE11.SA", "AXIA3.SA", "PRIO3.SA", "RENT3.SA",
	"B3SA3.SA", "SUZB3.SA", "GGBR4.SA", "ABEV3.SA", "EQTL3.SA",
	"SBSP3.SA", "RADL3.SA", "VIVT3.SA", "CMIG4.SA", "SANB11.SA",
	"ITSA4.SA", "BBSE3.SA", "CSAN3.SA", "LREN3.SA", "MGLU3.SA",
	"HAPV3.SA", "RAIL3.SA", "CPLE3.SA", "CSNA3.SA", "USIM5.SA",
	"KLBN11.SA", "EMBJ3.SA", "HYPE3.SA", "TOTS3.SA", "ASAI3.SA",
	"GOAU4.SA", "MULT3.SA", "CYRE3.SA", "RDOR3.SA", "FLRY3.SA",
	"UGPA3.SA", "VBBR3.SA", "CMIN3.SA", "TIMS3.SA", "EGIE3.SA",
	"ISAE4.SA", "ALOS3.SA", "SMTO3.SA", "ENEV3.SA", "BRAP4.SA",
]
FIIS_PADRAO = [
	"MXRF11.SA", "HGLG11.SA", "XPML11.SA", "KNCR11.SA", "BTLG11.SA", "VISC11.SA",
	"XPLG11.SA", "IRIM11.SA", "CPTS11.SA", "KNRI11.SA", "BTHF11.SA", "RZTR11.SA",
]

# chave: (nome, valor da nota 0, valor da nota 10, peso, formato)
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
NAO_BANCOS = {"enterpriseToEbitda", "ebitdaMargins", "debtToEquity", "currentRatio"}
MENOR_MELHOR = {"trailingPE", "priceToBook", "enterpriseToEbitda", "debtToEquity"}

SETORES_PT = {
	"Energy": "Petróleo e Gás", "Basic Materials": "Materiais Básicos",
	"Financial Services": "Financeiro", "Utilities": "Utilidade Pública",
	"Industrials": "Bens Industriais", "Consumer Defensive": "Consumo Não Cíclico",
	"Consumer Cyclical": "Consumo Cíclico", "Healthcare": "Saúde",
	"Communication Services": "Comunicações", "Technology": "Tecnologia",
	"Real Estate": "Imobiliário",
}


def numero(valor):
	try:
		n = float(valor)
	except (TypeError, ValueError):
		return None
	if pd.isna(n) or n in (float("inf"), float("-inf")):
		return None
	return n


def formatar(valor, formato):
	if valor is None or pd.isna(valor):
		return "N/D"
	if formato == "%":
		return f"{valor * 100:.1f}%".replace(".", ",")
	return f"{valor:.2f}x".replace(".", ",")


def brl(valor):
	if valor is None or pd.isna(valor):
		return "N/D"
	return "R$ " + f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def normalizar(texto):
	ticker = texto.strip().upper()
	if ticker and not ticker.endswith(".SA"):
		ticker += ".SA"
	return ticker


@st.cache_data(ttl=3600, show_spinner=False)
def buscar_dados(ticker):
	info = yf.Ticker(ticker).info or {}
	preco = numero(info.get("currentPrice")) or numero(info.get("regularMarketPrice"))
	if preco is None:
		raise ValueError(f"Sem cotação para {ticker}")
	dados = {chave: numero(info.get(chave)) for chave in INDICADORES}
	# O Yahoo entrega estes dois em percentual
	if dados["dividendYield"] is not None:
		dados["dividendYield"] /= 100
	else:
		dados["dividendYield"] = numero(info.get("trailingAnnualDividendYield"))
	if dados["debtToEquity"] is not None:
		dados["debtToEquity"] /= 100
	setor = info.get("sector")
	dados.update({
		"nome": info.get("longName") or info.get("shortName") or ticker,
		"preco": preco,
		"lpa": numero(info.get("trailingEps")),
		"vpa": numero(info.get("bookValue")),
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


def dividendos_12m(ticker):
	try:
		historico = buscar_historico(ticker)
		corte = pd.Timestamp.now(tz=historico.index.tz) - pd.Timedelta(days=365)
		return numero(historico.loc[historico.index >= corte, "Dividends"].sum())
	except Exception:
		return None


def calcular_nota(dados):
	detalhes, soma, pesos, usados = [], 0.0, 0.0, 0
	for chave, (nome, ruim, bom, peso, formato) in INDICADORES.items():
		valor, pontos, situacao = dados.get(chave), None, "Considerado"
		if dados["banco"] and chave in NAO_BANCOS:
			situacao = "Não se aplica a bancos"
		elif valor is None:
			situacao = "Sem dado"
		else:
			if dados["banco"] and chave == "returnOnAssets":
				bom = 0.02
			if chave in MENOR_MELHOR and valor < 0:
				pontos = 0.0
			else:
				pontos = max(0.0, min(1.0, (valor - ruim) / (bom - ruim))) * 10
			soma += pontos * peso
			pesos += peso
			usados += 1
		detalhes.append({
			"Indicador": nome, "Valor": formatar(valor, formato),
			"Nota 0": formatar(ruim, formato), "Nota 10": formatar(bom, formato),
			"Peso": peso, "Pontos": None if pontos is None else round(pontos, 1),
			"Situação": situacao,
		})
	nota = round(soma / pesos, 1) if usados >= 5 else None
	return nota, usados, detalhes


def carregar_acoes(tickers):
	resultados, falhas = {}, []
	barra = st.progress(0.0, text="Carregando dados...")
	for i, ticker in enumerate(tickers, start=1):
		try:
			dados = buscar_dados(ticker)
			nota, usados, detalhes = calcular_nota(dados)
			resultados[ticker] = {**dados, "nota": nota, "usados": usados, "detalhes": detalhes}
		except Exception:
			falhas.append(ticker)
		barra.progress(i / len(tickers), text=f"Carregando {ticker}...")
	barra.empty()
	if falhas:
		st.warning(f"Sem dados no momento: {', '.join(falhas)}.")
	return resultados


def barra_lateral():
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
					st.error(f"Não encontrei {ticker}.")
		remover = st.multiselect("Remover tickers", st.session_state.tickers)
		if st.button("Remover selecionados") and remover:
			st.session_state.tickers = [t for t in st.session_state.tickers if t not in remover]
			st.rerun()
		if st.button("Atualizar dados"):
			st.cache_data.clear()
			st.rerun()
		st.caption("Dados: Yahoo Finance e Money Times. Não é recomendação.")


CSS_RANKING = """
<style>
.rank-caixa { overflow-x: auto; margin-bottom: 8px; }
.rank { width: 100%; border-collapse: collapse; }
.rank th {
	color: #00E676; font-size: 0.72rem; font-weight: 800; letter-spacing: 0.08em;
	text-transform: uppercase; text-align: left; padding: 8px 6px;
	border-bottom: 1px solid rgba(0, 230, 118, 0.35); white-space: nowrap;
}
.rank td { padding: 9px 6px; border-bottom: 1px solid #27272A; vertical-align: middle; }
.rank .tk { color: #FFFFFF; font-size: 16px; font-weight: 700; white-space: nowrap; }
.rank .st { color: #D4D4D8; font-size: 13px; }
.rank .cot { color: #E4E4E7; font-size: 14px; white-space: nowrap; }
.rank .nota { display: flex; align-items: center; gap: 8px; }
.rank .trilho {
	width: 64px; height: 8px; background: #27272A; border-radius: 4px; overflow: hidden;
	flex: none;
}
.rank .barra { height: 100%; border-radius: 4px; }
.rank .num { font-size: 15px; font-weight: 800; min-width: 28px; }
.rank .nd { color: #71717A; font-size: 13px; }
</style>
"""


def cor_nota(nota):
	if nota >= 7:
		return "#00E676"
	if nota >= 5:
		return "#FACC15"
	return "#EF4444"


def html_ranking(tabela):
	linhas = []
	for linha in tabela.to_dict("records"):
		nota = linha["Nota"]
		if pd.isna(nota):
			celula_nota = '<span class="nd">N/D</span>'
		else:
			cor = cor_nota(nota)
			celula_nota = (
				f'<div class="nota"><div class="trilho"><div class="barra" '
				f'style="width:{nota * 10:.0f}%;background:{cor}"></div></div>'
				f'<span class="num" style="color:{cor}">{f"{nota:.1f}".replace(".", ",")}</span></div>'
			)
		linhas.append(
			f'<tr><td class="tk">{html.escape(str(linha["Ticker"]))}</td>'
			f'<td class="st">{html.escape(str(linha["Setor"]))}</td>'
			f'<td class="cot">{brl(linha["Cotação"])}</td>'
			f'<td>{celula_nota}</td></tr>'
		)
	return (
		'<div class="rank-caixa"><table class="rank"><thead><tr>'
		"<th>Ticker</th><th>Setor</th><th>Cotação</th><th>Nota</th>"
		"</tr></thead><tbody>" + "".join(linhas) + "</tbody></table></div>"
	)


def aba_ranking(resultados):
	if not resultados:
		st.info("Nenhuma ação carregada.")
		return
	linhas = []
	for ticker, r in resultados.items():
		linha = {
			"Ticker": ticker.replace(".SA", ""), "Setor": r["setor"],
			"Cotação": r["preco"], "Nota": r["nota"],
			"Cobertura": f"{r['usados']}/{6 if r['banco'] else 10}",
		}
		for chave, (nome, _, _, _, formato) in INDICADORES.items():
			valor = r[chave]
			linha[nome] = valor * 100 if valor is not None and formato == "%" else valor
		linhas.append(linha)
	tabela = pd.DataFrame(linhas)
	numericas = ["Cotação", "Nota"] + [v[0] for v in INDICADORES.values()]
	tabela[numericas] = tabela[numericas].apply(pd.to_numeric, errors="coerce")

	col1, col2 = st.columns(2)
	ordem = col1.selectbox("Ordenar por", ["Melhor Nota", "Menor P/L", "Maiores Dividendos"])
	setores = col2.multiselect("Filtrar por setor", sorted(tabela["Setor"].unique()))
	if setores:
		tabela = tabela[tabela["Setor"].isin(setores)]
	if ordem == "Menor P/L":
		tabela = tabela.sort_values("P/L", key=lambda s: s.where(s > 0), na_position="last")
	else:
		coluna = "Nota" if ordem == "Melhor Nota" else "Dividend Yield"
		tabela = tabela.sort_values(coluna, ascending=False, na_position="last")

	st.markdown(CSS_RANKING + html_ranking(tabela), unsafe_allow_html=True)
	with st.expander("Ver todos os indicadores"):
		config = {
			"Cotação": st.column_config.NumberColumn("Cotação (R$)", format="%.2f"),
			"Nota": st.column_config.ProgressColumn("Nota", min_value=0, max_value=10, format="%.1f"),
		}
		for nome, _, _, _, formato in INDICADORES.values():
			config[nome] = st.column_config.NumberColumn(format="%.1f%%" if formato == "%" else "%.2f")
		st.dataframe(tabela, column_config=config, hide_index=True, width="stretch")
	st.download_button(
		"Baixar CSV", tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
		"ranking_b3.csv", "text/csv",
	)
	st.caption(
		"Nota: média ponderada dos indicadores disponíveis (mínimo de 5). "
		"Os limites e pesos aparecem no Raio-X. Bancos usam 6 indicadores."
	)


def aba_raiox(resultados):
	if not resultados:
		st.info("Nenhuma ação carregada.")
		return
	escolhido = st.selectbox(
		"Escolha a ação", list(resultados),
		format_func=lambda t: f"{t.replace('.SA', '')} - {resultados[t]['nome']}",
	)
	r = resultados[escolhido]
	c1, c2, c3 = st.columns(3)
	c1.metric("Cotação", brl(r["preco"]))
	c2.metric("Nota", "Sem nota" if r["nota"] is None else f"{r['nota']:.1f} / 10")
	c3.metric("Setor", r["setor"])
	try:
		fechamento = buscar_historico(escolhido)["Close"].dropna()
		variacao = (fechamento.iloc[-1] / fechamento.iloc[0] - 1) * 100
		figura = go.Figure(go.Scatter(x=fechamento.index, y=fechamento, mode="lines"))
		figura.update_layout(
			title=f"Preço ajustado, até 5 anos ({variacao:+.1f}%)",
			yaxis_title="R$", hovermode="x unified", height=420,
		)
		st.plotly_chart(figura, width="stretch")
	except Exception:
		st.warning("Não foi possível carregar o histórico agora.")
	st.subheader("Pontuação por indicador")
	st.dataframe(pd.DataFrame(r["detalhes"]), hide_index=True, width="stretch")


def aba_preco_teto(resultados):
	if not resultados:
		st.info("Nenhuma ação carregada.")
		return
	linhas = []
	with st.spinner("Somando dividendos dos últimos 12 meses..."):
		for ticker, r in resultados.items():
			preco, lpa, vpa = r["preco"], r["lpa"], r["vpa"]
			dividendo = dividendos_12m(ticker)
			barsi = dividendo / 0.06 if dividendo and dividendo > 0 else None
			graham = None
			if lpa is not None and vpa is not None and lpa > 0 and vpa > 0:
				graham = (22.5 * lpa * vpa) ** 0.5
			linhas.append({
				"Ticker": ticker.replace(".SA", ""), "Cotação": preco,
				"Dividendo 12m": dividendo, "Teto Barsi": barsi,
				"Margem Barsi (%)": (barsi - preco) / barsi * 100 if barsi else None,
				"LPA": lpa, "VPA": vpa, "Valor Graham": graham,
				"Margem Graham (%)": (graham - preco) / graham * 100 if graham else None,
			})
	tabela = pd.DataFrame(linhas)
	numericas = [c for c in tabela.columns if c != "Ticker"]
	tabela[numericas] = tabela[numericas].apply(pd.to_numeric, errors="coerce")

	def destacar(linha):
		estilos = pd.Series("", index=linha.index)
		for justo, margem in [("Teto Barsi", "Margem Barsi (%)"),
			("Valor Graham", "Margem Graham (%)")]:
			if pd.notna(linha[margem]) and linha[margem] > 0:
				estilos[[justo, margem]] = ESTILO_VERDE
		return estilos

	estilo = tabela.style.apply(destacar, axis=1).format(
		"{:.2f}", subset=numericas, na_rep="N/D"
	)
	st.dataframe(estilo, hide_index=True, width="stretch")
	st.caption(
		"Margem = (preço justo - cotação) / preço justo. Verde: cotação abaixo do preço calculado. "
		"Dividendos extraordinários podem inflar o teto de Barsi."
	)


def aba_batalha(resultados):
	escolhidas = st.multiselect(
		"Escolha 2 ou 3 ações", list(resultados), default=list(resultados)[:2],
		max_selections=3, format_func=lambda t: t.replace(".SA", ""),
	)
	if len(escolhidas) < 2:
		st.info("Selecione pelo menos 2 ações.")
		return
	anos = st.radio("Período", [1, 3, 5], horizontal=True,
		format_func=lambda a: f"{a} ano" + ("s" if a > 1 else ""))
	series = {}
	for ticker in escolhidas:
		try:
			serie = buscar_historico(ticker)["Close"].dropna()
			series[ticker.replace(".SA", "")] = serie
		except Exception:
			st.warning(f"Sem histórico para {ticker}.")
	if series:
		precos = pd.DataFrame(series).sort_index()
		corte = pd.Timestamp.now(tz=precos.index.tz) - pd.DateOffset(years=anos)
		precos = precos[precos.index >= corte].ffill().dropna()
		if not precos.empty:
			retorno = (precos / precos.iloc[0] - 1) * 100
			figura = go.Figure()
			for nome in retorno:
				figura.add_trace(go.Scatter(x=retorno.index, y=retorno[nome], name=nome))
			figura.update_layout(yaxis_title="Variação acumulada (%)",
				hovermode="x unified", height=420, legend_orientation="h")
			st.plotly_chart(figura, width="stretch")

	nomes = [t.replace(".SA", "") for t in escolhidas]
	criterios = [("nota", "Nota", "x")] + [(c, v[0], v[4]) for c, v in INDICADORES.items()]
	textos, estilos = [], []
	for chave, rotulo, formato in criterios:
		valores = []
		for t in escolhidas:
			r = resultados[t]
			valores.append(None if r["banco"] and chave in NAO_BANCOS else r[chave])
		validos = [v for v in valores if v is not None]
		if chave in MENOR_MELHOR:
			validos = [v for v in validos if v > 0 or (chave == "debtToEquity" and v == 0)]
		melhor = None
		if len(validos) >= 2:
			melhor = min(validos) if chave in MENOR_MELHOR else max(validos)
		if chave == "nota":
			textos.append(["N/D" if v is None else f"{v:.1f}" for v in valores])
		else:
			textos.append([formatar(v, formato) for v in valores])
		estilos.append([
			ESTILO_VERDE if melhor is not None and v == melhor else "" for v in valores
		])
	indice = [c[1] for c in criterios]
	tabela = pd.DataFrame(textos, index=indice, columns=nomes)
	cores = pd.DataFrame(estilos, index=indice, columns=nomes)
	st.dataframe(tabela.style.apply(lambda _: cores, axis=None), width="stretch")
	st.caption("Verde indica o melhor valor em cada critério.")


@st.cache_data(ttl=600, show_spinner=False)
def buscar_intraday(ticker):
	dados = yf.Ticker(ticker).history(period="5d", interval="15m")
	dados = dados.dropna(subset=["Close"])
	if dados.empty:
		raise ValueError("Sem dados intradiários")
	return dados


def calcular_rsi(precos, periodos=14):
	delta = precos.diff()
	ganho = delta.clip(lower=0).ewm(alpha=1 / periodos, adjust=False,
		min_periods=periodos).mean()
	perda = (-delta.clip(upper=0)).ewm(alpha=1 / periodos, adjust=False,
		min_periods=periodos).mean()
	return 100 - 100 / (1 + ganho / perda)


def analisar_intraday(ticker):
	dados = buscar_intraday(ticker)
	fechamento, ultimo = dados["Close"], dados.index[-1]
	hoje = dados[dados.index.date == ultimo.date()]
	antes = dados[dados.index.date < ultimo.date()]
	variacao, volume_relativo = None, None
	if not antes.empty:
		variacao = (fechamento.iloc[-1] / antes["Close"].iloc[-1] - 1) * 100
		# Compara o volume de hoje com os dias anteriores até o mesmo horário
		mesmo_horario = antes[antes.index.time <= ultimo.time()]
		media = mesmo_horario["Volume"].groupby(mesmo_horario.index.date).sum().mean()
		if pd.notna(media) and media > 0:
			volume_relativo = hoje["Volume"].sum() / media
	rsi = numero(calcular_rsi(fechamento).iloc[-1])
	ema9 = fechamento.ewm(span=9, adjust=False).mean().iloc[-1]
	ema21 = fechamento.ewm(span=21, adjust=False).mean().iloc[-1]
	if rsi is None:
		sinal = "Sem dado"
	elif rsi < 30:
		sinal = "Sobrevendido (IFR < 30)"
	elif rsi > 70:
		sinal = "Sobrecomprado (IFR > 70)"
	else:
		sinal = "Neutro"
	return {
		"Ticker": ticker.replace(".SA", ""), "Último": fechamento.iloc[-1],
		"Variação dia (%)": variacao, "Volume relativo": volume_relativo,
		"IFR 14": rsi, "EMA 9": ema9, "EMA 21": ema21,
		"Médias": "EMA 9 acima" if ema9 > ema21 else "EMA 9 abaixo",
		"Classificação": sinal,
		"Último candle": ultimo.strftime("%d/%m %H:%M"),
	}


def aba_daytrade(tickers):
	st.caption("Candles de 15 minutos. Os dados do Yahoo podem estar atrasados: "
		"confira o preço na corretora antes de enviar qualquer ordem.")
	linhas = []
	with st.spinner("Lendo dados intradiários..."):
		for ticker in tickers:
			try:
				linhas.append(analisar_intraday(ticker))
			except Exception:
				continue
	if linhas:
		tabela = pd.DataFrame(linhas)
		config = {c: st.column_config.NumberColumn(format="%.2f") for c in
			["Último", "Variação dia (%)", "Volume relativo", "IFR 14", "EMA 9", "EMA 21"]}
		st.dataframe(tabela, column_config=config, hide_index=True, width="stretch")
	else:
		st.warning("Sem dados intradiários no momento.")

	st.subheader("Calculadora de posição (compra)")
	c1, c2 = st.columns(2)
	capital = c1.number_input("Capital Total (R$)", min_value=0.0, value=10000.0, step=500.0)
	risco = c2.number_input("Risco Máximo (R$)", min_value=0.0, value=100.0, step=10.0)
	entrada = c1.number_input("Preço de Entrada", min_value=0.0, value=30.0, step=0.01)
	stop = c2.number_input("Preço de Stop Loss", min_value=0.0, value=29.0, step=0.01)
	if entrada <= 0 or stop <= 0 or stop >= entrada:
		st.error("Na compra, o stop deve ser maior que zero e menor que a entrada.")
		return
	distancia = entrada - stop
	por_risco = int(risco / distancia + 1e-9)
	por_capital = int(capital / entrada + 1e-9)
	quantidade = min(por_risco, por_capital)
	if por_capital < por_risco:
		st.info("A quantidade foi limitada pelo capital disponível.")
	m1, m2, m3 = st.columns(3)
	m1.metric("Quantidade de ações", quantidade)
	m2.metric("Valor da posição", brl(quantidade * entrada))
	m3.metric("Perda no stop", brl(quantidade * distancia))
	g1, g2 = st.columns(2)
	for coluna, multiplo in [(g1, 2), (g2, 3)]:
		coluna.metric(f"Alvo {multiplo}:1", brl(entrada + multiplo * distancia))
		coluna.caption(f"Ganho bruto: {brl(quantidade * distancia * multiplo)}")
	st.caption("Não inclui custos, impostos ou deslizamento: a perda real pode ser maior. "
		"Quantidades fora de múltiplos de 100 usam o mercado fracionário.")


def aba_fiis():
	if "fiis" not in st.session_state:
		st.session_state.fiis = FIIS_PADRAO.copy()
	with st.form("novo_fii", clear_on_submit=True):
		entrada = st.text_input("Adicionar FII", placeholder="Ex.: HGRU11")
		enviado = st.form_submit_button("Adicionar fundo")
	if enviado and entrada.strip():
		novo = normalizar(entrada)
		try:
			buscar_dados(novo)
			if novo not in st.session_state.fiis:
				st.session_state.fiis.append(novo)
		except Exception:
			st.error(f"Não encontrei {novo}.")

	linhas = []
	with st.spinner("Carregando fundos..."):
		for ticker in st.session_state.fiis:
			try:
				dados = buscar_dados(ticker)
			except Exception:
				continue
			preco, pvp = dados["preco"], dados["priceToBook"]
			if pvp is None and dados["vpa"] and dados["vpa"] > 0:
				pvp = preco / dados["vpa"]
			dividendos = dividendos_12m(ticker)
			linhas.append({
				"FII": ticker.replace(".SA", ""), "Cotação": preco, "P/VP": pvp,
				"Dividend Yield (%)": None if dividendos is None
				else dividendos / preco * 100,
			})
	if not linhas:
		st.warning("Sem dados de FIIs no momento.")
		return
	tabela = pd.DataFrame(linhas)
	numericas = ["Cotação", "P/VP", "Dividend Yield (%)"]
	tabela[numericas] = tabela[numericas].apply(pd.to_numeric, errors="coerce")
	estilo = tabela.style.apply(
		lambda s: [ESTILO_VERDE if pd.notna(v) and 0 < v < 1 else "" for v in s],
		subset=["P/VP"],
	).format("{:.2f}", subset=numericas, na_rep="N/D")
	st.dataframe(estilo, hide_index=True, width="stretch")
	st.caption("Verde: P/VP abaixo de 1,00. O Yahoo costuma falhar no P/VP de FIIs; "
		"confira no relatório do fundo.")

	fundo = st.selectbox("Gráfico de 1 ano do fundo", st.session_state.fiis,
		format_func=lambda t: t.replace(".SA", ""))
	try:
		historico = buscar_historico(fundo)
		corte = pd.Timestamp.now(tz=historico.index.tz) - pd.DateOffset(years=1)
		serie = historico.loc[historico.index >= corte, "Close"]
		figura = go.Figure(go.Scatter(x=serie.index, y=serie, mode="lines"))
		figura.update_layout(yaxis_title="R$ (ajustado)", height=380)
		st.plotly_chart(figura, width="stretch")
	except Exception:
		st.warning("Sem histórico para este fundo.")


FEED_MONEYTIMES = "https://www.moneytimes.com.br/mercados/feed/"
BLOQUEIO = (r"\b(mega[- ]?sena|loterias?|lotof[áa]cil|lotomania|quina|timemania|esportes?|"
	r"futebol|brasileir[ãa]o|libertadores|copa do (mundo|brasil)|campeonato|"
	r"nba|nfl|f[óo]rmula[- ]1|olimp[íi]adas?)\b")
FILTROS = {
	"Bancos": r"\b(bancos?(?! central)|ita[úu]|bradesco|santander|banco do brasil|btg|nubank)\b",
	"Energia": r"\b(energia|el[ée]tric[ao]s?|axia|taesa|equatorial|cemig|aneel)\b",
	"Petróleo e Commodities": (r"\b(petr[óo]leo|petrobras|prio|brent|opep|commodit(y|ies)|"
		r"min[ée]rio|vale3|ouro|soja|celulose)\b"),
	"Varejo": r"\b(varejo|varejistas?|magazine luiza|renner|raia drogasil|assa[íi])\b",
	"Dividendos": r"\b(dividendos?|proventos?|jcp|juros sobre (o )?capital)\b",
	"Selic e Macroeconomia": (r"\b(selic|copom|banco central|juros|infla[çc][ãa]o|ipca|pib|"
		r"d[óo]lar|c[âa]mbio|fed|fiscal)\b"),
	"Ações e Empresas": (r"\b([a-z]{4}(3|4|5|6|11)|a[çc][ãa]o|a[çc][õo]es|ibovespa|bolsa|"
		r"empresas?|lucro|balan[çc]o)\b"),
}


@st.cache_data(ttl=900, show_spinner=False)
def buscar_noticias():
	feed = feedparser.parse(FEED_MONEYTIMES, agent="Mozilla/5.0")
	noticias = []
	for item in feed.entries:
		titulo = html.unescape(item.get("title", "")).strip()
		link = item.get("link", "")
		if not titulo or not link:
			continue
		if re.search(BLOQUEIO, f"{titulo} {link.replace('-', ' ')}".lower()):
			continue
		resumo = html.unescape(re.sub(r"<[^>]+>", "", item.get("summary", "")))
		resumo = re.split(r"(O post|The post) ", resumo)[0]
		data = item.get("published_parsed")
		noticias.append({
			"titulo": titulo, "link": link, "texto": f"{titulo} {resumo}".lower(),
			"data": time.strftime("%d/%m/%Y %H:%M UTC", data) if data else "",
		})
	if not noticias:
		raise ValueError("Feed vazio")
	return noticias


EVENTOS_MERCADO = [
	"Copom", "IPCA", "Payroll", "FOMC Fed", "PIB do Brasil", "Balanços trimestrais",
	"Dividendos e JCP", "Petrobras", "Dólar", "Ibovespa",
]


@st.cache_data(ttl=900, show_spinner=False)
def buscar_noticias_evento(evento):
	url = (
		"https://news.google.com/rss/search?q=" + quote(f"{evento} mercado")
		+ "&hl=pt-BR&gl=BR&ceid=BR:pt-419"
	)
	feed = feedparser.parse(url, agent="Mozilla/5.0")
	itens = []
	for item in feed.entries:
		titulo = html.unescape(item.get("title", "")).strip()
		link = item.get("link", "")
		data = item.get("published_parsed")
		if titulo and link:
			itens.append({
				"titulo": titulo, "link": link,
				"ordem": time.strftime("%Y%m%d%H%M", data) if data else "",
				"data": time.strftime("%d/%m/%Y %H:%M UTC", data) if data else "",
			})
	if not itens:
		raise ValueError("Sem notícias")
	return sorted(itens, key=lambda n: n["ordem"], reverse=True)[:3]


def bloco_evento():
	st.subheader("Notícias por evento")
	c1, c2 = st.columns(2)
	escolhido = c1.selectbox("Evento", EVENTOS_MERCADO)
	outro = c2.text_input("Ou digite outro evento", placeholder="Ex.: Selic, Vale").strip()
	evento = outro or escolhido
	try:
		noticias = buscar_noticias_evento(evento)
	except Exception:
		st.info(f"Nenhuma notícia recente encontrada para {evento}.")
		return
	for n in noticias:
		titulo = re.sub(r"([\\`*_\[\]$<>#])", r"\\\1", n["titulo"])
		st.markdown(f"**[{titulo}]({n['link']})**")
		st.caption(n["data"])
	st.caption("Fonte: Google Notícias. Os links abrem o site de cada veículo.")
	st.divider()


def aba_noticias():
	bloco_evento()
	setor = st.selectbox("Setor das notícias", ["Todos"] + list(FILTROS))
	try:
		noticias = buscar_noticias()
	except Exception:
		st.error("O feed do Money Times não respondeu. Tente novamente em alguns minutos.")
		return
	padroes = list(FILTROS.values()) if setor == "Todos" else [FILTROS[setor]]
	noticias = [n for n in noticias if any(re.search(p, n["texto"]) for p in padroes)]
	if not noticias:
		st.info("Nenhuma notícia deste setor agora.")
	for n in noticias:
		titulo = re.sub(r"([\\`*_\[\]$<>#])", r"\\\1", n["titulo"])
		st.markdown(f"**[{titulo}]({n['link']})**")
		st.caption(n["data"])


CSS_RESUMO = """
<style>
.resumo-cartoes { display: flex; gap: 8px; margin-bottom: 14px; }
.cartao {
	flex: 1 1 0; min-width: 0; background: #18181B; border: 1px solid #27272A;
	border-radius: 10px; padding: 10px 10px 9px 10px;
}
.cartao .rot {
	color: #A1A1AA; font-size: 0.68rem; letter-spacing: 0.06em;
	text-transform: uppercase; white-space: nowrap;
}
.cartao .val {
	color: #FAFAFA; font-size: 1.05rem; font-weight: 700; margin-top: 3px;
	white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.cartao .var { font-size: 0.78rem; font-weight: 700; margin-top: 2px; white-space: nowrap; }
.alta { color: #00E676; }
.baixa { color: #EF4444; }
.nd { color: #71717A; }
.fila-titulo {
	color: #FACC15; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.08em;
	text-transform: uppercase; margin: 6px 0 6px 0;
}
.fila { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; margin-bottom: 12px; }
.item { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 0; }
.item .tk { color: #E4E4E7; font-size: 0.72rem; font-weight: 600; }
.pilula {
	width: 100%; text-align: center; font-size: 0.74rem; font-weight: 800;
	padding: 5px 0; border-radius: 6px; white-space: nowrap;
}
.pilula.alta { background: #10B981; color: #09090B; }
.pilula.baixa { background: #EF4444; color: #FFFFFF; }
.resumo-nota { color: #71717A; font-size: 0.68rem; margin-bottom: 8px; }
</style>
"""

# nome, símbolo no Yahoo, casas decimais, prefixo
INDICES_RESUMO = [
	("Ibovespa", "^BVSP", 0, ""),
	("Dólar", "USDBRL=X", 4, "R$ "),
	("S&P 500", "^GSPC", 2, ""),
]


def pct(valor):
	return f"{valor:+.2f}%".replace(".", ",")


def num_ptbr(valor, casas):
	return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


@st.cache_data(ttl=300, show_spinner=False)
def buscar_indices():
	resultado = {}
	for _, simbolo, _, _ in INDICES_RESUMO:
		try:
			fechamento = yf.Ticker(simbolo).history(period="5d")["Close"].dropna()
			if len(fechamento) >= 2:
				resultado[simbolo] = (
					float(fechamento.iloc[-1]),
					(float(fechamento.iloc[-1]) / float(fechamento.iloc[-2]) - 1) * 100,
				)
		except Exception:
			continue
	if not resultado:
		raise ValueError("Sem dados de índices")
	return resultado


@st.cache_data(ttl=300, show_spinner=False)
def buscar_variacoes(tickers):
	dados = yf.download(list(tickers), period="5d", progress=False,
		group_by="ticker", threads=True)
	variacoes = {}
	for ticker in tickers:
		try:
			fechamento = dados[ticker]["Close"].dropna()
			if len(fechamento) >= 2:
				variacoes[ticker.replace(".SA", "")] = (
					float(fechamento.iloc[-1]) / float(fechamento.iloc[-2]) - 1
				) * 100
		except Exception:
			continue
	if not variacoes:
		raise ValueError("Sem variações")
	return variacoes


def html_cartoes(indices):
	partes = ['<div class="resumo-cartoes">']
	for nome, simbolo, casas, prefixo in INDICES_RESUMO:
		if simbolo in indices:
			preco, variacao = indices[simbolo]
			classe = "alta" if variacao >= 0 else "baixa"
			seta = "▲" if variacao >= 0 else "▼"
			valor = prefixo + num_ptbr(preco, casas)
			variacao_html = f'<div class="var {classe}">{seta} {pct(variacao)}</div>'
		else:
			valor = "N/D"
			variacao_html = '<div class="var nd">sem dado</div>'
		partes.append(
			f'<div class="cartao"><div class="rot">{nome}</div>'
			f'<div class="val">{valor}</div>{variacao_html}</div>'
		)
	partes.append("</div>")
	return "".join(partes)


def html_fila(titulo, itens, classe):
	if not itens:
		return f'<div class="fila-titulo">{titulo}</div><div class="resumo-nota">Sem dados agora.</div>'
	pilulas = "".join(
		f'<div class="item"><span class="tk">{ticker}</span>'
		f'<span class="pilula {classe}">{pct(variacao)}</span></div>'
		for ticker, variacao in itens
	)
	return f'<div class="fila-titulo">{titulo}</div><div class="fila">{pilulas}</div>'


def painel_resumo(tickers):
	try:
		indices = buscar_indices()
	except Exception:
		indices = {}
	try:
		variacoes = buscar_variacoes(tuple(tickers))
	except Exception:
		variacoes = {}
	ordenadas = sorted(variacoes.items(), key=lambda par: par[1], reverse=True)
	altas = [par for par in ordenadas if par[1] > 0][:5]
	baixas = [par for par in reversed(ordenadas) if par[1] < 0][:5]
	st.markdown(
		CSS_RESUMO
		+ html_cartoes(indices)
		+ html_fila("Maiores altas do dia", altas, "alta")
		+ html_fila("Maiores baixas do dia", baixas, "baixa")
		+ '<div class="resumo-nota">Variação do último pregão disponível no Yahoo Finance, '
		+ "com possível atraso. Atualiza a cada 5 minutos.</div>",
		unsafe_allow_html=True,
	)


def main():
	barra_lateral()
	cabecalho()
	painel_resumo(st.session_state.tickers)
	resultados = carregar_acoes(st.session_state.tickers)
	abas = st.tabs(["Ranking", "Raio-X", "Preço Teto", "Batalha",
		"Day Trade", "FIIs", "Notícias"])
	with abas[0]:
		aba_ranking(resultados)
	with abas[1]:
		aba_raiox(resultados)
	with abas[2]:
		aba_preco_teto(resultados)
	with abas[3]:
		aba_batalha(resultados)
	with abas[4]:
		aba_daytrade(st.session_state.tickers)
	with abas[5]:
		aba_fiis()
	with abas[6]:
		aba_noticias()


main()
