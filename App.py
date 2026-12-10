import html
import re
import time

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
	if dados.get("dividendYield") is not None:
		dados["dividendYield"] /= 100
	else:
		dados["dividendYield"] = numero(info.get("trailingAnnualDividendYield"))
	if dados.get("debtToEquity") is not None:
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


def _extrair_linha_balanco(df, nomes_possiveis, coluna):
	if df is None or df.empty or coluna not in df.columns:
		return None
	for nome in nomes_possiveis:
		if nome in df.index:
			val = numero(df.loc[nome, coluna])
			if val is not None:
				return val
	return None


@st.cache_data(ttl=3600, show_spinner=False)
def buscar_historico_fundamentalista(ticker, dados_atuais):
	ativo = yf.Ticker(ticker)
	dre = ativo.financials
	balanco = ativo.balance_sheet
	hist_preco = buscar_historico(ticker)

	if dre is None or dre.empty or balanco is None or balanco.empty:
		return pd.DataFrame()

	anos = sorted(dre.columns)[-4:]
	registros = list()

	for data in anos:
		ano_str = str(data.year)
		lucro = _extrair_linha_balanco(dre, ["Net Income", "Net Income Common Stockholders"], data)
		receita = _extrair_linha_balanco(dre, ["Total Revenue", "Operating Revenue"], data)
		ebitda = _extrair_linha_balanco(dre, ["EBITDA", "Normalized EBITDA"], data)

		pl = _extrair_linha_balanco(balanco, ["Stockholders Equity", "Total Equity Gross Minority Interest"], data)
		ativos = _extrair_linha_balanco(balanco, ["Total Assets"], data)
		divida = _extrair_linha_balanco(balanco, ["Total Debt"], data)
		ativo_circ = _extrair_linha_balanco(balanco, ["Current Assets"], data)
		passivo_circ = _extrair_linha_balanco(balanco, ["Current Liabilities"], data)
		acoes = _extrair_linha_balanco(balanco, ["Ordinary Shares Number", "Share Issued"], data)

		precos_ano = hist_preco[hist_preco.index.year == data.year]["Close"].dropna()
		preco_ano = numero(precos_ano.iloc[-1]) if not precos_ano.empty else None

		lpa_ano = (lucro / acoes) if (lucro is not None and acoes and acoes > 0) else None
		vpa_ano = (pl / acoes) if (pl is not None and acoes and acoes > 0) else None
		pl_ano = (preco_ano / lpa_ano) if (preco_ano is not None and lpa_ano and lpa_ano > 0) else None
		pvp_ano = (preco_ano / vpa_ano) if (preco_ano is not None and vpa_ano and vpa_ano > 0) else None
		roe_ano = (lucro / pl * 100) if (lucro is not None and pl and pl > 0) else None
		roa_ano = (lucro / ativos * 100) if (lucro is not None and ativos and ativos > 0) else None
		margem_liq_ano = (lucro / receita * 100) if (lucro is not None and receita and receita > 0) else None
		margem_ebitda_ano = (ebitda / receita * 100) if (ebitda is not None and receita and receita > 0) else None
		div_pl_ano = (divida / pl) if (divida is not None and pl and pl > 0) else None
		liq_corr_ano = (ativo_circ / passivo_circ) if (ativo_circ is not None and passivo_circ and passivo_circ > 0) else None

		registros.append({
			"Período": ano_str,
			"LPA": lpa_ano,
			"VPA": vpa_ano,
			"P/L": pl_ano,
			"P/VP": pvp_ano,
			"ROE": roe_ano,
			"ROA": roa_ano,
			"Margem Líquida": margem_liq_ano,
			"Margem EBITDA": margem_ebitda_ano,
			"Dívida/Patrimônio": div_pl_ano,
			"Liquidez Corrente": liq_corr_ano,
		})

	registros.append({
		"Período": "Atual",
		"LPA": dados_atuais.get("lpa"),
		"VPA": dados_atuais.get("vpa"),
		"P/L": dados_atuais.get("trailingPE"),
		"P/VP": dados_atuais.get("priceToBook"),
		"ROE": dados_atuais.get("returnOnEquity") * 100 if dados_atuais.get("returnOnEquity") is not None else None,
		"ROA": dados_atuais.get("returnOnAssets") * 100 if dados_atuais.get("returnOnAssets") is not None else None,
		"Margem Líquida": dados_atuais.get("profitMargins") * 100 if dados_atuais.get("profitMargins") is not None else None,
		"Margem EBITDA": dados_atuais.get("ebitdaMargins") * 100 if dados_atuais.get("ebitdaMargins") is not None else None,
		"Dívida/Patrimônio": dados_atuais.get("debtToEquity"),
		"Liquidez Corrente": dados_atuais.get("currentRatio"),
	})

	return pd.DataFrame(registros)


def dividendos_12m(ticker):
	try:
		historico = buscar_historico(ticker)
		corte = pd.Timestamp.now(tz=historico.index.tz) - pd.Timedelta(days=365)
		return numero(historico.loc[historico.index >= corte, "Dividends"].sum())
	except Exception:
		return None


def calcular_nota(dados):
	detalhes, soma, pesos, usados = list(), 0.0, 0.0, 0
	detalhes.append({
		"Indicador": "LPA",
		"Valor": brl(dados.get("lpa")),
		"Nota 0": "-",
		"Nota 10": "-",
		"Peso": None,
		"Pontos": None,
		"Situação": "Informativo",
	})
	detalhes.append({
		"Indicador": "VPA",
		"Valor": brl(dados.get("vpa")),
		"Nota 0": "-",
		"Nota 10": "-",
		"Peso": None,
		"Pontos": None,
		"Situação": "Informativo",
	})

	for chave, (nome, ruim, bom, peso, formato) in INDICADORES.items():
		valor, pontos, situacao = dados.get(chave), None, "Considerado"
		if dados.get("banco") and chave in NAO_BANCOS:
			situacao = "Não se aplica a bancos"
		elif valor is None:
			situacao = "Sem dado"
		else:
			if dados.get("banco") and chave == "returnOnAssets":
				bom = 0.02
			if chave in MENOR_MELHOR and valor < 0:
				pontos = 0.0
			else:
