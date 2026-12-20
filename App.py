import html
import re
import time
from datetime import datetime, date, timedelta, timezone
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import feedparser
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Análise Fundamentalista B3", page_icon="📈", layout="wide")

def titulo_secao(texto):
	"""Título de seção discreto e moderno (17px, branco, negrito)."""
	st.markdown(
		f"<div style='font-size:17px;font-weight:700;color:#FFFFFF;"
		f"margin:18px 0 8px 0;letter-spacing:0.2px;line-height:1.3'>{html.escape(str(texto))}</div>",
		unsafe_allow_html=True,
	)


ESTILO_VERDE = "background-color: rgba(0, 230, 118, 0.16); color: #4ADE80; font-weight: bold"

CSS_CABECALHO = """
<style>
.block-container { padding-top: 2.5rem !important; }
.topo {
	display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px;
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
	letter-spacing: 0.08em; text-transform: uppercase; white-space: normal;
}
@media (max-width: 640px) {
	.topo .info {
		flex-basis: 100%;
		margin-left: 0;
		margin-top: 2px;
	}
}
.topo .ponto {
	display: inline-block; width: 6px; height: 6px; border-radius: 50%;
	background: #00E676; margin-right: 5px; vertical-align: middle;
}
/* Tags selecionadas no st.multiselect: mesmo padrão das tabelas e do Radar */
span[data-baseweb="tag"],
div[data-baseweb="select"] span[data-baseweb="tag"],
[data-testid="stMultiSelect"] span[data-baseweb="tag"] {
	background-color: #063729 !important; background: #063729 !important;
	border: 1px solid #00E676 !important; border-radius: 6px !important;
	color: #00E676 !important; font-weight: 700 !important;
}
span[data-baseweb="tag"] *,
[data-testid="stMultiSelect"] span[data-baseweb="tag"] * {
	color: #00E676 !important; font-weight: 700 !important;
}
span[data-baseweb="tag"] svg,
span[data-baseweb="tag"] svg path,
span[data-baseweb="tag"] [role="presentation"] {
	color: #00E676 !important; fill: #00E676 !important;
}
span[data-baseweb="tag"] svg {
	color: #00E676 !important;
	fill: #00E676 !important;
	font-weight: 700 !important;
}
span[data-baseweb="tag"] [role="presentation"]:hover {
	background-color: rgba(0, 230, 118, 0.15) !important;
}
</style>
<div class="topo">
	<span class="marca">B3</span>
	<span class="nome">Análise Fundamentalista</span>
	<span class="info"><span class="ponto"></span>Brapi · Twelve Data · Yahoo Finance</span>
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


CSS_TABELA_HTML = """
<style>
.tab-wrap { width: 100%; overflow-x: auto; border: 1px solid #1E293B;
	border-radius: 10px; margin: 8px 0 14px; background: #0F172A; }
.tab-html { width: 100%; border-collapse: collapse;
	font-family: ui-sans-serif, system-ui, sans-serif; }
.tab-html thead th { background: #063729; color: #00E676; font-weight: 800;
	text-transform: uppercase; letter-spacing: .07em; font-size: 12px;
	padding: 12px 12px; text-align: left; border-bottom: 1px solid #1E293B;
	white-space: nowrap; }
.tab-html tbody td { background: #0F172A; color: #E2E8F0; font-size: 14px;
	padding: 11px 12px; border-bottom: 1px solid #1E293B; white-space: nowrap;
	font-variant-numeric: tabular-nums; }
.tab-html tbody td:first-child { color: #FFFFFF; font-size: 15px; font-weight: 800; }
.tab-html tbody tr:last-child td { border-bottom: 0; }
.tab-html tbody tr:hover td { background: #131D33; }
.tab-html tbody td.destaque { background: rgba(0, 230, 118, 0.16); color: #4ADE80; font-weight: 700; }
.tab-html tbody tr.destaque-linha td { background: rgba(0, 230, 118, 0.09); color: #86EFAC; font-weight: 700; }
.tab-html tbody tr.destaque-linha td:first-child { color: #FFFFFF; }
.tab-tag { color: #00E676; font-size: 10px; margin-left: 7px; letter-spacing: .05em; font-weight: 800; }
</style>
"""


def num_br(valor, casas=2, sufixo=""):
	n = numero(valor)
	if n is None:
		return "N/D"
	return f"{n:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".") + sufixo


def texto_celula(valor):
	if valor is None:
		return "N/D"
	if isinstance(valor, float) and pd.isna(valor):
		return "N/D"
	if isinstance(valor, bool):
		return "Sim" if valor else "Não"
	if isinstance(valor, int):
		return str(valor)
	if isinstance(valor, float):
		return num_br(valor)
	return str(valor)


def tabela_html(df, formatos=None, destaques=None, indice=None, min_largura=None):
	"""Renderiza um DataFrame como tabela HTML no visual escuro do Ranking.

	formatos: dict coluna -> função(valor) -> texto.
	destaques: DataFrame booleano (mesmo índice/colunas) com as células a destacar em verde.
	indice: se informado, mostra o índice do DataFrame como primeira coluna com esse título.
	"""
	formatos = formatos or {}
	colunas = list(df.columns)
	cabecalhos = ([indice] if indice is not None else []) + colunas
	estilo_min = f' style="min-width:{int(min_largura)}px"' if min_largura else ""
	partes = [CSS_TABELA_HTML, f'<div class="tab-wrap"><table class="tab-html"{estilo_min}><thead><tr>']
	partes.extend(f"<th>{html.escape(str(c))}</th>" for c in cabecalhos)
	partes.append("</tr></thead><tbody>")
	for rotulo, linha in df.iterrows():
		partes.append("<tr>")
		if indice is not None:
			partes.append(f"<td>{html.escape(str(rotulo))}</td>")
		for coluna in colunas:
			valor = linha[coluna]
			funcao = formatos.get(coluna)
			texto = funcao(valor) if funcao else texto_celula(valor)
			classe = ""
			if destaques is not None and coluna in destaques.columns and rotulo in destaques.index:
				if bool(destaques.at[rotulo, coluna]):
					classe = ' class="destaque"'
			partes.append(f"<td{classe}>{html.escape(str(texto))}</td>")
		partes.append("</tr>")
	partes.append("</tbody></table></div>")
	st.markdown("".join(partes), unsafe_allow_html=True)


def normalizar(texto):
	ticker = texto.strip().upper()
	if ticker and not ticker.endswith(".SA"):
		ticker += ".SA"
	return ticker


import requests
import re
from io import StringIO

def _num_br(txt):
	if not txt:
		return None
	s = str(txt).strip().replace("%", "")
	if "," in s:
		s = s.replace(".", "").replace(",", ".")

	 

	if s in ("", "-", "N/D", "None"):
		return None
	try:
		val = float(s)
		return val / 100 if "%" in str(txt) else val
	except Exception:
		return None

def _buscar_fundamentus(simbolo):
	url = "https://" + "www." + "fundamentus" + ".com.br/detalhes.php?papel=" + simbolo
	headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
	resp = requests.get(url, headers=headers, timeout=8)
	if resp.status_code != 200 or "Papel" not in resp.text:
		return {}
	tabelas = pd.read_html(StringIO(resp.text), decimal=",", thousands=".")

	mapa = {}
	for df in tabelas:
		cols = df.shape[1]
		for i in range(0, cols - 1, 2):
			for k, v in zip(df.iloc[:, i], df.iloc[:, i + 1]):
				chave = str(k).replace("?", "").strip()
				mapa[chave] = str(v).strip()
	setor_raw = mapa.get("Setor") or "B3"
	return {
		"nome": mapa.get("Empresa") or simbolo,
		"preco": _num_br(mapa.get("Cotação")),
		"trailingPE": _num_br(mapa.get("P/L")),
		"priceToBook": _num_br(mapa.get("P/VP")),
		"enterpriseToEbitda": _num_br(mapa.get("EV / EBITDA")) or _num_br(mapa.get("EV/EBITDA")),
		"dividendYield": _num_br(mapa.get("Div. Yield")),
		"returnOnEquity": _num_br(mapa.get("ROE")),
		"returnOnAssets": _num_br(mapa.get("ROIC")),
		"profitMargins": _num_br(mapa.get("Marg. Líquida")),
		"ebitdaMargins": _num_br(mapa.get("Marg. EBIT")),
	    "debtToEquity": next((_num_br(v) for k, v in mapa.items() if "patrim" in str(k).lower()), None),
		"currentRatio": next((_num_br(v) for k, v in mapa.items() if "liquidez" in str(k).lower()), None),


		"lpa": _num_br(mapa.get("LPA")),
		"vpa": _num_br(mapa.get("VPA")),
		"setor": setor_raw,
		"banco": "banco" in setor_raw.lower() or "financ" in setor_raw.lower(),
		"data_ultimo_dividendo": "N/D",
		"valor_ultimo_dividendo": None,
	}

@st.cache_data(ttl=3600, show_spinner=False)
def buscar_dados(ticker):
	simbolo = ticker.replace(".SA", "").upper()
	dados = {}
	if ticker.endswith(".SA") or re.match(r"^[A-Z]{4}\d{1,2}$", simbolo):
		try:
			dados = _buscar_fundamentus(simbolo)
		except Exception:
			dados = {}

	token = st.secrets.get("BRAPI_TOKEN", "")
	url_brapi = "https://" + "brapi.dev/api/quote/" + simbolo + "?fundamental=true&dividends=true"
	if token:
		url_brapi += "&token=" + token
	try:
		resp = requests.get(url_brapi, timeout=8)
		if resp.status_code == 200:
			res = resp.json().get("results", [])
			if res:
				item = res[0]
				preco_brapi = numero(item.get("regularMarketPrice"))
				if preco_brapi is not None:
					dados["preco"] = preco_brapi
				if not dados.get("nome"):
					dados["nome"] = item.get("longName") or item.get("shortName") or ticker
				if dados.get("trailingPE") is None:
					dados["trailingPE"] = numero(item.get("priceEarnings"))
				if dados.get("priceToBook") is None:
					dados["priceToBook"] = numero(item.get("priceToBook"))
				if dados.get("lpa") is None:
					dados["lpa"] = numero(item.get("earningsPerShare"))
	except Exception:
		pass

	if dados.get("preco") is not None:
		for chave in INDICADORES:
			dados.setdefault(chave, None)
		dados.setdefault("nome", ticker)
		dados.setdefault("lpa", None)
		dados.setdefault("vpa", None)
		dados.setdefault("setor", "B3")
		dados.setdefault("banco", False)
		dados.setdefault("data_ultimo_dividendo", "N/D")
		dados.setdefault("valor_ultimo_dividendo", None)
		return dados

	info = yf.Ticker(ticker).info or {}
	preco = numero(info.get("currentPrice")) or numero(info.get("regularMarketPrice"))
	if preco is None:
		raise ValueError(f"Sem cotação para {ticker}")
	dados = {chave: numero(info.get(chave)) for chave in INDICADORES}
	if dados["dividendYield"] is not None:
		if dados["dividendYield"] > 1:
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
		"data_ultimo_dividendo": "N/D",
		"valor_ultimo_dividendo": numero(info.get("lastDividendValue")),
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
	detalhes.append({
		"Indicador": "LPA",
		"Valor": brl(dados.get("lpa")),
		"Nota 0": "-",
		"Nota 10": "-",
		"Peso": "-",
		"Pontos": None,
		"Situação": "Informativo",
	})
	detalhes.append({
		"Indicador": "VPA",
		"Valor": brl(dados.get("vpa")),
		"Nota 0": "-",
		"Nota 10": "-",
		"Peso": "-",
		"Pontos": None,
		"Situação": "Informativo",
	})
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
			time.sleep(0.12)
		except Exception:
			falhas.append(ticker)
		barra.progress(i / len(tickers), text=f"Carregando {ticker}...")

	if falhas:
		time.sleep(1.5)
		ainda_falhando = []
		for ticker in falhas:
			try:
				dados = buscar_dados(ticker)
				nota, usados, detalhes = calcular_nota(dados)
				resultados[ticker] = {**dados, "nota": nota, "usados": usados, "detalhes": detalhes}
				time.sleep(0.2)
			except Exception:
				ainda_falhando.append(ticker)
		falhas = ainda_falhando

	barra.empty()
	if falhas:
		st.caption(f"Sem dados no momento: {', '.join(falhas)}.")
	return resultados



def barra_lateral():
	if "tickers" not in st.session_state:
		st.session_state.tickers = TICKERS_PADRAO.copy()
	with st.sidebar:
		titulo_secao("Carteira analisada")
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


def aba_ranking(resultados,variacoes=None ):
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

	# Tabela HTML personalizada, mantendo os indicadores e filtros existentes.
	css_ranking = """
	<style>
	.ranking-wrap { width: 100%; overflow-x: auto; border: 1px solid #27272A;
		border-radius: 10px; margin: 8px 0 14px; }
	.ranking-table { width: 100%; border-collapse: collapse; min-width: 980px;
		font-family: ui-sans-serif, system-ui, sans-serif; }
	.ranking-table th { background: #052E1B; color: #00E676; padding: 12px 10px;
		font-size: 11px; letter-spacing: .07em; text-transform: uppercase;
		text-align: left; border-bottom: 1px solid #166534; white-space: nowrap; }
	.ranking-table td { padding: 11px 10px; color: #E4E4E7; font-size: 13px;
		border-bottom: 1px solid #27272A; white-space: nowrap; }
	.ranking-table tr:last-child td { border-bottom: 0; }
	.ranking-table tr:hover td { background: rgba(255,255,255,.035); }
	.ranking-table .ticker { color: #FFFFFF; font-size: 16px; font-weight: 800; }
	.ranking-table .setor { color: #D4D4D8; font-size: 13px; }
	.nota-cell { min-width: 145px; }
	.nota-linha { display: flex; align-items: center; gap: 9px; }
	.nota-barra { width: 92px; height: 8px; border-radius: 99px;
		background: #3F3F46; overflow: hidden; flex: 0 0 auto; }
	.nota-preenchida { height: 100%; border-radius: 99px; }
	.nota-numero { color: #FAFAFA; font-size: 13px; font-weight: 800;
		font-variant-numeric: tabular-nums; }
	</style>
	"""
	cabecalhos = ["TICKER", "SETOR", "COTAÇÃO", "NOTA", "COBERTURA"] + [
		nome.upper() for nome, _, _, _, _ in INDICADORES.values()
	]
	partes = [css_ranking, '<div class="ranking-wrap"><table class="ranking-table"><thead><tr>']
	partes.extend(f"<th>{html.escape(str(titulo))}</th>" for titulo in cabecalhos)
	partes.append("</tr></thead><tbody>")
	for _, linha in tabela.iterrows():
		nota = numero(linha.get("Nota"))
		if nota is None:
			cor, largura, nota_txt = "#71717A", 0, "N/D"
		elif nota >= 7:
			cor, largura, nota_txt = "#00E676", max(0, min(100, nota * 10)), f"{nota:.1f}".replace(".", ",")
		elif nota >= 5:
			cor, largura, nota_txt = "#FACC15", max(0, min(100, nota * 10)), f"{nota:.1f}".replace(".", ",")
		else:
			cor, largura, nota_txt = "#EF4444", max(0, min(100, nota * 10)), f"{nota:.1f}".replace(".", ",")
		valores = [
			f'<td class="ticker">{html.escape(str(linha["Ticker"]))}</td>',
			f'<td class="setor">{html.escape(str(linha["Setor"]))}</td>',
			f'<td>{brl(numero(linha["Cotação"]))}<br><span style="font-size:12px;font-weight:700;color:{"#00E676" if (v := (variacoes or {}).get(str(linha["Ticker"]))) is not None and v >= 0 else ("#EF4444" if v is not None else "#71717A")};">{"▲ " + pct(v) if v is not None and v >= 0 else ("▼ " + pct(v) if v is not None else "")}</span></td>',

			'<td class="nota-cell"><div class="nota-linha">'
			f'<div class="nota-barra"><div class="nota-preenchida" style="width:{largura:.1f}%;background:{cor};"></div></div>'
			f'<span class="nota-numero">{nota_txt}</span></div></td>',
			f'<td>{html.escape(str(linha["Cobertura"]))}</td>',
		]
		for nome, _, _, _, formato in INDICADORES.values():
			valor = numero(linha[nome])
			if valor is None:
				texto = "N/D"
			elif formato == "%":
				texto = f"{valor:.1f}%".replace(".", ",")
			else:
				texto = f"{valor:.2f}".replace(".", ",") + "x"
			valores.append(f"<td>{html.escape(texto)}</td>")
		partes.append("<tr>" + "".join(valores) + "</tr>")
	partes.append("</tbody></table></div>")
	st.markdown("".join(partes), unsafe_allow_html=True)
	st.download_button(
		"Baixar CSV", tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
		"ranking_b3.csv", "text/csv",
	)
	st.caption(
		"Nota: média ponderada dos indicadores disponíveis (mínimo de 5). "
		"Os limites e pesos aparecem no Raio-X. Bancos usam 6 indicadores."
	)



@st.cache_data(ttl=3600, show_spinner=False)
def buscar_bases_historico_fundamentalista(ticker):
	"""Busca demonstrativos anuais e preços para reconstruir indicadores históricos."""
	acao = yf.Ticker(ticker)
	try:
		financials = acao.financials
	except Exception:
		financials = pd.DataFrame()
	try:
		balance_sheet = acao.balance_sheet
	except Exception:
		balance_sheet = pd.DataFrame()
	try:
		history = acao.history(period="6y", auto_adjust=True, actions=True)
	except Exception:
		history = pd.DataFrame()
	return financials, balance_sheet, history


def _valor_linha(df, coluna, nomes):
	"""Obtém valor de uma linha de demonstrativo aceitando nomes alternativos do Yahoo."""
	try:
		if df is None or df.empty or coluna not in df.columns:
			return None
		indice = {str(i).strip().lower(): i for i in df.index}
		for nome in nomes:
			chave = str(nome).strip().lower()
			if chave in indice:
				valor = numero(df.at[indice[chave], coluna])
				if valor is not None:
					return valor
			# Algumas versões do Yahoo variam a grafia dos nomes das contas.
			for rotulo, original in indice.items():
				if chave in rotulo:
					valor = numero(df.at[original, coluna])
					if valor is not None:
						return valor
	except Exception:
		pass
	return None


def _preco_no_fechamento_fiscal(history, data_fiscal):
	try:
		if history is None or history.empty or "Close" not in history.columns:
			return None
		alvo = pd.Timestamp(data_fiscal).date()
		validos = history[history.index.map(lambda x: x.date() <= alvo)]
		if validos.empty:
			return None
		return numero(validos["Close"].dropna().iloc[-1])
	except Exception:
		return None


def _indicadores_anuais(ticker, indicador, atuais):
	"""Retorna quatro exercícios anuais disponíveis e o valor Atual (TTM)."""
	rotulos = {
		"lpa": ("LPA", "R$/ação"), "vpa": ("VPA", "R$/ação"),
		"trailingPE": ("P/L", "x"), "priceToBook": ("P/VP", "x"),
		"enterpriseToEbitda": ("EV/EBITDA", "x"), "dividendYield": ("Dividend Yield", "%"),
		"returnOnEquity": ("ROE", "%"), "returnOnAssets": ("ROA", "%"),
		"profitMargins": ("Margem Líquida", "%"), "ebitdaMargins": ("Margem EBITDA", "%"),
		"debtToEquity": ("Dívida/Patrimônio", "x"), "currentRatio": ("Liquidez Corrente", "x"),
	}
	financeiros, balanco, history = buscar_bases_historico_fundamentalista(ticker)
	colunas = []
	try:
		for coluna in list(financeiros.columns) + list(balanco.columns):
			if coluna not in colunas and pd.notna(pd.to_datetime(coluna, errors="coerce")):
				colunas.append(coluna)
	except Exception:
		pass
	colunas.sort(key=lambda c: pd.Timestamp(c), reverse=True)
	linhas = []
	for coluna in colunas[:4]:
		try:
			data_fiscal = pd.Timestamp(coluna)
			preco = _preco_no_fechamento_fiscal(history, data_fiscal)
			receita = _valor_linha(financeiros, coluna, ["Total Revenue", "Operating Revenue", "Revenue"])
			lucro = _valor_linha(financeiros, coluna, ["Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operations"])
			ebitda = _valor_linha(financeiros, coluna, ["EBITDA", "Normalized EBITDA"])
			shares = _valor_linha(financeiros, coluna, ["Diluted Average Shares", "Basic Average Shares", "Ordinary Shares Number", "Share Issued"])
			if shares is None or shares == 0:
				shares = _valor_linha(balanco, coluna, ["Ordinary Shares Number", "Share Issued"])
			patrimonio = _valor_linha(balanco, coluna, ["Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"])
			ativos = _valor_linha(balanco, coluna, ["Total Assets"])
			divida = _valor_linha(balanco, coluna, ["Total Debt", "Long Term Debt And Capital Lease Obligation", "Long Term Debt"])
			caixa = _valor_linha(balanco, coluna, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
			ativos_circulantes = _valor_linha(balanco, coluna, ["Current Assets", "Total Current Assets"])
			passivos_circulantes = _valor_linha(balanco, coluna, ["Current Liabilities", "Total Current Liabilities"])
			eps = _valor_linha(financeiros, coluna, ["Diluted EPS", "Basic EPS"])
			if eps is None and lucro is not None and shares:
				eps = lucro / shares
			vpa = patrimonio / shares if patrimonio is not None and shares else None
			valores = {
				"lpa": eps,
				"vpa": vpa,
				"trailingPE": preco / eps if preco is not None and eps not in (None, 0) else None,
				"priceToBook": preco / vpa if preco is not None and vpa not in (None, 0) else None,
				"enterpriseToEbitda": ((preco * shares + (divida or 0) - (caixa or 0)) / ebitda) if preco is not None and shares and ebitda not in (None, 0) else None,
				"dividendYield": None,
				"returnOnEquity": lucro / patrimonio if lucro is not None and patrimonio not in (None, 0) else None,
				"returnOnAssets": lucro / ativos if lucro is not None and ativos not in (None, 0) else None,
				"profitMargins": lucro / receita if lucro is not None and receita not in (None, 0) else None,
				"ebitdaMargins": ebitda / receita if ebitda is not None and receita not in (None, 0) else None,
				"debtToEquity": divida / patrimonio if divida is not None and patrimonio not in (None, 0) else None,
				"currentRatio": ativos_circulantes / passivos_circulantes if ativos_circulantes is not None and passivos_circulantes not in (None, 0) else None,
			}
			if history is not None and not history.empty and "Dividends" in history.columns:
				try:
					inicio = data_fiscal - pd.DateOffset(years=1)
					divs = history.loc[(history.index > inicio) & (history.index <= data_fiscal), "Dividends"].sum()
					valores["dividendYield"] = numero(divs / preco) if preco else None
				except Exception:
					pass
			valor = numero(valores.get(indicador))
			linhas.append({"Período": str(data_fiscal.year), "Valor": valor,
				"Exibição": "Indisponível" if valor is None else None})
		except Exception:
			linhas.append({"Período": str(pd.Timestamp(coluna).year), "Valor": None, "Exibição": "Indisponível"})
	# Mantém quatro anos visíveis mesmo quando o Yahoo não fornece algum exercício.
	anos_presentes = {x["Período"] for x in linhas}
	for ano in range(datetime.now().year - 1, datetime.now().year - 5, -1):
		if str(ano) not in anos_presentes:
			linhas.append({"Período": str(ano), "Valor": None, "Exibição": "Indisponível"})
	linhas.sort(key=lambda x: int(x["Período"]), reverse=True)
	linhas = linhas[:4]
	atual = numero(atuais.get(indicador))
	linhas.append({"Período": "Atual (TTM)", "Valor": atual,
		"Exibição": "Indisponível" if atual is None else None})
	return linhas, rotulos.get(indicador, (indicador, ""))[1]


def mostrar_historico_indicador(ticker, indicador, atuais):
	rotulos = {
		"lpa": "LPA", "vpa": "VPA", "trailingPE": "P/L", "priceToBook": "P/VP",
		"enterpriseToEbitda": "EV/EBITDA", "dividendYield": "Dividend Yield",
		"returnOnEquity": "ROE", "returnOnAssets": "ROA", "profitMargins": "Margem Líquida",
		"ebitdaMargins": "Margem EBITDA", "debtToEquity": "Dívida/Patrimônio", "currentRatio": "Liquidez Corrente",
	}
	unidade = "R$/ação" if indicador in ("lpa", "vpa") else ("%" if indicador in ("dividendYield", "returnOnEquity", "returnOnAssets", "profitMargins", "ebitdaMargins") else "x")
	try:
		with st.spinner(f"Carregando histórico de {rotulos.get(indicador, indicador)}..."):
			linhas, unidade = _indicadores_anuais(ticker, indicador, atuais)
		df = pd.DataFrame(linhas)
		validos = df.dropna(subset=["Valor"]).copy()
		if validos.empty:
			st.info("Histórico indisponível no Yahoo Finance para este indicador.")
		else:
			grafico = validos.set_index("Período")[["Valor"]]
			st.bar_chart(grafico, y="Valor", height=220)
			df["Valor"] = df["Valor"].map(lambda v: "Indisponível" if numero(v) is None else
				(f"{v * 100:.2f}%" if unidade == "%" else (f"R$ {v:.2f}" if unidade == "R$/ação" else f"{v:.2f}x")).replace(".", ","))
			st.dataframe(df[["Período", "Valor"]], hide_index=True, use_container_width=True)
			faltantes = df[df["Valor"] == "Indisponível"]["Período"].tolist()
			if faltantes:
				st.caption("Dado indisponível para: " + ", ".join(faltantes) + ".")
	except Exception as erro:
		st.warning(f"Não foi possível carregar o histórico deste indicador: {erro}")

def aba_raiox(resultados, variacoes=None):
	if not resultados:
		st.info("Nenhuma ação carregada.")
		return
	escolhido = st.selectbox(
		"Escolha a ação", list(resultados),
		format_func=lambda t: f"{t.replace('.SA', '')} - {resultados[t]['nome']}",
	)
	r = resultados[escolhido]
	nota_val = r["nota"]
	nota_txt = "Sem nota" if nota_val is None else f"{nota_val:.1f} / 10".replace(".", ",")
	cor_nota = "#71717A" if nota_val is None else ("#00E676" if nota_val >= 7 else ("#FACC15" if nota_val >= 5 else "#EF4444"))

	ticker_limpo = escolhido.replace(".SA", "")
	var_dia = (variacoes or {}).get(ticker_limpo)
	if var_dia is not None:
		classe_var = "alta" if var_dia >= 0 else "baixa"
		seta_var = "▲" if var_dia >= 0 else "▼"
		var_html = f'<div class="raiox-var {classe_var}">{seta_var} {pct(var_dia)}</div>'
	else:
		var_html = '<div class="raiox-var nd">sem dado</div>'

	st.markdown(f"""
	<style>
	.raiox-cards {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0 14px; }}
	.raiox-card {{ background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #00E676; border-radius: 10px; padding: 10px 12px; }}
	.raiox-rot {{ color: #94A3B8; font-size: 11px; font-weight: 800; letter-spacing: .07em; text-transform: uppercase; }}
	.raiox-val {{ color: #FAFAFA; font-size: 18px; font-weight: 800; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
	.raiox-var {{ font-size: 13px; font-weight: 700; margin-top: 2px; white-space: nowrap; }}
	@media (max-width: 520px) {{ .raiox-cards {{ grid-template-columns: 1fr 1fr; }} .raiox-card:last-child {{ grid-column: span 2; }} .raiox-val {{ font-size: 16px; }} }}
	</style>
	<div class="raiox-cards">
		<div class="raiox-card"><div class="raiox-rot">Cotação</div><div class="raiox-val">{html.escape(brl(r["preco"]))}</div>{var_html}</div>
		<div class="raiox-card"><div class="raiox-rot">Nota Geral</div><div class="raiox-val" style="color:{cor_nota}">{html.escape(nota_txt)}</div></div>
		<div class="raiox-card"><div class="raiox-rot">Setor</div><div class="raiox-val" style="font-size:15px">{html.escape(str(r["setor"]))}</div></div>
	</div>
	""", unsafe_allow_html=True)



	try:
		fechamento = buscar_historico(escolhido)["Close"].dropna()
		variacao = (fechamento.iloc[-1] / fechamento.iloc[0] - 1) * 100
		figura = go.Figure(go.Scatter(x=fechamento.index, y=fechamento, mode="lines",
			line=dict(color="#00E676", width=2), fill="tozeroy", fillcolor="rgba(0, 230, 118, 0.12)"))
		figura.update_layout(
			template="plotly_dark",
			paper_bgcolor="#09090B",
			plot_bgcolor="#09090B",
			font=dict(color="#FAFAFA"),
			title=f"Preço ajustado, até 5 anos ({variacao:+.1f}%)",
			yaxis_title="R$", hovermode="x unified", height=420,
		)
		figura.update_xaxes(gridcolor="#1E293B")
		figura.update_yaxes(gridcolor="#1E293B")
		st.plotly_chart(figura, width="stretch", theme=None)

	except Exception:
		st.warning("Não foi possível carregar o histórico agora.")
	titulo_secao("Pontuação por indicador")
	tabela_html(pd.DataFrame(r["detalhes"]), formatos={
		"Pontos": lambda v: num_br(v, 1),
	})

	titulo_secao("Histórico por indicador (4 anos + Atual)")
	opcoes_indicadores = {
		"Selecione um indicador...": None,
		"LPA": ("lpa", "R$/ação"),
		"VPA": ("vpa", "R$/ação"),
		"P/L": ("trailingPE", "x"),
		"P/VP": ("priceToBook", "x"),
		"EV/EBITDA": ("enterpriseToEbitda", "x"),
		"Dividend Yield": ("dividendYield", "%"),
		"ROE": ("returnOnEquity", "%"),
		"ROA": ("returnOnAssets", "%"),
		"Margem Líquida": ("profitMargins", "%"),
		"Margem EBITDA": ("ebitdaMargins", "%"),
		"Dívida/Patrimônio": ("debtToEquity", "x"),
		"Liquidez Corrente": ("currentRatio", "x"),
	}
	escolhido_ind = st.selectbox(
		"Escolha o indicador para abrir o gráfico de 5 anos",
		list(opcoes_indicadores.keys()),
		key="seletor_historico_5anos",
	)
	if opcoes_indicadores[escolhido_ind] is not None:
		chave_ind, unidade = opcoes_indicadores[escolhido_ind]
		with st.spinner(f"Carregando histórico de {escolhido_ind}..."):
			linhas, unidade = _indicadores_anuais(escolhido, chave_ind, r)
		df_ind = pd.DataFrame(linhas).dropna(subset=["Valor"]).copy()
		if df_ind.empty:
			st.info("Histórico indisponível no Yahoo Finance para este indicador.")
		else:
			if unidade == "%":
				valores_plot = df_ind["Valor"] * 100
				textos = [f"{v:.1f}%".replace(".", ",") for v in valores_plot]
				eixo_y = "%"
			elif unidade == "R$/ação":
				valores_plot = df_ind["Valor"]
				textos = [f"R$ {v:.2f}".replace(".", ",") for v in valores_plot]
				eixo_y = "R$"
			else:
				valores_plot = df_ind["Valor"]
				textos = [f"{v:.2f}x".replace(".", ",") for v in valores_plot]
				eixo_y = "Múltiplo (x)"

			cores = ["#38BDF8" if "Atual" not in p else "#00E676" for p in df_ind["Período"]]
			fig_ind = go.Figure(go.Bar(
				x=df_ind["Período"],
				y=valores_plot,
				text=textos,
				textposition="outside",
				textfont=dict(color="#FFFFFF", size=13),
				marker_color=cores,
			))
			fig_ind.update_layout(
				template="plotly_dark",
				paper_bgcolor="#09090B",
				plot_bgcolor="#09090B",
				font=dict(color="#FAFAFA"),
				title=dict(text=f"{escolhido_ind} · {escolhido.replace('.SA', '')} (4 anos + Atual)", font=dict(color="#FFFFFF", size=16)),
				yaxis_title=eixo_y,
				height=400,
				margin=dict(t=60, b=30, l=15, r=15),
			)
			fig_ind.update_xaxes(gridcolor="#1E293B", tickfont=dict(color="#E2E8F0", size=13))
			fig_ind.update_yaxes(gridcolor="#1E293B", tickfont=dict(color="#94A3B8"))
			st.plotly_chart(fig_ind, width="stretch", theme=None)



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
				"Dividendo 12m": dividendo,
				"Data Último Dividendo": r.get("data_ultimo_dividendo", "N/D"),
				"Valor Último Dividendo": r.get("valor_ultimo_dividendo"),
				"Teto Barsi": barsi,
				"Margem Barsi (%)": (barsi - preco) / barsi * 100 if barsi else None,
				"LPA": lpa, "VPA": vpa, "Valor Graham": graham,
				"Margem Graham (%)": (graham - preco) / graham * 100 if graham else None,
			})
	tabela = pd.DataFrame(linhas)
	numericas = [c for c in tabela.columns if c not in ("Ticker", "Data Último Dividendo")]
	tabela[numericas] = tabela[numericas].apply(pd.to_numeric, errors="coerce")

	destaques = pd.DataFrame(False, index=tabela.index, columns=tabela.columns)
	for justo, margem in [("Teto Barsi", "Margem Barsi (%)"),
		("Valor Graham", "Margem Graham (%)")]:
		positivo = tabela[margem].notna() & (tabela[margem] > 0)
		destaques.loc[positivo, [justo, margem]] = True
	tabela_html(tabela, formatos={c: num_br for c in numericas},
		destaques=destaques, min_largura=1100)
	st.caption(
		"Margem = (preço justo - cotação) / preço justo. Verde: cotação abaixo do preço calculado. "
		"Dividendos extraordinários podem inflar o teto de Barsi."
	)


def aba_batalha(resultados):
	tks = list(resultados)
	if len(tks) < 2:
		st.info("Adicione pelo menos 2 ações na carteira analisada para comparar.")
		return

	def indice_padrao(ticker, reserva):
		return tks.index(ticker) if ticker in tks else min(reserva, len(tks) - 1)

	sem_sa = lambda t: t.replace(".SA", "")
	col1, col2, col3 = st.columns(3)
	acao1 = col1.selectbox("Ação 1", tks, index=indice_padrao("PETR4.SA", 0),
		format_func=sem_sa, key="batalha_acao1")
	acao2 = col2.selectbox("Ação 2", tks, index=indice_padrao("VALE3.SA", 1),
		format_func=sem_sa, key="batalha_acao2")
	acao3 = col3.selectbox("Ação 3 (Opcional)", ["Nenhuma"] + tks, index=0,
		format_func=lambda t: t if t == "Nenhuma" else sem_sa(t), key="batalha_acao3")
	escolhidas = []
	for acao in (acao1, acao2, acao3):
		if acao != "Nenhuma" and acao not in escolhidas:
			escolhidas.append(acao)
	if len(escolhidas) < 2:
		st.info("Selecione pelo menos 2 ações diferentes.")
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
			cores_vivas = ["#00E676", "#FACC15", "#FF6D00"]
			figura = go.Figure()
			for idx, nome in enumerate(retorno.columns):
				figura.add_trace(go.Scatter(x=retorno.index, y=retorno[nome], mode="lines", name=nome,
					line=dict(color=cores_vivas[idx % 3], width=3)))
			figura.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
				plot_bgcolor="rgba(17,24,39,0.6)", font=dict(color="#FFFFFF"),
				yaxis_title="Variação acumulada (%)",
				hovermode="x unified", height=420, legend_orientation="h")
			st.plotly_chart(figura, width="stretch", theme=None)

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
	tabela_html(tabela, destaques=cores != "", indice="Critério")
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
import requests

def gerar_parecer_macro():
	api_key = st.secrets.get("GEMINI_API_KEY")
	if not api_key:
		st.error("Chave GEMINI_API_KEY não encontrada nos Secrets do Streamlit Cloud.")
		return

	td_key = st.secrets.get("TWELVEDATA_KEY", "")
	ativos_macro = [
		("Dólar Index (DXY)", "DXY", "DX-Y.NYB"),
		("Dólar/Real (USD/BRL)", "USD/BRL", "USDBRL=X"),
		("Euro/Dólar (EUR/USD)", "EUR/USD", "EURUSD=X"),
		("Dólar/Iene (USD/JPY)", "USD/JPY", "USDJPY=X"),
		("Juros EUA 10 Anos (Treasury)", "TNX", "^TNX"),
		("S&P 500", "SPX", "^GSPC"),
		("Nasdaq 100", "NDX", "^NDX"),
		("Ouro (Gold)", "XAU/USD", "GC=F"),
		("Petróleo Brent", "BRENT", "BZ=F"),
	]
	resumo_mercado = list()
	base_td = "https://" + "api." + "twelvedata" + ".com/quote?symbol="
	for nome, sim_td, sim_yf in ativos_macro:
		atual, var = None, None
		if td_key:
			try:
				r_td = requests.get(base_td + sim_td + "&apikey=" + td_key, timeout=6).json()
				if r_td.get("close") and r_td.get("percent_change"):
					atual = float(r_td["close"])
					var = float(r_td["percent_change"])
			except Exception:
				pass
		if atual is None:
			try:
				hist = yf.Ticker(sim_yf).history(period="2d")
				if len(hist) >= 2:
					atual = float(hist["Close"].iloc[-1])
					anterior = float(hist["Close"].iloc[-2])
					var = (atual / anterior - 1) * 100
			except Exception:
				continue
		if atual is not None and var is not None:
			resumo_mercado.append(f"- {nome}: {atual:.2f} ({var:+.2f}%)")


	manchetes = list()
	try:
		for n in buscar_noticias()[:12]:
			manchetes.append(f"- {n['titulo']}")
	except Exception:
		pass

	prompt = (
		"Você é um analista macroeconômico sênior focado em Day Trade (Forex, Índices Americanos e Commodities).\n"
		"Analise o cenário de hoje com base nos dados reais coletados agora:\n\n"
		"COTAÇÕES E VARIAÇÕES DO DIA:\n"
		+ "\n".join(resumo_mercado)
		+ "\n\nMANCHETES RECENTES DO MERCADO:\n"
		+ "\n".join(manchetes)
		+ "\n\nMonte um parecer objetivo, direto e escaneável em português do Brasil com:\n"
		"1. **Clima do Mercado (Risk-On ou Risk-Off):** O que está movendo o dinheiro hoje (força do dólar, juros americanos de 10 anos, apetite ao risco).\n"
		"2. **Direção das Moedas (Forex & Dólar):** Viés de curto prazo para DXY, EUR/USD, USD/JPY e USD/BRL.\n"
		"3. **Índices Americanos (S&P 500 e Nasdaq) & Ouro:** Como os juros e o cenário afetam o S&P 500, as ações de tecnologia no Nasdaq e o Ouro hoje.\n"
		"4. **Pontos de Atenção / Riscos:** O que pode gerar volatilidade brusca ou reversão.\n"
		"5. **Plano Prático para Operar Hoje:** Em tópicos diretos, qual postura faz mais sentido para Forex, S&P 500, Nasdaq e Ouro (ex: priorizar compras em recuos, vendas em repiques ou aguardar definição).\n"
		"Escreva 100% em português do Brasil (nunca use palavras em chinês ou outros idiomas), seja direto, sem enrolação, usando tópicos curtos."
	)

	base = "https://" + "generativelanguage." + "googleapis.com" + "/v1beta/models/"
 
	url = base + "gemini-3.5-flash-lite:generateContent?key=" + api_key
	payload = {"contents": [{"parts": [{"text": prompt}]}]}

	resp = requests.post(url, json=payload, timeout=30)
	if resp.status_code != 200:
		st.error(f"Erro na API do Gemini ({resp.status_code}): {resp.text}")
		return

	dados_resp = resp.json()
	texto_parecer = dados_resp["candidates"][0]["content"]["parts"][0]["text"]
	st.session_state["parecer_macro_atual"] = texto_parecer
  




def aba_daytrade(tickers):
	titulo_secao("Análise Macroeconômica")

	st.markdown("""
	<style>
	div[data-testid="stButton"] > button[kind="primary"] {
		background-color: #00E676 !important;
		color: #09090B !important;
		border: none !important;
		font-weight: 800 !important;
		letter-spacing: 0.03em;
		box-shadow: 0 0 14px rgba(0, 230, 118, 0.35);
	}
	div[data-testid="stButton"] > button[kind="primary"]:hover {
		background-color: #00C853 !important;
		color: #09090B !important;
	}
	.caixa-parecer {
		background: #0F172A;
		border: 1px solid #1E293B;
		border-top: 3px solid #00E676;
		border-radius: 10px;
		padding: 16px 18px;
		color: #E4E4E7;
		margin-top: 10px;
		margin-bottom: 14px;
		line-height: 1.55;
	}
	.caixa-parecer h1, .caixa-parecer h2, .caixa-parecer h3 {
		color: #00E676 !important;
		font-size: 1.05rem !important;
		margin-top: 14px !important;
		margin-bottom: 6px !important;
	}
	.caixa-parecer strong { color: #FAFAFA; }
	</style>
	""", unsafe_allow_html=True)

	if st.button("Atualizar Leitura Macro", use_container_width=True):
		with st.spinner("Lendo dólar, juros, commodities e notícias..."):
			try:
				gerar_parecer_macro()
			except Exception as e:
				st.error(f"Falha ao gerar parecer: {e}")

	if "parecer_macro_atual" in st.session_state:
		st.markdown(f'<div class="caixa-parecer">\n\n{st.session_state["parecer_macro_atual"]}\n\n</div>', unsafe_allow_html=True)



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
		formatos = {c: num_br for c in
			["Último", "Variação dia (%)", "Volume relativo", "IFR 14", "EMA 9", "EMA 21"]}
		tabela_html(tabela, formatos=formatos, min_largura=1000)
	else:
		st.warning("Sem dados intradiários no momento.")

	titulo_secao("Calculadora de posição (compra)")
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
	st.markdown(f"""
    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 12px 0;">
        <div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #00E676; border-radius: 8px; padding: 12px;">
            <div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Quantidade</div>
            <div style="color: #FAFAFA; font-size: 18px; font-weight: 800; margin-top: 2px;">{quantidade} ações</div>
        </div>
        <div style="background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 12px;">
            <div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Valor da Posição</div>
            <div style="color: #FAFAFA; font-size: 18px; font-weight: 800; margin-top: 2px;">{brl(quantidade * entrada)}</div>
        </div>
        <div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #FF5252; border-radius: 8px; padding: 12px;">
            <div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Perda no Stop</div>
            <div style="color: #FF5252; font-size: 18px; font-weight: 800; margin-top: 2px;">{brl(quantidade * distancia)}</div>
        </div>
        <div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #00E676; border-radius: 8px; padding: 12px;">
            <div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Alvo 2:1 / 3:1</div>
            <div style="color: #00E676; font-size: 15px; font-weight: 800; margin-top: 3px;">{brl(entrada + 2 * distancia)} <span style="color:#64748B;">|</span> {brl(entrada + 3 * distancia)}</div>
            <div style="color: #64748B; font-size: 11px; margin-top: 2px;">Lucro: {brl(quantidade * distancia * 2)} | {brl(quantidade * distancia * 3)}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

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
	destaques = pd.DataFrame(False, index=tabela.index, columns=tabela.columns)
	destaques["P/VP"] = tabela["P/VP"].notna() & (tabela["P/VP"] > 0) & (tabela["P/VP"] < 1)
	tabela_html(tabela, formatos={c: num_br for c in numericas}, destaques=destaques)
	st.caption("Verde: P/VP abaixo de 1,00. O Yahoo costuma falhar no P/VP de FIIs; "
		"confira no relatório do fundo.")

	fundo = st.selectbox("Gráfico de 1 ano do fundo", st.session_state.fiis,
		format_func=lambda t: t.replace(".SA", ""))
	try:
		historico = buscar_historico(fundo)
		corte = pd.Timestamp.now(tz=historico.index.tz) - pd.DateOffset(years=1)
		serie = historico.loc[historico.index >= corte, "Close"]
		figura = go.Figure(go.Scatter(x=serie.index, y=serie, mode="lines",
			line=dict(color="#00E676", width=2), fill="tozeroy", fillcolor="rgba(0, 230, 118, 0.12)"))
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


def aba_noticias():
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
		st.markdown(f"""
        <a href="{n['link']}" target="_blank" style="text-decoration: none;">
            <div style="background: #0F172A; border: 1px solid #1E293B; border-left: 3px solid #00E676; border-radius: 6px; padding: 12px 14px; margin-bottom: 10px;">
                <div style="color: #F0F6FC; font-size: 14px; font-weight: 600; line-height: 1.4;">{n['titulo']}</div>
                <div style="color: #64748B; font-size: 11px; margin-top: 6px;">{n['data']}</div>
            </div>
        </a>
        """, unsafe_allow_html=True)



CSS_RESUMO = """
<style>
.resumo-cartoes {
	display: grid;
	grid-template-columns: repeat(5, minmax(0, 1fr));
	gap: 8px;
	margin-bottom: 14px;
	width: 100%;
}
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
@media (max-width: 520px) {
	.resumo-cartoes { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
	.cartao { padding: 8px 7px 7px; border-radius: 8px; }
	.cartao .rot { font-size: 0.62rem; letter-spacing: 0.02em; }
	.cartao .val { font-size: clamp(0.78rem, 3.5vw, 0.98rem); }
	.cartao .var { font-size: 0.68rem; }
}
</style>
"""

# nome, símbolo no Yahoo, casas decimais, prefixo
INDICES_RESUMO = [
	("Ibovespa", "^BVSP", 0, ""),
	("Dólar", "USDBRL=X", 4, "R$ "),
	("S&P 500", "^GSPC", 2, ""),
	("Brent", "BZ=F", 2, "US$ "),
	("Bitcoin", "BTC-USD", 0, "US$ "),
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
	return variacoes


def calcular_preco_teto_barsi(ticker):
	dividendo = dividendos_12m(ticker)
	return dividendo / 0.06 if dividendo is not None and dividendo > 0 else None


def painel_radar(resultados, variacoes):
	fundamentalistas = []
	tecnicos = []
	for ticker, r in resultados.items():
		variacao = variacoes.get(ticker.replace(".SA", ""))
		if r.get("nota") is not None and r["nota"] >= 7.5 and variacao is not None and variacao < -1.5:
			fundamentalistas.append((ticker.replace(".SA", ""), r["nota"], variacao))
		try:
			teto = calcular_preco_teto_barsi(ticker)
			preco = r.get("preco")
			if teto and preco and teto > 0 and abs(preco / teto - 1) <= 0.05:
				tecnicos.append((ticker.replace(".SA", ""), preco, teto))
		except Exception:
			continue
	# Bloco visual do radar: cartão compacto integrado à paleta do terminal.
	chips_fundamentalistas = "".join(
		f'<span class="radar-chip radar-chip-fund">{html.escape(ticker)} · Nota {nota:.1f} · {pct(variacao)}</span>'
		for ticker, nota, variacao in sorted(fundamentalistas, key=lambda x: x[1], reverse=True)
	)
	chips_tecnicos = "".join(
		f'<span class="radar-chip radar-chip-barsi">{html.escape(ticker)} · Atual {brl(preco)} · Teto {brl(teto)}</span>'
		for ticker, preco, teto in sorted(tecnicos, key=lambda x: abs(x[1] / x[2] - 1))
	)
	if not chips_fundamentalistas:
		chips_fundamentalistas = '<span class="radar-empty">Nenhuma ação atende aos critérios neste momento.</span>'
	if not chips_tecnicos:
		chips_tecnicos = '<span class="radar-empty">Nenhuma ação está a até 5% do Teto Barsi calculado.</span>'
	html_radar = (
		'<style>'
		'.radar-card{background:#111827;border:1px solid #1F2937;border-radius:10px;padding:10px 12px;margin:8px 0 4px 0;}'
		'.radar-heading{display:flex;align-items:center;gap:9px;margin:0 0 11px 0;color:#F9FAFB;font-size:12px;font-weight:800;letter-spacing:1.15px;text-transform:uppercase;}'
		'.radar-heading-bar{width:3px;height:17px;border-radius:3px;background:linear-gradient(180deg,#00E676 0%,#FACC15 100%);flex:0 0 3px;}'
		'.radar-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;}'
		'.radar-label{color:#CBD5E1;font-size:11px;font-weight:800;letter-spacing:.65px;text-transform:uppercase;margin:0 0 7px 0;}'
		'.radar-chips{display:flex;flex-wrap:wrap;gap:6px;}'
		'.radar-chip{display:inline-block;background:#0B0F19;border:1px solid;border-radius:7px;padding:6px 9px;margin:0;font-size:12px;line-height:1.35;color:#F9FAFB;}'
		'.radar-chip-fund{border-color:#00E676;box-shadow:inset 0 0 0 1px rgba(0,230,118,.08);}'
		'.radar-chip-barsi{border-color:#FACC15;color:#FDE68A;}'
		'.radar-empty{color:#9CA3AF;font-size:12px;}'
		'.radar-note{color:#9CA3AF;font-size:10px;margin-top:9px;}'
		'@media(max-width:640px){.radar-grid{grid-template-columns:1fr;gap:11px;}}'
		'</style>'
		'<div class="radar-card">'
		'<div class="radar-heading"><span class="radar-heading-bar"></span>RADAR DE OPORTUNIDADES</div>'
		'<div class="radar-grid">'
		'<section><div class="radar-label">Oportunidades Fundamentalistas</div><div class="radar-chips">' + chips_fundamentalistas + '</div></section>'
		'<section><div class="radar-label">Próximos do Teto Barsi (±5%)</div><div class="radar-chips">' + chips_tecnicos + '</div></section>'
		'</div>'
		'<div class="radar-note">Radar automático e informativo: não representa recomendação de compra ou venda.</div>'
		'</div>'
	)
	st.markdown(html_radar, unsafe_allow_html=True)


def carteira_demonstracao():
	return [
		{"ticker": "PETR4", "quantidade": 100.0, "preco_medio": 34.50},
		{"ticker": "VALE3", "quantidade": 50.0, "preco_medio": 62.00},
		{"ticker": "WEGE3", "quantidade": 80.0, "preco_medio": 41.20},
		{"ticker": "ITUB4", "quantidade": 120.0, "preco_medio": 31.80},
		{"ticker": "HGLG11", "quantidade": 25.0, "preco_medio": 158.00},
	]

def inicializar_carteira():
	if "modo_real_ativo" not in st.session_state:
		st.session_state.modo_real_ativo = False
	if "minha_carteira" not in st.session_state:
		st.session_state.minha_carteira = carteira_demonstracao()

def _ler_planilha_b3_ou_csv(arquivo):
	"""Lê tanto o CSV padrão do app quanto o Excel (.xlsx) exportado da Área do Investidor da B3."""
	nome_arq = arquivo.name.lower()
	posicoes = []

	if nome_arq.endswith(".xlsx"):
		todas_abas = pd.read_excel(arquivo, sheet_name=None)
		for _, df_aba in todas_abas.items():
			if df_aba is None or df_aba.empty:
				continue
			df_aba.columns = [str(c).strip() for c in df_aba.columns]
			if "Produto" not in df_aba.columns or "Quantidade" not in df_aba.columns:
				continue

			col_preco = next((c for c in df_aba.columns if "Preço" in c or "Preco" in c), None)

			for _, linha in df_aba.iterrows():
				prod = str(linha.get("Produto", "")).strip()
				if not prod or prod.lower() in ("nan", "total"):
					continue
				ticker_limpo = prod.split(" - ")[0].strip().upper()
				t = normalizar(ticker_limpo)

				raw_q = linha.get("Quantidade", 0)
                if isinstance(raw_q, (int, float)):
                    q = float(raw_q)
                else:
                    q = numero(str(raw_q).replace(".", "").replace(",", "."))

                pm = 0.0
                if col_preco:
                    raw_p = linha.get(col_preco, 0)
                    if isinstance(raw_p, (int, float)):
                        pm = float(raw_p)
                    else:
                        p_str = str(raw_p).replace("R$", "").strip()
                        if "," in p_str:
                            p_str = p_str.replace(".", "").replace(",", ".")
                        pm = numero(p_str) or 0.0


				if t and q and q > 0:
					posicoes.append({
						"ticker": t,
						"quantidade": float(q),
						"preco_medio": float(pm) if pm > 0 else 0.01,
					})
	else:
		importada = pd.read_csv(arquivo, sep=None, engine="python", decimal=",")
		importada.columns = [str(c).strip().lower() for c in importada.columns]
		requeridas = {"ticker", "quantidade", "preco_medio"}
		if not requeridas.issubset(importada.columns):
			raise ValueError("CSV precisa conter as colunas ticker, quantidade e preco_medio.")
		for _, linha in importada.iterrows():
			t = normalizar(str(linha["ticker"]))
			q = numero(linha["quantidade"])
			pm = numero(linha["preco_medio"])
			if t and q and q > 0 and pm and pm > 0:
				posicoes.append({"ticker": t, "quantidade": float(q), "preco_medio": float(pm)})

	return posicoes


def aba_minha_carteira(resultados):
	inicializar_carteira()

	with st.expander("🔐 Acesso do Proprietário (Modo Real)"):
		senha_digitada = st.text_input("Digite sua senha para usar sua carteira real:", type="password")

	senha_correta = st.secrets.get("SENHA_CARTEIRA", "1234")
	autenticado = (senha_digitada == senha_correta and senha_digitada != "")

	if autenticado and not st.session_state.modo_real_ativo:
		st.session_state.minha_carteira = []
		st.session_state.modo_real_ativo = True
	elif not autenticado and st.session_state.modo_real_ativo:
		st.session_state.minha_carteira = carteira_demonstracao()
		st.session_state.modo_real_ativo = False

	if st.session_state.modo_real_ativo:
		st.success("🔓 Modo Privado ativado: importe seu arquivo da B3 (.xlsx) ou seu CSV.")
	else:
		st.info("ℹ️ **Modo Demonstração:** Os valores exibidos abaixo são fictícios, apenas para visualização do portfólio.")

	titulo_secao("Adicionar ou editar posição")
	opcoes_tickers = sorted(set(list(resultados.keys()) + [p["ticker"] for p in st.session_state.minha_carteira]))
	with st.form("form_adicionar_posicao", clear_on_submit=True):
		c1, c2, c3 = st.columns([2, 1, 1])
		ticker = c1.selectbox("Ticker", opcoes_tickers, format_func=lambda t: t.replace(".SA", ""))
		quantidade = c2.number_input("Quantidade", min_value=0.0001, value=1.0, step=1.0, format="%.4f")
		preco_padrao = float(resultados[ticker]["preco"]) if ticker in resultados else 10.0
		preco_medio = c3.number_input("Preço Médio (R$)", min_value=0.01, value=preco_padrao, step=0.01)
		c_btn1, c_btn2 = st.columns(2)
		adicionar = c_btn1.form_submit_button("Somar à posição", use_container_width=True)
		substituir = c_btn2.form_submit_button("Ajustar Preço Médio / Qtd", use_container_width=True)

	if adicionar or substituir:
		posicoes = st.session_state.minha_carteira
		existente = next((p for p in posicoes if p["ticker"] == ticker), None)
		if existente and adicionar:
			quantidade_anterior = existente["quantidade"]
			quantidade_total = quantidade_anterior + float(quantidade)
			existente["preco_medio"] = (
				quantidade_anterior * existente["preco_medio"] + float(quantidade) * float(preco_medio)
			) / quantidade_total
			existente["quantidade"] = quantidade_total
		elif existente and substituir:
			existente["quantidade"] = float(quantidade)
			existente["preco_medio"] = float(preco_medio)
		else:
			posicoes.append({"ticker": ticker, "quantidade": float(quantidade), "preco_medio": float(preco_medio)})
		st.session_state.minha_carteira = posicoes
		st.success("Posição atualizada na carteira.")
		st.rerun()

	st.divider()
	titulo_secao("Importar ou exportar carteira")
	c1, c2 = st.columns(2)
	with c1:
		arquivo = st.file_uploader(
			"Carregar carteira (CSV do App ou Excel .xlsx da B3)",
			type=["csv", "xlsx"],
			key="upload_carteira_csv"
		)
		if st.button("Importar Arquivo", disabled=arquivo is None, use_container_width=True):
			try:
				posicoes = _ler_planilha_b3_ou_csv(arquivo)
				if not posicoes:
					st.warning("Nenhuma posição válida encontrada no arquivo.")
				else:
					st.session_state.minha_carteira = posicoes
					if arquivo.name.lower().endswith(".xlsx"):
						st.success(f"{len(posicoes)} posição(ões) importada(s) da B3! Ajuste seu Preço Médio no formulário acima, pois a B3 exporta o preço de fechamento.")
					else:
						st.success(f"{len(posicoes)} posição(ões) importada(s).")
					st.rerun()
			except Exception as erro:
				st.error(f"Não foi possível importar o arquivo: {erro}")

	if not st.session_state.minha_carteira:
		with c2:
			st.download_button("Baixar minha carteira (CSV)", b"", file_name="minha_carteira.csv", disabled=True, use_container_width=True)
		st.info("Sua carteira ainda está vazia. Adicione uma posição ou importe um arquivo.")
		return

	st.divider()
	titulo_secao("Minhas posições")
	linhas, patrimonio, custo, dividendos_estimados = [], 0.0, 0.0, 0.0
	for posicao in st.session_state.minha_carteira:
		t = posicao["ticker"]
		try:
			r = resultados.get(t) or buscar_dados(t)
			preco_atual = r["preco"]
			valor_atual = preco_atual * posicao["quantidade"]
			valor_custo = posicao["preco_medio"] * posicao["quantidade"]
			lucro = valor_atual - valor_custo
			dy = r.get("dividendYield") or 0.0
			div_anual = valor_atual * max(0.0, dy)
			patrimonio += valor_atual
			custo += valor_custo
			dividendos_estimados += div_anual
			linhas.append({
				"Ticker": t.replace(".SA", ""),
				"Setor": r.get("setor", "Não informado"),
				"Quantidade": posicao["quantidade"],
				"Preço Médio": posicao["preco_medio"],
				"Preço Atual": preco_atual,
				"Valor Atual": valor_atual,
				"Lucro/Prejuízo": lucro,
				"DY Atual (%)": dy * 100,
			})
		except Exception:
			st.warning(f"Não foi possível atualizar {t}; posição mantida no CSV e na sessão.")

	with c2:
		csv_carteira = pd.DataFrame(st.session_state.minha_carteira, columns=["ticker", "quantidade", "preco_medio"])
		st.download_button(
			"💾 Baixar minha carteira (Backup App)",
			csv_carteira.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
			file_name="minha_carteira.csv",
			mime="text/csv",
			disabled=csv_carteira.empty,
			use_container_width=True,
		)
		if linhas:
			df_pbi = pd.DataFrame(linhas).rename(columns={
				"Preço Médio": "Preco_Medio",
				"Preço Atual": "Preco_Atual",
				"Valor Atual": "Valor_Atual",
				"Lucro/Prejuízo": "Lucro_Prejuizo",
				"DY Atual (%)": "DY_Atual_Pct",
			})
			df_pbi["Custo_Total"] = df_pbi["Quantidade"] * df_pbi["Preco_Medio"]
			df_pbi["Data_Extracao"] = datetime.now(FUSO_SAO_PAULO).strftime("%Y-%m-%d")
			st.download_button(
				"📊 Exportar Base Limpa (Power BI)",
				df_pbi.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
				file_name="carteira_powerbi.csv",
				mime="text/csv",
				use_container_width=True,
			)

	if not linhas:
		return
	lucro_total = patrimonio - custo
	retorno = lucro_total / custo * 100 if custo else 0.0
	cor_lucro = "#00E676" if lucro_total >= 0 else "#FF5252"
	st.markdown(f"""
	<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 14px 0;">
		<div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #00E676; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Patrimônio Atual</div>
			<div style="color: #FAFAFA; font-size: 17px; font-weight: 800; margin-top: 2px;">{brl(patrimonio)}</div>
		</div>
		<div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid {cor_lucro}; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Lucro / Prejuízo</div>
			<div style="color: {cor_lucro}; font-size: 17px; font-weight: 800; margin-top: 2px;">{brl(lucro_total)}</div>
			<div style="color: {cor_lucro}; font-size: 11px; font-weight: 600;">{retorno:+.2f}%</div>
		</div>
		<div style="background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Dividendos Anuais</div>
			<div style="color: #FAFAFA; font-size: 17px; font-weight: 800; margin-top: 2px;">{brl(dividendos_estimados)}</div>
		</div>
		<div style="background: #0F172A; border: 1px solid #1E293B; border-left: 3px solid #00E676; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Renda Mensal Est.</div>
			<div style="color: #00E676; font-size: 17px; font-weight: 800; margin-top: 2px;">{brl(dividendos_estimados / 12)}</div>
		</div>
	</div>
	""", unsafe_allow_html=True)

	tabela = pd.DataFrame(linhas)
	tabela_html(tabela, formatos={
		"Quantidade": lambda v: num_br(v, 4),
		**{c: (lambda v: brl(numero(v))) for c in ["Preço Médio", "Preço Atual", "Valor Atual", "Lucro/Prejuízo"]},
		"DY Atual (%)": lambda v: num_br(v, 2, "%"),
	}, min_largura=900)
	figura = go.Figure(go.Pie(labels=tabela["Setor"], values=tabela["Valor Atual"], hole=0.58,
		textinfo="label+percent", hovertemplate="%{label}<br>R$ %{value:,.2f}<extra></extra>"))
	figura.update_layout(title="Distribuição da carteira por setor", height=420)
	st.plotly_chart(figura, width="stretch")
	remover = st.multiselect("Selecionar posições para remover", [p["ticker"] for p in st.session_state.minha_carteira],
		format_func=lambda t: t.replace(".SA", ""), key="remover_posicoes")
	if st.button("Remover posições selecionadas") and remover:
		st.session_state.minha_carteira = [p for p in st.session_state.minha_carteira if p["ticker"] not in remover]
		st.rerun()
	st.caption("Os dados ficam na sessão do Streamlit. Baixe o CSV para guardar uma cópia permanente.")
	

def aba_simulador_renda_passiva():
	titulo_secao("Simulador de juros compostos")
	c1, c2 = st.columns(2)
	aporte_inicial = c1.number_input("Aporte Inicial (R$)", min_value=0.0, value=10000.0, step=1000.0)
	aporte_mensal = c2.number_input("Aporte Mensal (R$)", min_value=0.0, value=500.0, step=100.0)
	c3, c4 = st.columns(2)
	taxa_anual = c3.number_input("Taxa / Dividend Yield Anual Esperado (%)", min_value=0.0, max_value=100.0, value=8.0, step=0.5)
	anos = c4.number_input("Prazo (Anos)", min_value=1, max_value=60, value=20, step=1)
	meses = int(anos) * 12
	taxa_mensal = (1 + taxa_anual / 100) ** (1 / 12) - 1 if taxa_anual > 0 else 0.0
	patrimonio = float(aporte_inicial)
	historico = [{"Mês": 0, "Patrimônio": patrimonio, "Aportes acumulados": patrimonio}]
	aportes_acumulados = patrimonio
	for mes in range(1, meses + 1):
		patrimonio = patrimonio * (1 + taxa_mensal) + float(aporte_mensal)
		aportes_acumulados += float(aporte_mensal)
		historico.append({"Mês": mes, "Patrimônio": patrimonio, "Aportes acumulados": aportes_acumulados})
	projecao = pd.DataFrame(historico)
	renda_mensal = patrimonio * (taxa_anual / 100) / 12
	st.markdown(f"""
	<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 14px 0;">
		<div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #00E676; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Patrimônio Projetado</div>
			<div style="color: #FAFAFA; font-size: 17px; font-weight: 800; margin-top: 2px;">{brl(patrimonio)}</div>
		</div>
		<div style="background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Total Aportado</div>
			<div style="color: #FAFAFA; font-size: 17px; font-weight: 800; margin-top: 2px;">{brl(aportes_acumulados)}</div>
		</div>
		<div style="grid-column: span 2; background: #0F172A; border: 1px solid #1E293B; border-left: 3px solid #00E676; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Renda Passiva Mensal Estimada</div>
			<div style="color: #00E676; font-size: 20px; font-weight: 800; margin-top: 2px;">{brl(renda_mensal)}</div>
		</div>
	</div>
	""", unsafe_allow_html=True)

	figura = go.Figure()
	figura.add_trace(go.Scatter(x=projecao["Mês"], y=projecao["Patrimônio"], name="Patrimônio projetado", mode="lines"))
	figura.add_trace(go.Scatter(x=projecao["Mês"], y=projecao["Aportes acumulados"], name="Aportes acumulados", mode="lines"))	
	figura.update_layout(title="Evolução do patrimônio", xaxis_title="Meses", yaxis_title="Valor (R$)", hovermode="x unified", height=430)
	st.plotly_chart(figura, width="stretch")
	st.caption("Simulação matemática com taxa efetiva mensal equivalente à taxa anual informada; aportes no fim de cada mês. Não considera impostos, taxas, inflação ou oscilações dos ativos. A renda passiva é uma estimativa simples pelo DY anual informado.")



# ---------------------- Renda Fixa ----------------------
import json


@st.cache_data(ttl=86400, show_spinner=False)
def buscar_taxas_bcb():
    """Busca Selic meta (SGS 432) e IPCA acumulado em 12 meses (SGS 13522).
    Retorna valores e avisos individualmente; a simulação continua com fallback
    se a API estiver indisponível.
    """
    padroes = {"selic": 15.0, "ipca": 4.5}
    saida = {"selic": padroes["selic"], "ipca": padroes["ipca"],
             "selic_ok": False, "ipca_ok": False, "avisos": []}
    series = {"selic": "432", "ipca": "13522"}
    for chave, codigo in series.items():
        url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados/ultimos/1?formato=json"
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; SimuladorRendaFixa/1.0)"})
            with urlopen(req, timeout=8) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
            valor = float(str(dados[-1]["valor"]).replace(",", "."))
            if not (0 < valor < 100):
                raise ValueError("valor fora do intervalo esperado")
            saida[chave] = valor
            saida[chave + "_ok"] = True
        except Exception as erro:
            saida["avisos"].append(f"{chave.upper()}: API indisponível ({type(erro).__name__}); usando valor de referência de {padroes[chave]:.2f}% a.a.")
    return saida


def aliquota_ir(dias):
    if dias <= 180:
        return 0.225
    if dias <= 360:
        return 0.20
    if dias <= 720:
        return 0.175
    return 0.15


def simular_renda_fixa(valor_inicial, aporte_mensal, meses, selic, ipca,
                       cdb_pct, lci_pct, ipca_real):
    """Capitalização mensal por lotes, com IR regressivo por aporte.
    Aportes entram no fim do mês. Para títulos do Tesouro estima custódia B3
    de 0,20% a.a. sobre saldo acima de R$ 10 mil; não estima spread de compra,
    taxa da instituição nem marcação a mercado.
    """
    cdi = max(0.0, selic - 0.10)  # aproximação operacional; CDI não é a Selic
    taxas_anuais = {
        "Poupança": (1 + (0.005 if selic > 8.5 else 0.70 * selic / 100 / 12)) ** 12 - 1,
        "Tesouro Selic": selic / 100,
        "CDB": (1 + cdi / 100) ** (cdb_pct / 100) - 1,
        "LCI/LCA": (1 + cdi / 100) ** (lci_pct / 100) - 1,
        "Tesouro IPCA+": (1 + ipca / 100) * (1 + ipca_real / 100) - 1,
    }
    taxas_mensais = {k: (1 + v) ** (1 / 12) - 1 for k, v in taxas_anuais.items()}
    resultados, historicos = {}, {}
    for nome, taxa_mensal in taxas_mensais.items():
        lotes = []
        if valor_inicial > 0:
            lotes.append({"principal": float(valor_inicial), "saldo": float(valor_inicial), "idade": 0})
        historico = [{"Mês": 0, "Saldo líquido": float(valor_inicial)}]
        custo_total = 0.0
        for mes in range(1, meses + 1):
            for lote in lotes:
                lote["saldo"] *= 1 + taxa_mensal
                lote["idade"] += 1
            if nome in ("Tesouro Selic", "Tesouro IPCA+"):
                saldo_bruto = sum(l["saldo"] for l in lotes)
                # Custódia anual estimada, cobrada mensalmente apenas acima da faixa isenta.
                taxa_custodia = max(0.0, saldo_bruto - 10000.0) * ((1 + 0.002) ** (1 / 12) - 1)
                if taxa_custodia:
                    fator = max(0.0, (saldo_bruto - taxa_custodia) / saldo_bruto) if saldo_bruto else 1.0
                    for lote in lotes:
                        lote["saldo"] *= fator
                    custo_total += taxa_custodia
            if aporte_mensal > 0:
                lotes.append({"principal": float(aporte_mensal), "saldo": float(aporte_mensal), "idade": 0})
            principal_total = sum(l["principal"] for l in lotes)
            saldo_bruto = sum(l["saldo"] for l in lotes)
            imposto_estimado = 0.0
            if nome not in ("Poupança", "LCI/LCA"):
                for lote in lotes:
                    ganho = max(0.0, lote["saldo"] - lote["principal"])
                    imposto_estimado += ganho * aliquota_ir(lote["idade"] * 30)
            historico.append({"Mês": mes, "Saldo líquido": max(0.0, saldo_bruto - imposto_estimado)})
        principal_total = sum(l["principal"] for l in lotes)
        saldo_bruto = sum(l["saldo"] for l in lotes)
        imposto = 0.0
        if nome not in ("Poupança", "LCI/LCA"):
            for lote in lotes:
                ganho = max(0.0, lote["saldo"] - lote["principal"])
                imposto += ganho * aliquota_ir(lote["idade"] * 30)
        saldo_liquido = max(0.0, saldo_bruto - imposto)
        resultados[nome] = {
            "investido": principal_total,
            "rendimento": saldo_liquido - principal_total,
            "imposto": imposto,
            "custos": custo_total,
            "saldo": saldo_liquido,
            "bruto": saldo_bruto,
        }
        historicos[nome] = historico
    return resultados, historicos, cdi


def aba_renda_fixa():
    titulo_secao("Simulador e comparador de renda fixa")
    st.caption("Compare cenários estimados com aportes mensais, tributação por lote e custos de custódia do Tesouro.")
    taxas = buscar_taxas_bcb()
    if taxas["avisos"]:
        for aviso in taxas["avisos"]:
            st.caption(aviso)
    else:
        st.caption("Taxas de referência atualizadas pela API do Banco Central. Cache de 24 horas.")
    st.caption("Fontes: BCB/SGS — Selic meta (série 432) e IPCA 12 meses (série 13522). O CDI é aproximado como Selic − 0,10 p.p.; ajuste manualmente se desejar.")

    with st.expander("Taxas de mercado e premissas (editáveis)", expanded=True):
        c1, c2, c3 = st.columns(3)
        selic = c1.number_input("Meta Selic (% a.a.)", min_value=0.0, max_value=50.0, value=float(taxas["selic"]), step=0.25, key="rf_selic")
        ipca = c2.number_input("IPCA 12 meses (%)", min_value=0.0, max_value=50.0, value=float(taxas["ipca"]), step=0.1, key="rf_ipca")
        cdi_ref = max(0.0, selic - 0.10)
        st.markdown(f"""
		<div style="background: #0F172A; border: 1px solid #1E293B; border-left: 3px solid #00E676; border-radius: 8px; padding: 10px 14px; margin: 8px 0 12px 0; display: flex; justify-content: space-between; align-items: center;">
			<span style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">CDI Estimado</span>
			<span style="color: #00E676; font-size: 16px; font-weight: 800;">{cdi_ref:.2f}% a.a.</span>
		</div>
		""", unsafe_allow_html=True)

        if st.button("Atualizar taxas do Banco Central", key="rf_atualizar_bcb"):
            buscar_taxas_bcb.clear()
            st.rerun()

    titulo_secao("Parâmetros do investimento")
    c1, c2, c3 = st.columns(3)
    inicial = c1.number_input("Valor inicial (R$)", min_value=0.0, value=10000.0, step=500.0, key="rf_inicial")
    aporte = c2.number_input("Aporte mensal (R$)", min_value=0.0, value=500.0, step=50.0, key="rf_aporte")
    prazo = c3.selectbox("Prazo", [6, 12, 24, 36, 60], index=2, format_func=lambda x: f"{x} meses", key="rf_prazo")
    c4, c5, c6 = st.columns(3)
    cdb_pct = c4.number_input("CDB (% do CDI)", min_value=0.0, max_value=300.0, value=100.0, step=1.0, key="rf_cdb")
    lci_pct = c5.number_input("LCI/LCA (% do CDI)", min_value=0.0, max_value=300.0, value=90.0, step=1.0, key="rf_lci")
    ipca_real = c6.number_input("Tesouro IPCA+ — taxa real (% a.a.)", min_value=0.0, max_value=30.0, value=6.5, step=0.1, key="rf_real")

    resultados, historicos, cdi = simular_renda_fixa(float(inicial), float(aporte), int(prazo),
        float(selic), float(ipca), float(cdb_pct), float(lci_pct), float(ipca_real))
    melhor = max(resultados, key=lambda nome: resultados[nome]["saldo"])
    total_aportado = float(inicial) + float(aporte) * int(prazo)
    titulo_secao("Resultado da comparação")
    st.markdown(f"""
	<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 14px 0;">
		<div style="background: #0F172A; border: 1px solid #1E293B; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Total Investido</div>
			<div style="color: #FAFAFA; font-size: 16px; font-weight: 800; margin-top: 2px;">{brl(total_aportado)}</div>
		</div>
		<div style="background: #0F172A; border: 1px solid #1E293B; border-top: 2px solid #00E676; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Maior Saldo Líquido</div>
			<div style="color: #00E676; font-size: 16px; font-weight: 800; margin-top: 2px;">{brl(resultados[melhor]["saldo"])}</div>
		</div>
		<div style="grid-column: span 2; background: #0F172A; border: 1px solid #1E293B; border-left: 3px solid #00E676; border-radius: 8px; padding: 12px;">
			<div style="color: #94A3B8; font-size: 11px; text-transform: uppercase;">Melhor Modalidade</div>
			<div style="color: #FAFAFA; font-size: 17px; font-weight: 800; margin-top: 2px;">{melhor}</div>
		</div>
	</div>
	""", unsafe_allow_html=True)


    figura = go.Figure()
    for nome, serie in historicos.items():
        df = pd.DataFrame(serie)
        figura.add_trace(go.Scatter(x=df["Mês"], y=df["Saldo líquido"], name=nome, mode="lines",
            line={"width": 3 if nome == melhor else 2}))
    figura.update_layout(title="Evolução do patrimônio líquido", xaxis_title="Mês",
        yaxis_title="Saldo líquido (R$)", hovermode="x unified", height=470,
        paper_bgcolor="#09090B", plot_bgcolor="#09090B", font_color="#E4E4E7",
        legend={"orientation": "h", "y": -0.2}, margin={"l": 10, "r": 10, "t": 55, "b": 75})
    figura.update_xaxes(gridcolor="#27272A")
    figura.update_yaxes(gridcolor="#27272A", tickprefix="R$ ", tickformat=",.2f")
    st.plotly_chart(figura, width="stretch")

    partes = [CSS_TABELA_HTML, '<div class="tab-wrap"><table class="tab-html" style="min-width:760px"><thead><tr><th>Aplicação</th><th>Valor investido</th><th>Rendimento líquido</th><th>Imposto pago</th><th>Custos estimados</th><th>Saldo final líquido</th></tr></thead><tbody>']
    for nome, r in sorted(resultados.items(), key=lambda item: item[1]["saldo"], reverse=True):
        classe = ' class="destaque-linha"' if nome == melhor else ""
        rotulo = html.escape(nome) + ('<span class="tab-tag">MAIOR RETORNO</span>' if nome == melhor else '')
        partes.append(f'<tr{classe}><td>{rotulo}</td><td>{brl(r["investido"])}</td><td>{brl(r["rendimento"])}</td><td>{brl(r["imposto"])}</td><td>{brl(r["custos"])}</td><td>{brl(r["saldo"])}</td></tr>')
    partes.append('</tbody></table></div>')
    st.markdown("".join(partes), unsafe_allow_html=True)
    st.caption("IR aplicado por aporte/lote no resgate: 22,5% até 180 dias; 20% de 181 a 360; 17,5% de 361 a 720; 15% acima de 720 dias. Poupança e LCI/LCA consideradas isentas para pessoa física.")
    st.caption("Premissas e limitações: aportes no fim de cada mês; prazo de cada aporte considerado em blocos de 30 dias; poupança estimada sem TR (0,5% a.m. quando Selic > 8,5% a.a.; caso contrário, 70% da Selic/12); CDI aproximado pela Selic menos 0,10 p.p.; Tesouro com custódia B3 estimada em 0,20% a.a. sobre saldo acima de R$ 10 mil. Não inclui spread, taxas da instituição, come-cotas (não aplicável aos produtos listados), oscilação de preço/venda antecipada ou mudanças futuras nas taxas. Tesouro IPCA+ pode oscilar por marcação a mercado; resultado representa carregamento até o vencimento, não cotação de venda antecipada.")


# ---------------------- Calendário Econômico ----------------------
FUSO_BRASILIA = timezone(timedelta(hours=-3), "BRT")
URL_CALENDARIO_FF = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

TRADUCOES_EVENTOS = {
    "interest rate": "Taxa de Juros", "interest rate decision": "Decisão da Taxa de Juros",
    "CPI": "Inflação CPI", "core CPI": "Núcleo do CPI", "non-farm payrolls": "Payroll",
    "nonfarm payrolls": "Payroll", "GDP": "PIB", "gross domestic product": "PIB",
    "unemployment rate": "Taxa de Desemprego", "employment change": "Variação do Emprego",
    "retail sales": "Vendas no Varejo", "PPI": "Inflação ao Produtor (PPI)",
    "PMI": "Índice de Gerentes de Compras (PMI)", "consumer confidence": "Confiança do Consumidor",
    "FOMC": "Comitê de Política Monetária do Fed (FOMC)", "Fed Chair": "Presidente do Fed",
    "central bank": "Banco Central", "trade balance": "Balança Comercial",
    "industrial production": "Produção Industrial", "jobless claims": "Pedidos de Seguro-Desemprego",
    "initial jobless claims": "Pedidos Iniciais de Seguro-Desemprego",
    "building permits": "Licenças para Construção", "housing starts": "Início de Construções",
    "BoE": "Banco da Inglaterra", "ECB": "Banco Central Europeu", "BoJ": "Banco do Japão",
    "non-farm employment change": "Payroll (Criação de Vagas)", "unemployment claims": "Pedidos de Seguro-Desemprego",
    "average hourly earnings": "Ganho Médio por Hora", "durable goods orders": "Encomendas de Bens Duráveis",
    "crude oil inventories": "Estoques de Petróleo Bruto", "existing home sales": "Vendas de Imóveis Usados",
    "new home sales": "Vendas de Imóveis Novos", "core PCE price index": "Núcleo do PCE",
    "meeting minutes": "Ata da Reunião", "press conference": "Coletiva de Imprensa", "speaks": "Discursa",
    "federal funds rate": "Taxa de Juros do Fed", "main refinancing rate": "Taxa de Juros do BCE",
}


def traduzir_evento(nome):
    texto = str(nome or "Evento econômico")
    # Uma única passada (termos mais longos primeiro) para não traduzir duas vezes: "Core CPI" -> "Núcleo do CPI".
    mapa = {k.lower(): v for k, v in TRADUCOES_EVENTOS.items()}
    padrao = "|".join(re.escape(k) for k in sorted(TRADUCOES_EVENTOS, key=len, reverse=True))
    return re.sub(padrao, lambda m: mapa.get(m.group(0).lower(), m.group(0)), texto, flags=re.IGNORECASE)


def converter_horario_evento(valor):
    """Converte timestamps ISO com offset (UTC/EST/EDT) para Brasília."""
    if not valor or str(valor).strip().lower() in ("all day", "tentative", ""):
        return None
    try:
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            # O feed pode entregar hora sem offset; nesse caso considera UTC.
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(FUSO_BRASILIA)
    except (TypeError, ValueError):
        return None


UA_NAVEGADOR = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def converter_evento_ff(item):
    """Converte um item do feed Forex Factory para o formato interno do calendário."""
    horario = converter_horario_evento(item.get("date") or item.get("datetime"))
    if horario is None:
        return None
    pais = str(item.get("country") or item.get("currency") or "").upper()
    moeda = {"UNITED STATES": "USD", "US": "USD", "USA": "USD", "EU": "EUR", "EUROZONE": "EUR", "BRAZIL": "BRL", "BR": "BRL"}.get(pais, pais[:3])
    impacto_raw = str(item.get("impact") or "").lower()
    impacto = "Alto" if "high" in impacto_raw else ("Médio" if "medium" in impacto_raw else "Baixo")
    return {
        "data": horario.date(), "horario": horario.strftime("%H:%M"), "moeda": moeda,
        "pais": pais, "nome": traduzir_evento(item.get("title") or item.get("name")),
        "impacto": impacto, "atual": item.get("actual") or "—",
        "projecao": item.get("forecast") or "—", "anterior": item.get("previous") or "—",
        "origem": "Forex Factory",
    }


@st.cache_data(ttl=900, show_spinner=False)
def buscar_eventos_forexfactory():
    """Feed público do Forex Factory (usado como reserva)."""
    req = Request(URL_CALENDARIO_FF, headers={"User-Agent": UA_NAVEGADOR, "Accept": "application/json, application/xml"})
    with urlopen(req, timeout=12) as resposta:
        conteudo = resposta.read().decode("utf-8", errors="replace")
    try:
        bruto = json.loads(conteudo)
        if isinstance(bruto, dict):
            bruto = bruto.get("events", bruto.get("data", []))
    except json.JSONDecodeError:
        raiz = ET.fromstring(conteudo)
        bruto = []
        for item in raiz.findall(".//event"):
            bruto.append({
                "title": item.findtext("title") or item.findtext("name"),
                "country": item.findtext("country"), "date": item.findtext("date") or item.findtext("datetime"),
                "impact": item.findtext("impact"), "forecast": item.findtext("forecast"),
                "previous": item.findtext("previous"), "actual": item.findtext("actual"),
            })
    eventos = []
    for item in bruto or []:
        if isinstance(item, dict):
            evento = converter_evento_ff(item)
            if evento:
                eventos.append(evento)
    return eventos


def buscar_eventos_economicos_semana():
    """Agenda da semana pelo feed gratuito do Forex Factory. Retorna (eventos, texto_da_fonte)."""
    return buscar_eventos_forexfactory(), "Forex Factory (agenda da semana)"


def adicionar_eventos_brl():
    with st.expander("＋ Adicionar / consultar eventos do Brasil (BRL)", expanded=False):
        st.caption("Inclua datas oficiais de Copom/Selic, IPCA, IBC-Br, Boletim Focus ou outros compromissos econômicos brasileiros. Os eventos adicionados ficam disponíveis nesta sessão.")
        with st.form("form_evento_brl", clear_on_submit=True):
            c1, c2 = st.columns(2)
            data_evento = c1.date_input("Data do evento", value=date.today(), key="cal_brl_data")
            hora_evento = c2.time_input("Horário de Brasília", value=datetime.now().replace(hour=9, minute=0, second=0, microsecond=0).time(), key="cal_brl_hora")
            nome_evento = st.text_input("Evento", placeholder="Ex.: IPCA — divulgação mensal", key="cal_brl_nome")
            c3, c4 = st.columns(2)
            impacto_evento = c3.selectbox("Impacto", ["Alto", "Médio", "Baixo"], key="cal_brl_impacto")
            valor_evento = c4.text_input("Atual / projeção / anterior (opcional)", placeholder="Ex.: 0,45% / 0,40% / 0,38%")
            enviado = st.form_submit_button("Adicionar evento BRL")
            if enviado:
                if nome_evento.strip():
                    # Separa "atual / projeção / anterior" para permitir a comparação automática.
                    partes = [p.strip() for p in valor_evento.split("/")] if valor_evento.strip() else []
                    partes = (partes + ["", "", ""])[:3]
                    st.session_state.setdefault("cal_eventos_brl", []).append({
                        "data": data_evento, "horario": hora_evento.strftime("%H:%M"), "moeda": "BRL",
                        "pais": "BRASIL", "nome": traduzir_evento(nome_evento.strip()), "impacto": impacto_evento,
                        "atual": partes[0] or "—", "projecao": partes[1] or "—", "anterior": partes[2] or "—",
                        "origem": "Adicionado por você",
                    })
                    st.success("Evento BRL adicionado.")
                else:
                    st.warning("Informe o nome do evento.")
        cadastrados = st.session_state.get("cal_eventos_brl", [])
        if cadastrados:
            st.write("**Eventos BRL cadastrados nesta sessão**")
            for i, evento in enumerate(cadastrados):
                c1, c2 = st.columns([5, 1])
                c1.caption(f"{evento['data'].strftime('%d/%m/%Y')} · {evento['horario']} · {evento['nome']}")
                if c2.button("Remover", key=f"cal_remover_{i}"):
                    cadastrados.pop(i)
                    st.rerun()


# ---------- Calendário interativo: explicações, comparação e notícias ----------
import unicodedata
from urllib.parse import quote
from zoneinfo import ZoneInfo
from datetime import time as dt_time
from concurrent.futures import ThreadPoolExecutor

URL_GOOGLE_NEWS = "https://news.google.com/rss/search?q={consulta}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
NIVEL_IMPACTO = {"Alto": 3, "Médio": 2, "Baixo": 1}
LIMITE_NOTICIAS_AUTOMATICAS = 20   # acima disso, as notícias carregam por botão para não sobrecarregar o Google News
VALIDADE_NOTICIAS = 1800           # 30 minutos
VALIDADE_FALHA_NOTICIAS = 120      # tenta de novo em 2 minutos se a busca falhar

PAISES_NOTICIAS = {
    "USD": "EUA", "BRL": "Brasil", "EUR": "zona do euro", "GBP": "Reino Unido", "JPY": "Japão",
    "CNY": "China", "CAD": "Canadá", "AUD": "Austrália", "CHF": "Suíça", "NZD": "Nova Zelândia",
}

# A ordem importa: a primeira entrada cujas chaves aparecem no nome do evento é usada.
# "invertido": True quando um número acima do esperado é negativo para a economia/moeda (ex.: desemprego).
EXPLICACOES_INDICADORES = [
    {
        "chaves": ["discursa", "speaks", "coletiva de imprensa", "ata da reuniao", "testif"],
        "titulo": "Discurso / Ata de Banco Central",
        "invertido": False,
        "mede": "Falas de presidentes e diretores de bancos centrais (Fed, BCE, Banco Central do Brasil) ou a ata da última reunião de juros. Não traz um número: o mercado reage ao tom, se é mais duro (juros altos por mais tempo) ou mais brando (cortes à vista).",
        "acima": "Tom mais duro que o esperado (preocupação com inflação, juros altos por mais tempo): a Bolsa costuma cair e a moeda do país se fortalece. Se for o Fed, o dólar tende a subir frente ao real.",
        "abaixo": "Tom mais brando que o esperado (sinal de corte de juros): a Bolsa costuma subir e a moeda do país perde força. Se for o Fed, o dólar tende a cair frente ao real e a B3 costuma se beneficiar.",
    },
    {
        "chaves": ["ganho medio por hora", "average hourly earnings", "salario", "earnings"],
        "titulo": "Salários (Ganho Médio por Hora)",
        "invertido": False,
        "mede": "Quanto os salários subiram no período. Salário subindo rápido alimenta o consumo e a inflação de serviços, por isso os bancos centrais acompanham de perto.",
        "acima": "Salários acima do esperado reforçam o risco de inflação e de juros altos por mais tempo: pressão sobre a Bolsa e dólar mais forte quando o dado é dos EUA.",
        "abaixo": "Salários abaixo do esperado aliviam a inflação e aumentam as apostas em corte de juros: tende a ajudar a Bolsa e enfraquecer o dólar quando o dado é dos EUA.",
    },
    {
        "chaves": ["bens duraveis", "durable goods", "producao industrial", "industrial production"],
        "titulo": "Indústria (Produção Industrial / Bens Duráveis)",
        "invertido": False,
        "mede": "O ritmo da produção das fábricas ou das encomendas de bens que duram anos (máquinas, veículos, eletrodomésticos). Mostra se empresas estão investindo e produzindo mais.",
        "acima": "Indústria acima do esperado mostra economia forte: favorece ações cíclicas e a moeda do país, mas pode adiar cortes de juros. Dado americano forte costuma fortalecer o dólar.",
        "abaixo": "Indústria abaixo do esperado indica desaceleração: pesa sobre ações cíclicas e aumenta as apostas em juros menores. Dado americano fraco tende a enfraquecer o dólar.",
    },
    {
        "chaves": ["imoveis", "home sales", "licencas para construcao", "inicio de construcoes", "housing", "building permits"],
        "titulo": "Setor Imobiliário",
        "invertido": False,
        "mede": "Vendas de imóveis, licenças e início de novas construções. É um setor muito sensível aos juros e antecipa o ritmo da economia.",
        "acima": "Dado imobiliário acima do esperado mostra economia resistente aos juros: pode adiar cortes e fortalecer o dólar quando é dos EUA; positivo para construtoras e bancos.",
        "abaixo": "Dado imobiliário abaixo do esperado mostra que os juros estão freando a economia: reforça apostas de corte de juros, o que tende a enfraquecer o dólar e ajudar a Bolsa.",
    },
    {
        "chaves": ["seguro-desemprego", "jobless claims", "claimant", "taxa de desemprego", "unemployment", "desemprego"],
        "titulo": "Desemprego / Pedidos de Seguro-Desemprego",
        "invertido": True,
        "mede": "A parcela da força de trabalho sem emprego (taxa de desemprego) ou os novos pedidos semanais de seguro-desemprego, um termômetro rápido do mercado de trabalho. Aqui, número maior significa economia mais fraca.",
        "acima": "Desemprego ou pedidos acima do esperado indicam economia esfriando. O mercado passa a esperar juros menores, o que pode ajudar a Bolsa no curto prazo, mas uma piora forte gera medo de recessão. Se o dado for dos EUA, o dólar tende a perder força frente ao real.",
        "abaixo": "Desemprego abaixo do esperado mostra mercado de trabalho aquecido, o que pressiona salários e inflação. Os juros tendem a ficar altos por mais tempo: pressão sobre a Bolsa e dólar mais forte se o dado for americano.",
    },
    {
        "chaves": ["payroll", "folha de pagamento", "variacao do emprego", "employment", "emprego", "adp", "caged", "jolts"],
        "titulo": "Payroll / Criação de Empregos",
        "invertido": False,
        "mede": "Quantas vagas de trabalho foram criadas no período (Payroll nos EUA, fora do setor agrícola; Caged no Brasil). É um dos dados que mais mexem com os mercados no mundo.",
        "acima": "Mais vagas que o esperado indicam economia forte, mas também risco de inflação e juros altos por mais tempo. Com dado americano forte, o dólar costuma subir e a Bolsa brasileira pode cair com a saída de capital de emergentes.",
        "abaixo": "Menos vagas que o esperado sinalizam desaceleração e aumentam as apostas em corte de juros. Com dado americano fraco, o dólar tende a cair e emergentes como o Brasil costumam se beneficiar, desde que o número não indique recessão.",
    },
    {
        "chaves": ["taxa de juros", "juros", "selic", "copom", "fomc", "fed", "interest rate", "cash rate", "refinancing rate", "funds rate", "policy rate", "bank rate",
                   "banco central", "banco da inglaterra", "banco do japao"],
        "titulo": "Taxa de Juros (Selic / Fed / Bancos Centrais)",
        "invertido": False,
        "mede": "A taxa básica definida pelo banco central (Selic pelo Copom no Brasil, Fed Funds pelo FOMC nos EUA). É o \"preço do dinheiro\": guia o custo do crédito, dos financiamentos e o rendimento da renda fixa. Discursos de dirigentes do banco central dão pistas sobre os próximos passos.",
        "acima": "Juros acima do esperado deixam o crédito mais caro e a renda fixa mais atraente, o que costuma pesar sobre a Bolsa (varejo, construção e empresas endividadas sofrem mais; bancos resistem melhor). A moeda de quem subiu os juros se fortalece: Fed mais duro → dólar mais forte e alta do USD/BRL; Selic mais alta → real tende a se valorizar.",
        "abaixo": "Juros abaixo do esperado barateiam o crédito e reduzem o atrativo da renda fixa, o que costuma animar a Bolsa, principalmente empresas de crescimento, varejo e construção. A moeda de quem cortou mais tende a perder força: Fed mais brando → dólar mais fraco e alívio para o Brasil; Selic mais baixa → real pode se desvalorizar.",
    },
    {
        "chaves": ["inflacao", "cpi", "ipca", "ppi", "pce", "igp", "precos ao consumidor", "precos ao produtor"],
        "titulo": "Inflação (CPI / IPCA / PPI)",
        "invertido": False,
        "mede": "A variação dos preços ao consumidor (CPI nos EUA, IPCA no Brasil) ou ao produtor (PPI), que costuma antecipar a inflação ao consumidor. É o principal dado que os bancos centrais acompanham para decidir os juros.",
        "acima": "Inflação acima da projeção aumenta a chance de juros mais altos por mais tempo: a Bolsa costuma cair e os juros futuros sobem. Se for nos EUA, o dólar tende a se fortalecer frente ao real; se for o IPCA, o mercado aposta em Selic mais alta, o que pode sustentar o real, mas pesa sobre ações domésticas.",
        "abaixo": "Inflação abaixo da projeção abre espaço para cortes de juros. A Bolsa tende a subir, especialmente setores sensíveis a juros (varejo, construção, imobiliário). Nos EUA, isso costuma enfraquecer o dólar e favorecer emergentes; no Brasil, reforça apostas de queda da Selic.",
    },
    {
        "chaves": ["pib", "gdp", "ibc-br", "produto interno"],
        "titulo": "PIB / GDP",
        "invertido": False,
        "mede": "A soma de tudo o que a economia produziu no período (o IBC-Br é a prévia mensal calculada pelo Banco Central). Mostra se o país está crescendo ou encolhendo.",
        "acima": "Crescimento acima do esperado melhora a projeção de lucro das empresas e tende a favorecer a Bolsa e a moeda local. Mas, se a economia já está aquecida, pode reforçar a expectativa de juros mais altos.",
        "abaixo": "Crescimento abaixo do esperado reduz as perspectivas de lucro e pesa sobre a Bolsa e a moeda local. Em compensação, aumenta as chances de cortes de juros mais à frente.",
    },
    {
        "chaves": ["pmi", "gerentes de compras", "ism manufacturing", "ism services", "ism non"],
        "titulo": "PMI (Índice de Gerentes de Compras)",
        "invertido": False,
        "mede": "Pesquisa com gerentes de compras da indústria ou de serviços. Acima de 50 indica expansão; abaixo de 50, contração. É um dos primeiros sinais do rumo da economia no mês.",
        "acima": "PMI acima do esperado mostra atividade mais forte: favorece ações cíclicas (indústria, commodities) e a moeda do país. No caso da China, ajuda mineradoras e siderúrgicas da B3, como Vale.",
        "abaixo": "PMI abaixo do esperado, sobretudo abaixo de 50, sugere desaceleração: pesa sobre ações cíclicas e commodities e reforça apostas de juros menores.",
    },
    {
        "chaves": ["varejo", "retail"],
        "titulo": "Vendas no Varejo",
        "invertido": False,
        "mede": "A variação das vendas do comércio, ligada ao consumo das famílias, que é o maior componente do PIB.",
        "acima": "Vendas acima do esperado mostram consumo forte: bom para ações de varejo, mas pode adiar cortes de juros. Dado americano forte costuma fortalecer o dólar.",
        "abaixo": "Vendas abaixo do esperado indicam consumo fraco: pesa sobre varejistas, mas aumenta as chances de juros menores. Dado americano fraco tende a enfraquecer o dólar.",
    },
    {
        "chaves": ["balanca comercial", "trade balance"],
        "titulo": "Balança Comercial",
        "invertido": False,
        "mede": "A diferença entre exportações e importações. Superávit (saldo positivo) significa mais moeda estrangeira entrando no país do que saindo.",
        "acima": "Saldo acima do esperado indica mais entrada de moeda estrangeira: no Brasil, tende a valorizar o real (dólar mais barato) e favorecer exportadoras de commodities. Nos EUA, um déficit menor tende a apoiar o dólar.",
        "abaixo": "Saldo abaixo do esperado indica menos entrada de moeda estrangeira, o que pode pressionar a moeda local (dólar mais caro no Brasil).",
    },
    {
        "chaves": ["estoques de petroleo", "petroleo", "crude", "oil inventor", "eia", "api weekly"],
        "titulo": "Estoques de Petróleo",
        "invertido": True,
        "mede": "A variação semanal dos estoques de petróleo bruto nos EUA (relatórios da EIA e do API). Estoques subindo indicam oferta sobrando ou demanda fraca.",
        "acima": "Estoques acima do esperado (aumento maior ou queda menor) tendem a derrubar o preço do petróleo, pesando sobre Petrobras (PETR3/PETR4), PRIO e outras petroleiras da B3.",
        "abaixo": "Estoques abaixo do esperado tendem a fazer o petróleo subir, favorecendo as petroleiras da B3. Petróleo mais caro também pode pressionar a inflação e ajudar moedas de países exportadores.",
    },
    {
        "chaves": ["confianca", "consumer confidence", "sentimento do consumidor", "consumer sentiment", "michigan"],
        "titulo": "Confiança do Consumidor",
        "invertido": False,
        "mede": "Pesquisa sobre como os consumidores avaliam a economia e as próprias finanças (Conference Board e Universidade de Michigan nos EUA, FGV no Brasil). Antecipa o comportamento do consumo.",
        "acima": "Confiança acima do esperado sugere consumo firme nos próximos meses: positivo para o varejo e para a Bolsa, com leve suporte à moeda local.",
        "abaixo": "Confiança abaixo do esperado sinaliza consumidores retraídos: negativo para o varejo e para a Bolsa, e pode reforçar apostas de juros menores.",
    },
]

EXPLICACAO_GENERICA = {
    "titulo": "Indicador econômico",
    "invertido": False,
    "mede": "Indicador do calendário econômico que ainda não tem explicação detalhada aqui. Compare o resultado com a projeção: a surpresa em relação ao esperado é o que mais move os preços.",
    "acima": "Em indicadores de atividade (produção, vendas, crescimento), um número acima do esperado indica economia mais forte: tende a favorecer a moeda do país e pode elevar a expectativa de juros.",
    "abaixo": "Em indicadores de atividade, um número abaixo do esperado indica economia mais fraca: tende a enfraquecer a moeda do país e aumentar as apostas em juros menores.",
}


def sem_acento(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


def explicacao_do_evento(nome):
    alvo = sem_acento(nome)
    for item in EXPLICACOES_INDICADORES:
        if any(chave in alvo for chave in item["chaves"]):
            return item
    return EXPLICACAO_GENERICA


def valor_numerico(texto):
    """Converte '0.3%', '215K', '-1,2M' ou '10,50%' em número para comparação."""
    t = str(texto or "").strip()
    if not t or t in ("—", "-"):
        return None
    sufixo = re.search(r"([KMBT])\s*%?\s*$", t, re.IGNORECASE)
    fator = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}[sufixo.group(1).upper()] if sufixo else 1
    num = re.sub(r"[^0-9,.\-]", "", t)
    if not re.search(r"\d", num):
        return None
    if "," in num and "." in num:
        num = num.replace(".", "").replace(",", ".")
    elif "," in num:
        num = num.replace(",", ".")
    try:
        return float(num) * fator
    except ValueError:
        return None


try:
    FUSO_SAO_PAULO = ZoneInfo("America/Sao_Paulo")
except Exception:
    FUSO_SAO_PAULO = FUSO_BRASILIA


def evento_ja_passou(evento):
    """True se a data/hora do evento (horário de Brasília) já passou."""
    try:
        hora, minuto = (int(x) for x in str(evento.get("horario", "23:59"))[:5].split(":"))
    except ValueError:
        hora, minuto = 23, 59
    momento = datetime.combine(evento["data"], dt_time(hora, minuto), tzinfo=FUSO_SAO_PAULO)
    return datetime.now(FUSO_SAO_PAULO) >= momento


def consulta_resultado_oficial(evento):
    nome = re.sub(r"\s+", " ", re.sub(r"[()\[\]]", " ", str(evento.get("nome", "")))).strip()
    pais = PAISES_NOTICIAS.get(evento.get("moeda", ""), "")
    data_txt = evento["data"].strftime("%d/%m/%Y") if hasattr(evento.get("data"), "strftime") else ""
    return " ".join(x for x in (nome, pais, "resultado", data_txt) if x)


def link_resultado_oficial(evento):
    """Busca no Google News pelo resultado oficial do evento na data da divulgação."""
    return f"https://news.google.com/search?q={quote(consulta_resultado_oficial(evento))}&hl=pt-BR&gl=BR&ceid=BR:pt-419"


# Primeiro percentual ou número com unidade na manchete: +1,5% · -0,3% · 3,1% · 215 mil · 0,25 p.p.
PADRAO_VALOR_MANCHETE = re.compile(
    r"(?<![\w,.])([+\-−]?\d{1,3}(?:\.\d{3})*(?:,\d+)?|[+\-−]?\d+(?:[.,]\d+)?)"
    r"\s?(%|p\.\s?p\.?|pontos? percentua(?:l|is)|mil\b|milh(?:ão|ões)\b|bilh(?:ão|ões)\b|vagas\b)",
    re.IGNORECASE,
)


def extrair_valor_manchete(titulo):
    achado = PADRAO_VALOR_MANCHETE.search(str(titulo or ""))
    if not achado:
        return None
    numero_txt, unidade = achado.group(1).replace("−", "-"), achado.group(2).strip()
    unidade = "%" if unidade == "%" else " " + re.sub(r"\s+", "", unidade) if unidade.lower().startswith("p.") else " " + unidade
    return f"{numero_txt}{unidade}".replace(" %", "%")


@st.cache_data(ttl=1800, show_spinner=False)
def buscar_resultado_noticia(consulta, data_evento_iso):
    """Lê o RSS do Google News Brasil e pega a 1ª manchete (do dia do evento em diante) com um número divulgado."""
    url = URL_GOOGLE_NEWS.format(consulta=quote(consulta))
    req = Request(url, headers={"User-Agent": UA_NAVEGADOR})
    with urlopen(req, timeout=8) as resposta:
        feed = feedparser.parse(resposta.read())
    data_evento = date.fromisoformat(data_evento_iso)
    candidatas = []
    for entrada in feed.entries:
        publicado = entrada.get("published_parsed")
        dt = datetime(*publicado[:6], tzinfo=timezone.utc).astimezone(FUSO_BRASILIA) if publicado else None
        if dt is not None and dt.date() < data_evento:
            continue  # notícia antiga, de antes da divulgação
        fonte = entrada["source"].get("title", "") if isinstance(entrada.get("source"), dict) else ""
        titulo = entrada.get("title", "")
        if fonte and titulo.endswith(f" - {fonte}"):
            titulo = titulo[: -len(f" - {fonte}")]
        candidatas.append({"titulo": titulo, "link": entrada.get("link", ""), "fonte": fonte,
                           "valor": extrair_valor_manchete(titulo), "data": dt})
    candidatas.sort(key=lambda c: c["data"] or datetime(1970, 1, 1, tzinfo=timezone.utc))
    com_valor = [c for c in candidatas if c["valor"]]
    if com_valor:
        return com_valor[0]  # primeira manchete publicada com número = o mais perto da divulgação
    return candidatas[0] if candidatas else None


def anexar_resultados_noticias(eventos, limite=20):
    """Para eventos já passados sem número no feed, busca o valor nas manchetes (em paralelo)."""
    pendentes = [e for e in eventos if valor_numerico(e.get("atual")) is None and evento_ja_passou(e)][:limite]
    if not pendentes:
        return

    def buscar(evento):
        try:
            return buscar_resultado_noticia(consulta_resultado_oficial(evento), evento["data"].isoformat())
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=6) as executor:
        for evento, resultado in zip(pendentes, executor.map(buscar, pendentes)):
            evento["resultado_noticia"] = resultado


def comparar_resultado(evento):
    atual = valor_numerico(evento.get("atual"))
    projecao = valor_numerico(evento.get("projecao"))
    if atual is None:
        return "divulgado" if evento_ja_passou(evento) else "aguardando"
    if projecao is None:
        return "sem_projecao"
    if abs(atual - projecao) < 1e-9:
        return "em_linha"
    return "acima" if atual > projecao else "abaixo"


def resultado_favoravel(status, invertido):
    """True = favorável à moeda do país (padrão Investing.com), False = desfavorável, None = neutro."""
    if status not in ("acima", "abaixo"):
        return None
    favoravel = status == "acima"
    return (not favoravel) if invertido else favoravel


COR_TOURO_ATIVO = "#FF3B30"
COR_TOURO_APAGADO = "#334155"


def svg_cabeca_touro(cor):
    """Cabeça de touro minimalista em SVG (14x14): chifres curvos, rosto afunilado e narinas."""
    return (
        '<svg class="touro-svg" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true">'
        f'<path fill="{cor}" d="M1.5 3.2c.3 3.4 2.3 5.4 4.9 5.9L6 11.2c0 4.1 2.4 8.4 6 9.6 3.6-1.2 6-5.5 6-9.6l-.4-2.1'
        'c2.6-.5 4.6-2.5 4.9-5.9-1.7 2.3-4.1 3.4-6.6 3.5H8.1C5.6 6.6 3.2 5.5 1.5 3.2z"/>'
        '<circle cx="10.2" cy="17.2" r="0.95" fill="#0B1220"/><circle cx="13.8" cy="17.2" r="0.95" fill="#0B1220"/>'
        '</svg>'
    )


def icone_touros(impacto):
    """3 cabeças de touro: vermelhas conforme o impacto (Alto=3, Médio=2, Baixo=1) e o restante apagado."""
    nivel = NIVEL_IMPACTO.get(impacto, 1)
    icones = "".join(svg_cabeca_touro(COR_TOURO_ATIVO if i < nivel else COR_TOURO_APAGADO) for i in range(3))
    return f'<span class="cal-touros" title="Impacto {html.escape(str(impacto))}">{icones}</span>'


def html_cabecalho_evento(evento, status, favoravel):
    cor_atual = "#F9FAFB"
    if favoravel is True:
        cor_atual = "#00E676"
    elif favoravel is False:
        cor_atual = "#FF5252"
    atual = html.escape(str(evento.get("atual") or "—"))
    projecao = html.escape(str(evento.get("projecao") or "—"))
    anterior = html.escape(str(evento.get("anterior") or "—"))
    if status == "aguardando":
        valor_atual = "⏳ Aguardando"
    elif status == "divulgado":
        noticia = evento.get("resultado_noticia") or {}
        link = html.escape(noticia.get("link") or link_resultado_oficial(evento), quote=True)
        if noticia.get("valor"):
            valor_atual = f'<a class="cal-link-divulgado cal-valor-noticia" href="{link}" target="_blank" rel="noopener noreferrer">{html.escape(noticia["valor"])}</a>'
        else:
            valor_atual = f'<a class="cal-link-divulgado" href="{link}" target="_blank" rel="noopener noreferrer">✅ Divulgado (ver resultado)</a>'
    else:
        valor_atual = atual
    return (
        '<div class="cal-card">'
        f'<span class="cal-card-hora">{html.escape(str(evento.get("horario", "—")))}</span>'
        f'<span class="cal-card-moeda">{html.escape(str(evento.get("moeda", "—")))}</span>'
        f'{icone_touros(evento.get("impacto", "Baixo"))}'
        f'<span class="cal-card-nome">{html.escape(str(evento.get("nome", "Evento econômico")))}</span>'
        '<span class="cal-card-valores">'
        f'<span>Atual <b style="color:{cor_atual}">{valor_atual}</b></span>'
        f'<span>Proj. <b>{projecao}</b></span><span>Ant. <b>{anterior}</b></span>'
        '</span>' + html_manchete_resultado(evento, status) + '</div>'
    )


def html_manchete_resultado(evento, status):
    noticia = evento.get("resultado_noticia") if status == "divulgado" else None
    if not noticia or not noticia.get("titulo"):
        return ""
    titulo = noticia["titulo"]
    if len(titulo) > 120:
        titulo = titulo[:117].rsplit(" ", 1)[0] + "…"
    link = html.escape(noticia.get("link") or link_resultado_oficial(evento), quote=True)
    fonte = f' · {html.escape(noticia["fonte"])}' if noticia.get("fonte") else ""
    return (f'<a class="cal-manchete" href="{link}" target="_blank" rel="noopener noreferrer">'
            f'📰 {html.escape(titulo)}<span class="cal-manchete-fonte">{fonte}</span></a>')


def html_resumo_numeros(evento, status, favoravel):
    cor_atual = "#F9FAFB"
    if favoravel is True:
        cor_atual = "#00E676"
    elif favoravel is False:
        cor_atual = "#FF5252"
    etiquetas = {
        "acima": ("▲ Acima da Projeção", "tag-acima"),
        "abaixo": ("▼ Abaixo da Projeção", "tag-abaixo"),
        "em_linha": ("● Em linha com a Projeção", "tag-neutra"),
        "aguardando": ("⏳ Aguardando Divulgação", "tag-aguardando"),
        "divulgado": ("✅ Divulgado (ver resultado)", "tag-divulgado"),
        "sem_projecao": ("Divulgado · sem projeção para comparar", "tag-neutra"),
    }
    texto_tag, classe_tag = etiquetas[status]
    if status in ("acima", "abaixo") and favoravel is not None:
        classe_tag = "tag-acima" if favoravel else "tag-abaixo"
    cartoes = ""
    for rotulo, chave, cor in (("Atual", "atual", cor_atual), ("Projeção", "projecao", "#E5E7EB"), ("Anterior", "anterior", "#9CA3AF")):
        valor = html.escape(str(evento.get(chave) or "—"))
        if chave == "atual" and status == "divulgado":
            noticia = evento.get("resultado_noticia") or {}
            valor = html.escape(noticia["valor"]) if noticia.get("valor") else "✅ Divulgado"
        elif chave == "atual" and status == "aguardando":
            valor = "⏳"
        cartoes += f'<div class="cal-num"><div class="cal-num-rotulo">{rotulo}</div><div class="cal-num-valor" style="color:{cor}">{valor}</div></div>'
    origem = html.escape(str(evento.get("origem", "Forex Factory")))
    if status == "divulgado":
        noticia = evento.get("resultado_noticia") or {}
        link = html.escape(noticia.get("link") or link_resultado_oficial(evento), quote=True)
        if noticia.get("valor"):
            texto_tag = "✅ Divulgado · número da manchete"
        etiqueta = f'<a class="cal-tag {classe_tag}" href="{link}" target="_blank" rel="noopener noreferrer">{texto_tag} ↗</a>'
    else:
        etiqueta = f'<span class="cal-tag {classe_tag}">{texto_tag}</span>'
    return f'<div class="cal-nums">{cartoes}</div><div class="cal-tags">{etiqueta}<span class="cal-fonte">Fonte: {origem}</span></div>'


def html_explicacao(explic, status):
    def cenario(rotulo, texto, ativo):
        classe = "cal-cenario ativo" if ativo else "cal-cenario"
        marca = '<span class="cal-hoje">resultado atual</span>' if ativo else ""
        return f'<div class="{classe}"><div class="cal-cenario-rotulo">{rotulo}{marca}</div><div>{html.escape(texto)}</div></div>'
    return (
        f'<div class="cal-bloco"><div class="cal-bloco-titulo">O que significa · {html.escape(explic["titulo"])}</div>'
        f'<div class="cal-bloco-texto">{html.escape(explic["mede"])}</div>'
        f'<div class="cal-bloco-titulo" style="margin-top:12px">Como impacta a Bolsa e o Dólar</div>'
        + cenario("▲ Se vier acima do esperado", explic["acima"], status == "acima")
        + cenario("▼ Se vier abaixo do esperado", explic["abaixo"], status == "abaixo")
        + "</div>"
    )


def consulta_noticias(evento):
    nome = str(evento.get("nome", ""))
    nome = re.sub(r"\b[mqy]/[mqy]\b", " ", nome, flags=re.IGNORECASE)
    nome = re.sub(r"[()\[\]]", " ", nome)
    nome = re.sub(r"\s+", " ", nome).strip()
    pais = PAISES_NOTICIAS.get(evento.get("moeda", ""), "")
    if pais and sem_acento(pais) not in sem_acento(nome):
        nome = f"{nome} {pais}"
    return f"{nome} mercado"


def baixar_noticias(consulta):
    """Busca as 3 notícias mais recentes no RSS do Google News Brasil. Retorna None se falhar."""
    url = URL_GOOGLE_NEWS.format(consulta=quote(consulta))
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; CalendarioEconomico/1.0)"})
        with urlopen(req, timeout=8) as resposta:
            conteudo = resposta.read()
    except Exception:
        return None
    feed = feedparser.parse(conteudo)
    itens = []
    for entrada in feed.entries:
        publicado = entrada.get("published_parsed")
        dt = datetime(*publicado[:6], tzinfo=timezone.utc).astimezone(FUSO_BRASILIA) if publicado else None
        fonte = ""
        if isinstance(entrada.get("source"), dict):
            fonte = entrada["source"].get("title", "")
        titulo = entrada.get("title", "Sem título")
        if fonte and titulo.endswith(f" - {fonte}"):
            titulo = titulo[: -len(f" - {fonte}")]
        itens.append({"titulo": titulo, "link": entrada.get("link", ""), "fonte": fonte, "data": dt})
    itens.sort(key=lambda x: x["data"] or datetime(1970, 1, 1, tzinfo=timezone.utc), reverse=True)
    return itens[:3]


def noticias_para(consultas):
    """Cache por sessão: busca em paralelo só o que falta ou expirou."""
    cache = st.session_state.setdefault("cal_noticias_cache", {})
    agora = time.time()

    def expirado(c):
        if c not in cache:
            return True
        quando, itens = cache[c]
        return agora - quando > (VALIDADE_FALHA_NOTICIAS if itens is None else VALIDADE_NOTICIAS)

    faltando = [c for c in dict.fromkeys(consultas) if expirado(c)]
    if faltando:
        with ThreadPoolExecutor(max_workers=6) as executor:
            for consulta, itens in zip(faltando, executor.map(baixar_noticias, faltando)):
                cache[consulta] = (agora, itens)
    return {c: cache[c][1] for c in consultas if c in cache}


def renderizar_noticias(itens):
    if itens is None:
        st.caption("Não foi possível buscar notícias agora. Tente novamente em alguns minutos.")
        return
    if not itens:
        st.caption("Nenhuma notícia recente encontrada para este evento.")
        return
    linhas = ""
    for item in itens:
        titulo = html.escape(item["titulo"])
        link = html.escape(item["link"], quote=True)
        meta = " · ".join(x for x in (item["fonte"], item["data"].strftime("%d/%m %H:%M") if item["data"] else "") if x)
        linhas += f'<a class="cal-noticia" href="{link}" target="_blank" rel="noopener noreferrer"><div class="cal-noticia-titulo">{titulo}</div><div class="cal-noticia-meta">{html.escape(meta)}</div></a>'
    st.markdown(f'<div class="cal-noticias">{linhas}</div>', unsafe_allow_html=True)


def renderizar_evento_interativo(evento, indice, noticias_prontas, carregar_auto):
    explic = explicacao_do_evento(evento.get("nome", ""))
    status = comparar_resultado(evento)
    favoravel = resultado_favoravel(status, explic["invertido"])
    st.markdown(html_cabecalho_evento(evento, status, favoravel), unsafe_allow_html=True)
    with st.expander("Ver análise, projeção e notícias", expanded=False):
        st.markdown(html_resumo_numeros(evento, status, favoravel), unsafe_allow_html=True)
        st.markdown(html_explicacao(explic, status), unsafe_allow_html=True)
        st.markdown('<div class="cal-bloco-titulo" style="margin:14px 0 6px">📰 Notícias relacionadas</div>', unsafe_allow_html=True)
        consulta = consulta_noticias(evento)
        if consulta in noticias_prontas:
            renderizar_noticias(noticias_prontas[consulta])
        elif carregar_auto:
            renderizar_noticias(None)
        elif st.button("Carregar notícias deste evento", key=f"cal_noticias_btn_{indice}"):
            with st.spinner("Buscando notícias..."):
                renderizar_noticias(noticias_para([consulta]).get(consulta))
        else:
            st.caption("Muitos eventos na lista: toque no botão para buscar as notícias deste evento.")


# ---------- Busca robusta dos indicadores oficiais (nunca N/D) ----------
from pathlib import Path

UA_SIMPLES = "Mozilla/5.0"
ARQUIVO_CACHE_OFICIAL = Path(__file__).with_name("cache_indicadores_oficiais.json")

# Últimos valores divulgados conhecidos (dez/2026), usados só se a fonte oficial e o cache falharem.
# Formato: chave -> (atual, anterior, data de referência)
REFERENCIA_OFICIAL = {
    "selic": (13.75, 14.00, "17/09/2026"),       # Copom manteve 13,75% em 09/12/2026
    "ibcbr": (-0.25, 0.12, "01/09/2026"),        # IBC-Br set/2026 (m/m dessazonalizado)
    "fed": (4.13, 3.88, "2026-12-10"),           # Fed subiu para 4,00%–4,25% em 09/12/2026
    "cpi": (3.7, None, "2026-11-01"),            # CPI nov/2026 em 12 meses
    "payroll": (-6, 144, "2026-11-01"),          # Payroll nov/2026 (mil vagas)
    "desemprego": (4.0, 4.1, "2026-11-01"),      # Desemprego nov/2026
}


def _baixar_texto(url, timeout=12, tentativas=2):
    """GET com User-Agent simples e timeout de 12 s; tenta de novo com UA de navegador se falhar."""
    ultimo_erro = None
    for i in range(tentativas):
        ua = UA_SIMPLES if i == 0 else UA_NAVEGADOR
        try:
            req = Request(url, headers={"User-Agent": ua, "Accept": "application/json, text/plain, text/csv, */*"})
            with urlopen(req, timeout=timeout) as resposta:
                return resposta.read().decode("utf-8", errors="replace")
        except Exception as erro:
            ultimo_erro = erro
            time.sleep(0.6)
    raise ultimo_erro


def _sgs(codigo, url_extra):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados{url_extra}"
    dados = json.loads(_baixar_texto(url))
    pontos = [(str(d.get("data", "")), float(str(d["valor"]).replace(",", ".")))
              for d in dados if d.get("valor") not in (None, "")]
    if not pontos:
        raise ValueError(f"SGS {codigo} sem dados")
    return pontos


def _indicador_vazio():
    return {"atual": None, "anterior": None, "data": "", "ok": False, "origem": "vazio"}


def _indicador(atual, anterior, data, origem="ao_vivo"):
    return {"atual": atual, "anterior": anterior, "data": data, "ok": True, "origem": origem}


@st.cache_resource(show_spinner=False)
def _memoria_oficial():
    """Últimos valores bons, compartilhados entre sessões e salvos em disco."""
    try:
        return json.loads(ARQUIVO_CACHE_OFICIAL.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _guardar_oficial(chave, item):
    memoria = _memoria_oficial()
    memoria[chave] = {"atual": item["atual"], "anterior": item["anterior"], "data": item["data"]}
    try:
        ARQUIVO_CACHE_OFICIAL.write_text(json.dumps(memoria), encoding="utf-8")
    except Exception:
        pass  # sem disco gravável: fica só na memória do servidor


def _com_reserva(chave, funcao):
    """Tenta a fonte oficial; se falhar, usa o último valor bom salvo e, por fim, a referência fixa."""
    try:
        item = funcao()
        if item["atual"] is not None:
            _guardar_oficial(chave, item)
            return item
    except Exception:
        pass
    salvo = _memoria_oficial().get(chave)
    if salvo and salvo.get("atual") is not None:
        return _indicador(salvo["atual"], salvo.get("anterior"), salvo.get("data", ""), origem="cache")
    if chave in REFERENCIA_OFICIAL:
        atual, anterior, data_ref = REFERENCIA_OFICIAL[chave]
        return _indicador(atual, anterior, data_ref, origem="referencia")
    return _indicador_vazio()


def _selic():
    # Valor atual: últimos 10 dias da Meta Selic (série 432).
    pontos = _sgs("432", "/ultimos/10?formato=json")
    data_atual, atual = pontos[-1]
    anterior = next((v for _, v in reversed(pontos) if v != atual), None)
    if anterior is None:
        # A meta só muda no Copom: procura a anterior diferente no último ano e meio.
        try:
            inicio = (date.today() - timedelta(days=540)).strftime("%d/%m/%Y")
            historico = _sgs("432", f"?formato=json&dataInicial={inicio}")
            for i in range(len(historico) - 1, 0, -1):
                if historico[i - 1][1] != atual:
                    anterior, data_atual = historico[i - 1][1], historico[i][0]
                    break
        except Exception:
            ref = REFERENCIA_OFICIAL["selic"]
            if abs(ref[0] - atual) < 1e-9:
                anterior, data_atual = ref[1], ref[2]
    return _indicador(atual, anterior, data_atual)


def _ibcbr():
    # 24364 = dessazonalizado (variação mensal correta); 24363 = sem ajuste, usado como reserva.
    for codigo in ("24364", "24363"):
        try:
            pontos = _sgs(codigo, "/ultimos/3?formato=json")
            if len(pontos) >= 3:
                (_, v0), (_, v1), (data_atual, v2) = pontos[-3:]
                return _indicador((v2 / v1 - 1) * 100, (v1 / v0 - 1) * 100, data_atual)
            (_, v1), (data_atual, v2) = pontos[-2:]
            return _indicador((v2 / v1 - 1) * 100, None, data_atual)
        except Exception:
            continue
    raise RuntimeError("IBC-Br indisponível")


def _ultimos_dois_sgs(codigo):
    (_, anterior), (data_atual, atual) = _sgs(codigo, "/ultimos/2?formato=json")[-2:]
    return _indicador(atual, anterior, data_atual)


@st.cache_data(ttl=600, show_spinner=False)
def buscar_dados_oficiais_bcb():
    """API aberta SGS do Banco Central (sem chave), com valor atual, anterior e data de referência.
    432 = Meta Selic · 433 = IPCA mensal · 13522 = IPCA 12 meses · 189 = IGP-M mensal ·
    24364/24363 = IBC-Br (mostrado como variação mensal %)."""
    return {
        "selic": _com_reserva("selic", _selic),
        "ipca_mes": _com_reserva("ipca_mes", lambda: _ultimos_dois_sgs("433")),
        "ipca_12m": _com_reserva("ipca_12m", lambda: _ultimos_dois_sgs("13522")),
        "igpm": _com_reserva("igpm", lambda: _ultimos_dois_sgs("189")),
        "ibcbr": _com_reserva("ibcbr", _ibcbr),
    }


LINHA_FRED = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})[\s,]+(-?\d+(?:\.\d+)?)\s*$")


def _ler_pontos_fred(texto):
    """Lê linhas 'AAAA-MM-DD valor' (arquivo .txt) ou 'AAAA-MM-DD,valor' (CSV), ignorando '.' e cabeçalhos."""
    pontos = []
    for linha in texto.splitlines():
        m = LINHA_FRED.match(linha)
        if m:
            pontos.append((m.group(1), float(m.group(2))))
    return pontos


def _serie_fred(codigo, dias):
    """FRED aberto, sem chave: tenta o arquivo .txt e depois o CSV. Retorna [(data, valor)] válidos."""
    inicio = (date.today() - timedelta(days=dias)).isoformat()
    urls = [
        f"https://fred.stlouisfed.org/data/{codigo}.txt",
        f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={codigo}&cosd={inicio}",
        f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={codigo}",
    ]
    for url in urls:
        try:
            pontos = _ler_pontos_fred(_baixar_texto(url))
            if len(pontos) >= 2:
                return pontos
        except Exception:
            continue
    raise RuntimeError(f"FRED {codigo} indisponível")


def _fred_dois(codigo, dias):
    (_, anterior), (data_atual, atual) = _serie_fred(codigo, dias)[-2:]
    return _indicador(atual, anterior, data_atual)


def _fred_cpi():
    # CPI anual = índice do mês contra o mesmo mês do ano anterior (atual e do mês anterior).
    pontos = dict(_serie_fred("CPIAUCSL", 520))
    datas = sorted(pontos)

    def anual(data_ref):
        a, m = int(data_ref[:4]), data_ref[5:7]
        return (pontos[data_ref] / pontos[f"{a - 1:04d}-{m}-01"] - 1) * 100

    anterior = None
    try:
        anterior = anual(datas[-2])
    except KeyError:
        pass
    return _indicador(anual(datas[-1]), anterior, datas[-1])


def _fred_payroll():
    # PAYEMS = total de empregos (milhares); o Payroll divulgado é a variação mensal.
    (_, v0), (_, v1), (data_atual, v2) = _serie_fred("PAYEMS", 200)[-3:]
    return _indicador(v2 - v1, v1 - v0, data_atual)


@st.cache_data(ttl=600, show_spinner=False)
def buscar_dados_oficiais_fred():
    """FRED: Juros Fed (DFF), CPI anual (CPIAUCSL), Payroll (PAYEMS), Desemprego (UNRATE) e PIB (A191RL1Q225SBEA)."""
    return {
        "fed": _com_reserva("fed", lambda: _fred_dois("DFF", 30)),
        "cpi": _com_reserva("cpi", _fred_cpi),
        "payroll": _com_reserva("payroll", _fred_payroll),
        "desemprego": _com_reserva("desemprego", lambda: _fred_dois("UNRATE", 200)),
        "pib": _com_reserva("pib", lambda: _fred_dois("A191RL1Q225SBEA", 400)),
    }


def _data_ref(texto):
    """AAAA-MM-DD (FRED) vira DD/MM/AAAA; o BCB já vem em DD/MM/AAAA."""
    if re.match(r"^\d{4}-\d{2}-\d{2}$", texto or ""):
        a, m, d = texto.split("-")
        return f"{d}/{m}/{a}"
    return texto or "—"


def _fmt_indicador(valor, unidade):
    if valor is None:
        return "—"
    if unidade == "mil vagas":
        return f"{'+' if valor > 0 else ''}{num_br(valor, 0)} mil"
    if unidade == "% m/m":
        return f"{'+' if valor > 0 else ''}{num_br(valor)}%"
    return num_br(valor) + unidade


def _cartoes_oficiais(itens):
    partes = ['<div class="ofi-painel">']
    for rotulo, item, unidade, fonte in itens:
        if item["atual"] is not None:
            atual = _fmt_indicador(item["atual"], unidade)
            anterior = _fmt_indicador(item["anterior"], unidade)
            info = f"{fonte} · ref. {_data_ref(item['data'])}"
            if item.get("origem") == "cache":
                info += " · último valor salvo"
            elif item.get("origem") == "referencia":
                info += " · último valor divulgado"
            seta, cor_seta = "", "#94A3B8"
            if item["anterior"] is not None and abs(item["atual"] - item["anterior"]) > 1e-9:
                subiu = item["atual"] > item["anterior"]
                seta = "▲" if subiu else "▼"
                cor_seta = "#00E676" if subiu else "#FF5252"
            cor = "#FFFFFF"
        else:
            atual, anterior, info, seta, cor_seta, cor = "—", "—", f"{fonte} · atualizando, toque em 🔄", "", "#94A3B8", "#94A3B8"
        partes.append(
            f'<div class="ofi-card"><div class="ofi-rotulo">{html.escape(rotulo)}</div>'
            f'<div class="ofi-valor" style="color:{cor}">{html.escape(atual)}'
            f'<span class="ofi-seta" style="color:{cor_seta}">{seta}</span></div>'
            f'<div class="ofi-ant">Anterior <b>{html.escape(anterior)}</b></div>'
            f'<div class="ofi-info">{html.escape(info)}</div></div>'
        )
    partes.append("</div>")
    return "".join(partes)


CSS_CALENDARIO_NOVO = """<style>
.ofi-pais{color:#94A3B8;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;margin:10px 0 6px}
.ofi-painel{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:10px;margin:0 0 12px}
.ofi-card{background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:12px;padding:14px 15px}
.ofi-rotulo{color:#00E676;font-size:11px;font-weight:800;letter-spacing:.07em;text-transform:uppercase}
.ofi-valor{font-size:28px;font-weight:800;margin-top:6px;line-height:1.1;font-variant-numeric:tabular-nums}
.ofi-seta{font-size:14px;margin-left:6px;vertical-align:middle}
.ofi-ant{color:#CBD5E1;font-size:13px;margin-top:4px;font-variant-numeric:tabular-nums}
.ofi-ant b{color:#E2E8F0}
.ofi-info{color:#64748B;font-size:11px;margin-top:6px}
.res-card{display:block;text-decoration:none!important;background:#111827;border:1px solid #263244;border-radius:12px;padding:12px 14px;margin:0 0 10px}
.res-card:hover{border-color:#00E676}
.res-topo{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px}
.res-hora{color:#F9FAFB;font-size:14px;font-weight:800;font-variant-numeric:tabular-nums}
.res-ind{color:#93C5FD;font-size:12px;font-weight:800;letter-spacing:.05em;text-transform:uppercase}
.cal-touros{display:inline-flex;gap:2px;align-items:center;line-height:0}
.touro-svg{display:block}
.res-valor{margin-left:auto;font-size:24px;font-weight:800;font-variant-numeric:tabular-nums}
.res-titulo{color:#E5E7EB;font-size:14px;line-height:1.45;margin-top:8px}
.res-meta{color:#64748B;font-size:11.5px;margin-top:5px}
.res-lista{display:block}
.ag-card{background:#111827;border:1px solid #263244;border-left:3px solid #00E676;border-radius:12px;padding:12px 14px;margin:10px 0 4px}
.ag-topo{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px}
.ag-dia{color:#94A3B8;font-size:12px;font-weight:700}
.ag-moeda{background:#063729;border:1px solid #00E676;color:#00E676;font-size:11px;font-weight:800;border-radius:6px;padding:1px 7px}
.ag-nome{color:#F9FAFB;font-size:15px;font-weight:700;margin-top:6px}
.ag-valores{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:6px;color:#94A3B8;font-size:13px;font-variant-numeric:tabular-nums}
.ag-valores b{color:#E2E8F0}
.cal-bloco{background:#0F172A;border:1px solid #1E293B;border-radius:10px;padding:12px 14px}
.cal-bloco-titulo{color:#00E676;font-size:12px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;margin-bottom:6px}
.cal-bloco-texto{color:#E2E8F0;font-size:14px;line-height:1.5}
.cal-cenario{border:1px solid #1E293B;border-radius:8px;padding:9px 11px;margin-top:8px;color:#CBD5E1;font-size:13.5px;line-height:1.5}
.cal-cenario.ativo{border-color:#00E676;background:#06372955}
.cal-cenario-rotulo{color:#F9FAFB;font-weight:800;margin-bottom:3px}
.cal-hoje{background:#00E676;color:#063729;font-size:10px;font-weight:800;border-radius:5px;padding:1px 6px;margin-left:8px;text-transform:uppercase}
@media(max-width:520px){.ofi-valor{font-size:23px}.res-valor{font-size:20px}}
</style>"""


def painel_dados_oficiais():
    titulo_secao("Indicadores Oficiais · Atual vs Anterior")
    with st.spinner("Buscando dados oficiais..."):
        br = buscar_dados_oficiais_bcb()
        eua = buscar_dados_oficiais_fred()
    brasil = _cartoes_oficiais([
        ("Meta Selic", br["selic"], "% a.a.", "BCB · SGS 432"),
        ("IPCA mensal", br["ipca_mes"], "%", "BCB · SGS 433"),
        ("IPCA 12 meses", br["ipca_12m"], "%", "BCB · SGS 13522"),
        ("IGP-M mensal", br["igpm"], "%", "BCB · SGS 189"),
        ("IBC-Br (mês)", br["ibcbr"], "% m/m", "BCB · SGS 24364"),
    ])
    estados_unidos = _cartoes_oficiais([
        ("Juros do Fed", eua["fed"], "% a.a.", "FRED · DFF"),
        ("Inflação CPI anual", eua["cpi"], "%", "FRED · CPIAUCSL"),
        ("Payroll", eua["payroll"], "mil vagas", "FRED · PAYEMS"),
        ("Desemprego", eua["desemprego"], "%", "FRED · UNRATE"),
        ("PIB EUA (anualiz.)", eua["pib"], "%", "FRED · A191RL1Q225SBEA"),
    ])
    st.markdown('<div class="ofi-pais">🇧🇷 Brasil · Banco Central (SGS)</div>' + brasil
                + '<div class="ofi-pais">🇺🇸 EUA · Federal Reserve (FRED)</div>' + estados_unidos,
                unsafe_allow_html=True)
    st.caption("Seta verde/vermelha = subiu/caiu em relação ao anterior. Selic: anterior = meta antes da última decisão do Copom. "
               "IBC-Br = variação mensal do índice dessazonalizado. CPI = variação em 12 meses. Payroll = vagas criadas no mês. "
               "PIB EUA = crescimento trimestral anualizado. Juros do Fed = taxa efetiva diária. Atualização a cada 10 minutos; se a fonte oscilar, mostra o último valor conhecido.")


# ---------- Feed de resultados econômicos (Google News RSS) ----------
INDICADORES_FEED = [
    # (palavras-chave na manchete, rótulo, país, impacto)
    (r"\bipca[- ]?15\b", "IPCA-15", "BR", "Alto"), (r"\bipca\b", "IPCA", "BR", "Alto"),
    (r"\bselic\b|\bcopom\b", "Selic / Copom", "BR", "Alto"), (r"\bigp-?m\b", "IGP-M", "BR", "Médio"),
    (r"\bibc-?br\b", "IBC-Br", "BR", "Médio"), (r"\bcaged\b", "Caged", "BR", "Médio"),
    (r"\bpnad\b|desemprego.*ibge|ibge.*desemprego", "Desemprego (PNAD)", "BR", "Médio"),
    (r"produção industrial.*(ibge|brasil)|(ibge|brasil).*produção industrial", "Produção Industrial", "BR", "Médio"),
    (r"vendas no varejo.*(ibge|brasil)|(ibge|brasil).*vendas no varejo|varejo.*ibge", "Varejo", "BR", "Médio"),
    (r"\bpib\b.*(brasil|ibge)|(brasil|ibge).*\bpib\b", "PIB Brasil", "BR", "Alto"),
    (r"\bpayroll\b|criação de vagas.*eua|eua.*(criam|criaram|geram|geraram).*vagas", "Payroll", "US", "Alto"),
    (r"\bcpi\b|inflação.*(eua|estados unidos|americana)|(eua|estados unidos).*inflação", "CPI / Inflação EUA", "US", "Alto"),
    (r"\bpce\b", "PCE", "US", "Alto"), (r"\bppi\b|preços ao produtor.*eua", "PPI", "US", "Médio"),
    (r"\bfed\b|fomc|federal reserve", "Fed / Juros EUA", "US", "Alto"),
    (r"pib.*(eua|estados unidos|americano)|(eua|estados unidos).*pib", "PIB EUA", "US", "Alto"),
    (r"seguro-desemprego|jobless claims", "Seguro-desemprego EUA", "US", "Médio"),
    (r"desemprego.*(eua|estados unidos)|(eua|estados unidos).*desemprego", "Desemprego EUA", "US", "Alto"),
    (r"varejo.*(eua|estados unidos)|(eua|estados unidos).*varejo", "Varejo EUA", "US", "Médio"),
    (r"\bpmi\b|\bism\b", "PMI / ISM", "US", "Médio"),
]

CONSULTAS_FEED = {
    "BR": ["IPCA IBGE divulga", "IGP-M FGV", "Copom Selic decisão", "IBC-Br Banco Central",
           "IBGE desemprego PNAD", "IBGE varejo produção industrial", "Caged empregos", "PIB Brasil IBGE"],
    "US": ["payroll EUA vagas", "inflação EUA CPI", "Fed juros decisão", "PIB EUA trimestre",
           "pedidos seguro-desemprego EUA", "vendas varejo EUA", "PCE inflação EUA", "PMI ISM EUA"],
}

PALAVRAS_QUEDA = r"\b(cai|caem|caiu|caíram|queda|recua|recuam|recuou|recuo|desacelera|desacelerou|abaixo|contrai|contração|retração|perde|perdem|diminui|reduz|corta|cortou|corte|baixa|deflação|encolhe)\b"


def identificar_indicador(titulo):
    texto = str(titulo).lower()
    for padrao, rotulo, pais, impacto in INDICADORES_FEED:
        if re.search(padrao, texto):
            return rotulo, pais, impacto
    return None


def direcao_manchete(titulo, valor_txt):
    """True = verde (alta/positivo), False = vermelho (queda/negativo)."""
    if valor_txt.strip().startswith(("-", "−")):
        return False
    return re.search(PALAVRAS_QUEDA, str(titulo).lower()) is None


@st.cache_data(ttl=300, show_spinner=False)
def buscar_feed_resultados(dias):
    """Busca em paralelo no Google News RSS (pt-BR) as divulgações de indicadores do Brasil e dos EUA."""
    tarefas = [(pais, f"{c} when:{dias}d") for pais, lista in CONSULTAS_FEED.items() for c in lista]

    def baixar(tarefa):
        pais_consulta, consulta = tarefa
        try:
            req = Request(URL_GOOGLE_NEWS.format(consulta=quote(consulta)), headers={"User-Agent": UA_NAVEGADOR})
            with urlopen(req, timeout=8) as resposta:
                return pais_consulta, feedparser.parse(resposta.read()).entries
        except Exception:
            return pais_consulta, None

    with ThreadPoolExecutor(max_workers=8) as executor:
        respostas = list(executor.map(baixar, tarefas))
    if all(entradas is None for _, entradas in respostas):
        raise RuntimeError("Google News indisponível no momento")
    limite = datetime.now(FUSO_SAO_PAULO) - timedelta(days=dias)
    vistos, itens = set(), []
    for _, entradas in respostas:
        for entrada in entradas or []:
            fonte = entrada["source"].get("title", "") if isinstance(entrada.get("source"), dict) else ""
            titulo = entrada.get("title", "")
            if fonte and titulo.endswith(f" - {fonte}"):
                titulo = titulo[: -len(f" - {fonte}")]
            chave = re.sub(r"\W+", "", titulo.lower())[:90]
            if not titulo or chave in vistos:
                continue
            publicado = entrada.get("published_parsed")
            if not publicado:
                continue
            dt = datetime(*publicado[:6], tzinfo=timezone.utc).astimezone(FUSO_SAO_PAULO)
            if dt < limite:
                continue
            valor = extrair_valor_manchete(titulo)
            indicador = identificar_indicador(titulo)
            if not valor or not indicador:
                continue  # só manchetes de indicador com número divulgado
            vistos.add(chave)
            rotulo, pais, impacto = indicador
            if rotulo == "Fed / Juros EUA" and re.search(r"bitcoin|\bbtc\b|cripto|crypto|ethereum", titulo.lower()):
                continue  # notícia de cripto que só cita o Fed
            itens.append({"titulo": titulo, "link": entrada.get("link", ""), "fonte": fonte, "data": dt,
                          "valor": valor, "indicador": rotulo, "pais": pais, "impacto": impacto,
                          "positivo": direcao_manchete(titulo, valor)})
    itens.sort(key=lambda x: x["data"], reverse=True)
    return itens


def html_cartao_resultado(item):
    cor = "#00E676" if item["positivo"] else "#FF5252"
    bandeira = "🇧🇷" if item["pais"] == "BR" else "🇺🇸"
    hoje = datetime.now(FUSO_SAO_PAULO).date()
    quando = item["data"].strftime("%H:%M") if item["data"].date() == hoje else item["data"].strftime("%d/%m %H:%M")
    meta = " · ".join(x for x in (item["fonte"], f"publicado {item['data'].strftime('%d/%m/%Y %H:%M')}", "ler matéria completa ↗") if x)
    link = html.escape(item["link"], quote=True)
    return (
        f'<a class="res-card" href="{link}" target="_blank" rel="noopener noreferrer">'
        f'<div class="res-topo"><span class="res-hora">{html.escape(quando)}</span>'
        f'<span class="res-ind">{bandeira} {html.escape(item["indicador"])}</span>'
        f'{icone_touros(item["impacto"])}'
        f'<span class="res-valor" style="color:{cor}">{html.escape(item["valor"])}</span></div>'
        f'<div class="res-titulo">{html.escape(item["titulo"])}</div>'
        f'<div class="res-meta">{html.escape(meta)}</div></a>'
    )


def um_por_indicador(itens):
    """Mantém só o resultado mais recente de cada indicador (a lista já vem do mais novo ao mais antigo)."""
    vistos, unicos = set(), []
    for item in itens:
        if item["indicador"] not in vistos:
            vistos.add(item["indicador"])
            unicos.append(item)
    return unicos


def html_lista_resultados(itens):
    """Todos os cartões num único bloco HTML, sem linhas em branco, para nenhum cartão quebrar."""
    conteudo = "".join(html_cartao_resultado(i) for i in itens)
    return re.sub(r"\s*\n\s*", " ", f'<div class="res-lista">{conteudo}</div>')


DIAS_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def agenda_da_semana():
    """Agenda do Forex Factory (faireconomy.media); guarda a última lista boa na sessão como reserva."""
    try:
        eventos = buscar_eventos_forexfactory()
        if eventos:
            st.session_state["cal_agenda_reserva"] = eventos
            return eventos, None
        erro = "o feed voltou vazio"
    except Exception as falha:
        erro = str(falha)[:120]
    return st.session_state.get("cal_agenda_reserva", []), erro


def html_cartao_agenda(evento):
    hoje = datetime.now(FUSO_SAO_PAULO).date()
    dia = "Hoje" if evento["data"] == hoje else f'{DIAS_SEMANA[evento["data"].weekday()]} {evento["data"].strftime("%d/%m")}'
    atual = str(evento.get("atual") or "—")
    bloco_atual = f'<span>Atual <b style="color:#00E676">{html.escape(atual)}</b></span>' if atual != "—" else ""
    cartao = (
        '<div class="ag-card"><div class="ag-topo">'
        f'<span class="res-hora">{html.escape(evento["horario"])}</span>'
        f'<span class="ag-dia">{html.escape(dia)}</span>'
        f'<span class="ag-moeda">{html.escape(str(evento.get("moeda", "—")))}</span>'
        f'{icone_touros(evento.get("impacto", "Baixo"))}</div>'
        f'<div class="ag-nome">{html.escape(str(evento.get("nome", "Evento econômico")))}</div>'
        f'<div class="ag-valores">{bloco_atual}'
        f'<span>Projeção <b>{html.escape(str(evento.get("projecao") or "—"))}</b></span>'
        f'<span>Anterior <b>{html.escape(str(evento.get("anterior") or "—"))}</b></span></div></div>'
    )
    return cartao.replace("\n", " ")


def renderizar_agenda_semana():
    titulo_secao("Agenda Econômica da Semana")
    eventos, erro = agenda_da_semana()
    if erro and not eventos:
        st.warning("Não foi possível carregar a agenda do Forex Factory (faireconomy.media) agora. "
                   f"O site pode limitar acessos vindos de servidores; tente 🔄 Atualizar Resultados em alguns minutos. Detalhe: {erro}")
        return
    if erro:
        st.caption("⚠️ Feed indisponível neste momento: mostrando a última agenda carregada nesta sessão.")
    c1, c2, c3 = st.columns(3)
    periodo = c1.selectbox("Quando", ["Hoje", "Amanhã", "Esta Semana"], key="cal_agenda_periodo")
    moedas = ["Todas"] + sorted({e["moeda"] for e in eventos})
    moeda = c2.selectbox("Moeda", moedas, index=moedas.index("USD") if "USD" in moedas else 0, key="cal_agenda_moeda")
    impacto_filtro = c3.selectbox("Impacto", ["Todos", "Alto Impacto (3 Touros)", "Médio e Alto"], key="cal_agenda_impacto")
    hoje = datetime.now(FUSO_SAO_PAULO).date()
    if periodo == "Hoje":
        eventos = [e for e in eventos if e["data"] == hoje]
    elif periodo == "Amanhã":
        eventos = [e for e in eventos if e["data"] == hoje + timedelta(days=1)]
    if moeda != "Todas":
        eventos = [e for e in eventos if e["moeda"] == moeda]
    if impacto_filtro.startswith("Alto"):
        eventos = [e for e in eventos if e["impacto"] == "Alto"]
    elif impacto_filtro.startswith("Médio"):
        eventos = [e for e in eventos if e["impacto"] in ("Alto", "Médio")]
    eventos = sorted(eventos, key=lambda e: (e["data"], e["horario"]))
    if not eventos:
        st.info("Nenhum evento na agenda para esse filtro. Tente 'Esta Semana' ou outra moeda.")
        return
    for i, evento in enumerate(eventos[:60]):
        st.markdown(html_cartao_agenda(evento), unsafe_allow_html=True)
        with st.expander("Ver explicação do indicador e impacto no mercado"):
            explic = explicacao_do_evento(evento["nome"])
            status = comparar_resultado(evento)
            st.markdown(html_explicacao(explic, status).replace("\n", " "), unsafe_allow_html=True)
            proj, ant = valor_numerico(evento.get("projecao")), valor_numerico(evento.get("anterior"))
            if proj is not None and ant is not None and abs(proj - ant) > 1e-9:
                direcao = "acima" if proj > ant else "abaixo"
                st.caption(f"O mercado espera {evento['projecao']}, {direcao} do resultado anterior ({evento['anterior']}). "
                           "O que move os preços é a surpresa: o número divulgado contra a projeção.")
    st.caption(f"{min(len(eventos), 60)} evento(s) · fonte: Forex Factory (faireconomy.media) · horários de Brasília · "
               "touros vermelhos = impacto esperado no mercado.")


def limpar_cache_calendario():
    for funcao in (buscar_dados_oficiais_bcb, buscar_dados_oficiais_fred, buscar_feed_resultados,
                   buscar_eventos_forexfactory):
        funcao.clear()

from concurrent.futures import ThreadPoolExecutor

@st.cache_data(ttl=600, show_spinner=False)
def _buscar_oficiais_rapido():
	headers = {"User-Agent": "Mozilla/5.0"}
	series_bcb = [
		("Selic Meta", 432, "% a.a."),
		("IPCA Mensal", 433, "%"),
		("IGP-M Mensal", 189, "%"),
		("CDI Diário", 12, "% a.d."),
	]
	series_fred = [
		("Juros Fed (EFFR)", "EFFR", "%"),
		("CPI EUA (Índice)", "CPIAUCSL", "pts"),
		("Desemprego EUA", "UNRATE", "%"),
		("Treasury 10Y", "DGS10", "%"),
	]

	def pegar_bcb(item):
		nome, codigo, un = item
		url = "https://" + "api.bcb.gov.br/dados/serie/bcdata.sgs." + str(codigo) + "/dados/ultimos/2?formato=json"

		r = requests.get(url, headers=headers, timeout=5)
		dados = r.json()
		atual = float(dados[-1]["valor"])
		anterior = float(dados[-2]["valor"]) if len(dados) >= 2 else atual
		return {"pais": "🇧🇷 BR", "nome": nome, "atual": f"{atual:.2f}{un}".replace(".", ","), "anterior": f"{anterior:.2f}{un}".replace(".", ","), "data": dados[-1]["data"]}

	def pegar_fred(item):
		nome, codigo, un = item
		url = "https://" + "fred.stlouisfed.org/graph/fredgraph.csv?id=" + codigo

		r = requests.get(url, headers=headers, timeout=5)
		linhas = [l.split(",") for l in r.text.strip().splitlines() if "," in l and not l.endswith(".")]
		atual = float(linhas[-1][1])
		anterior = float(linhas[-2][1]) if len(linhas) >= 3 else atual
		return {"pais": "🇺🇸 EUA", "nome": nome, "atual": f"{atual:.2f}{un}".replace(".", ","), "anterior": f"{anterior:.2f}{un}".replace(".", ","), "data": linhas[-1][0]}

	resultados = list()
	with ThreadPoolExecutor(max_workers=8) as pool:
		futuros = [pool.submit(pegar_bcb, s) for s in series_bcb] + [pool.submit(pegar_fred, s) for s in series_fred]
		for f in futuros:
			try:
				resultados.append(f.result(timeout=6))
			except Exception:
				continue
	return resultados

def painel_dados_oficiais():
	titulo_secao("Indicadores Oficiais · Atual vs Anterior")
	dados = _buscar_oficiais_rapido()
	if not dados:
		st.info("Fontes oficiais (BCB/FRED) indisponíveis no momento.")
		return
	cols = st.columns(4)
	for i, d in enumerate(dados):
		with cols[i % 4]:
			st.markdown(f"""
			<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:10px;padding:10px 12px;margin-bottom:8px;">
				<div style="color:#94A3B8;font-size:11px;font-weight:800;">{d['pais']} · {d['nome']}</div>
				<div style="color:#FAFAFA;font-size:17px;font-weight:800;margin-top:4px;">{d['atual']}</div>
				<div style="color:#64748B;font-size:11px;">Anterior: {d['anterior']} ({d['data']})</div>
			</div>
			""", unsafe_allow_html=True)



def aba_calendario():
    st.markdown(CSS_CALENDARIO_NOVO, unsafe_allow_html=True)
    if st.button("Atualizar Resultados", key="btn_att_cal"):
        limpar_cache_calendario()
        st.rerun()
    try:
        painel_dados_oficiais()
    except Exception:
        st.warning("Não foi possível carregar os dados oficiais no momento.")

    titulo_secao("Resultados Econômicos")
    st.caption("Divulgações de indicadores e balanços (verde = alta / positivo).")
    c1, c2, c3 = st.columns(3)
    periodo = c1.selectbox("Período", ["Hoje", "Últimos 3 dias", "Últimos 7 dias"])
    pais = c2.selectbox("País", ["Todos", "Brasil", "EUA"])
    impacto_filtro = c3.selectbox("Impacto", ["Todos", "Alto Impacto"])
    dias = {"Hoje": 1, "Últimos 3 dias": 3, "Últimos 7 dias": 7}.get(periodo, 3)
    try:
        with st.spinner("Buscando divulgações nas manchetes..."):
            itens = buscar_feed_resultados(dias)
    except Exception as erro:
        st.warning(f"Não foi possível buscar as manchetes agora: {erro}")
        itens = []
    if periodo == "Hoje":
        hoje = datetime.now(FUSO_SAO_PAULO).date()
        itens = [i for i in itens if i["data"].date() == hoje]
    if pais != "Todos":
        itens = [i for i in itens if i["pais"] == ("BR" if pais == "Brasil" else "US")]
    if impacto_filtro.startswith("Alto"):
        itens = [i for i in itens if i["impacto"] == "Alto"]
    itens = um_por_indicador(itens)
    if not itens:
        st.info("Nenhuma divulgação com número encontrada nesse filtro.")
    else:
        st.markdown(html_lista_resultados(itens), unsafe_allow_html=True)
        st.caption(f"{len(itens)} indicador(es) · só o resultado oficial aparece aqui; use a Agenda da Semana abaixo para conferir se é o dado principal.")
    renderizar_agenda_semana()


def _gerar_dossie_gestora(briefing, resultados, ajuste_diretoria=""):
        api_key = st.secrets.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("Chave GEMINI_API_KEY não encontrada nos Secrets do Streamlit Cloud.")

        taxas = buscar_taxas_bcb()
        selic_atual = taxas.get("selic", 13.75)
        ipca_atual = taxas.get("ipca", 4.5)

        capital_inicial = float(briefing.get("capital", 0.0))
        aporte_mensal = float(briefing.get("aporte_mensal", 0.0))

        if capital_inicial == 0 and aporte_mensal > 0:
            regra_acumulacao = (
                f"O cliente está COMEÇANDO DO ZERO (Capital Inicial R$ 0,00), com capacidade de aporte de {brl(aporte_mensal)}/mês.\n"
                f"OBRIGATÓRIO: Estruture TODOS os departamentos em duas fases claras:\n"
                f"- FASE 1 (Blindagem / Reserva de Emergência): Oriente direcionar 100% dos primeiros aportes mensais para liquidez diária (Tesouro Selic a {selic_atual:.2f}% ou CDB 100% CDI) até formar uma reserva mínima de segurança (sugira de 3 a 6 meses de gastos/aportes), mesmo que o perfil seja Moderado ou Arrojado.\n"
                f"- FASE 2 (Construção Mensal): Após a reserva formada, mostre como distribuir os {brl(aporte_mensal)}/mês em % e em Reais entre as classes e os ativos reais da B3 listados abaixo. Respeite o ticket mínimo: se {brl(aporte_mensal)} for baixo para dividir em muitos ativos no mesmo mês, oriente o cliente a fazer compras alternadas (ex: mês A compra Renda Fixa/FII, mês B compra Ação)."
            )
            instrucao_alocacao = (
                f"Parecer do Departamento de Planejamento & Alocação: como o cliente começa com R$ 0,00, apresente a divisão da FASE 1 (100% Reserva de Emergência) e a divisão-alvo da FASE 2 (em % e em Reais somando {brl(aporte_mensal)}/mês), explicando em quantos meses ele conclui a reserva."
            )
        elif capital_inicial > 0 and aporte_mensal > 0:
            regra_acumulacao = (
                f"O cliente possui Capital Inicial de {brl(capital_inicial)} E fará aportes recorrentes de {brl(aporte_mensal)}/mês.\n"
                f"Avalie se o capital inicial já cobre uma reserva de emergência; em seguida, apresente tanto a alocação imediata dos {brl(capital_inicial)} quanto um plano prático de como distribuir os {brl(aporte_mensal)} todos os meses."
            )
            instrucao_alocacao = (
                f"Parecer do Departamento de Planejamento & Alocação: divisão exata do capital inicial em % e em Reais somando {brl(capital_inicial)}, MAIS o plano de distribuição mensal dos {brl(aporte_mensal)}/mês."
            )
        else:
            regra_acumulacao = (
                f"O cliente fará um aporte único inicial de {brl(capital_inicial)} (sem aportes mensais previstos)."
            )
            instrucao_alocacao = (
                f"Parecer do Departamento de Planejamento & Alocação: divisão exata da carteira em % e em Reais somando {brl(capital_inicial)}, explicando o porquê de cada fatia."
            )

        acoes_ordenadas = sorted(
            [(t.replace(".SA", ""), r) for t, r in resultados.items() if r.get("nota") is not None],
            key=lambda x: x[1]["nota"],
            reverse=True
        )[:10]

        resumo_b3 = "\n".join(
            f"- {tk} ({r['setor']}): Cotação {brl(r['preco'])}, Nota {r['nota']}/10, "
            f"P/L {formatar(r.get('trailingPE'), 'x')}, DY {formatar(r.get('dividendYield'), '%')}, ROE {formatar(r.get('returnOnEquity'), '%')}."
            for tk, r in acoes_ordenadas
        ) or "Sem dados fundamentalistas carregados no momento."

        regra_global = (
            "O cliente HABILITOU a Mesa Global. Analise exposição cambial (Dólar/USD, pares Forex como EUR/USD ou USD/JPY) "
            "e ativos alternativos/Cripto (Bitcoin, Ethereum ou ETFs regulados na B3 como HASH11/BITH11) respeitando o perfil de risco."
            if briefing["global"]
            else "O cliente DESABILITOU a Mesa Global. Foque 100% em ativos no Brasil e recomende 0% em Forex e Cripto."
        )

        bloco_revisao = (
            f"\nATENÇÃO — ORDEM DE REVISÃO DO SÓCIO-DIRETOR (OBRIGATÓRIO OBEDECER):\n"
            f"O Sócio-Diretor revisou a proposta anterior e determinou os seguintes ajustes: {ajuste_diretoria}\n"
            f"Refaça todos os departamentos afetados acatando integralmente essa ordem.\n"
            if ajuste_diretoria.strip()
            else ""
        )

        prompt = f"""Você é o Comitê Executivo de uma Gestora de Patrimônio no Brasil.
Um cliente acabou de enviar o seguinte briefing:
- Cliente: {briefing['nome']}
- Capital Inicial Disponível: {brl(capital_inicial)}
- Aporte Mensal Planejado: {brl(aporte_mensal)}
- Horizonte de Tempo: {briefing['prazo']}
- Perfil de Risco: {briefing['perfil']}
- Objetivo Principal: {briefing['objetivo']}
- Observações/Restrições: {briefing['obs'] or 'Nenhuma restrição adicional.'}
- Regra Mesa Global: {regra_global}
- Estratégia de Fluxo e Acumulação:
{regra_acumulacao}
{bloco_revisao}
DADOS REAIS DO MERCADO HOJE NO NOSSO SISTEMA:
- Meta Selic: {selic_atual:.2f}% a.a. | IPCA 12m: {ipca_atual:.2f}%
- Melhores ações da B3 no nosso Ranking Fundamentalista atual:
{resumo_b3}

Sua missão é reunir os 6 departamentos da gestora e entregar um parecer técnico, realista e prático em Português do Brasil.
OBRIGATÓRIO: Responda EXCLUSIVAMENTE em formato JSON válido, sem texto antes ou depois, com exatamente estas 7 chaves:
{{
  "renda_anual_estimada": 0.0,
  "alocacao": "{instrucao_alocacao}",
  "renda_fixa": "Parecer da Mesa de Renda Fixa & Caixa: estratégia usando Selic a {selic_atual:.2f}% e IPCA a {ipca_atual:.2f}% (Tesouro Selic, IPCA+, CDBs, LCI/LCA, liquidez e reserva de emergência).",
  "renda_variavel": "Parecer da Mesa de Renda Variável B3: seleção de 4 a 6 ações e/ou FIIs priorizando os ativos bem avaliados do nosso Ranking acima, com justificativa fundamentalista, preço atual e como executar as compras conforme o capital/aporte mensal.",
  "global_cripto": "Parecer da Mesa Global, Câmbio (Forex) & Cripto: visão cambial (Dólar/Forex) e sugestão controlada em Cripto/Alternativos (ou justificativa de 0% se conservador/desabilitado).",
  "advogado_diabo": "Parecer do Comitê de Risco (Advogado do Diabo): seja duro e cético. Liste os 3 maiores riscos dessa carteira proposta (incluindo risco de liquidez/reserva se estiver começando do zero), o que pode dar errado e como proteger o cliente.",
  "diretoria": "Resumo Executivo da Diretoria: consolidação final para apresentar ao cliente, projeção de patrimônio/renda passiva e plano prático passo a passo de execução dos aportes."
}}
Nota: Em 'renda_anual_estimada', coloque apenas um número decimal (float em Reais) representando a renda passiva/retorno anual estimado após a alocação inicial (ou após 12 meses de aportes caso o capital inicial seja R$ 0,00)."""

        base = "https://" + "generativelanguage." + "googleapis.com" + "/v1beta/models/"
        url = base + "gemini-3.5-flash-lite:generateContent?key=" + api_key
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }

        resp = requests.post(url, json=payload, timeout=45)
        if resp.status_code != 200:
            raise RuntimeError(f"Erro na API do Gemini ({resp.status_code}): {resp.text}")

        texto_json = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(texto_json)


def _montar_html_relatorio(b, p, renda_anual, despacho=""):
    data_hoje = datetime.now(FUSO_SAO_PAULO).strftime("%d/%m/%Y às %H:%M")
    aporte_m = float(b.get("aporte_mensal", 0.0))
    secoes = [
        ("1. Planejamento & Alocação Estratégica", p.get("alocacao", "")),
        ("2. Mesa de Renda Fixa & Caixa", p.get("renda_fixa", "")),
        ("3. Mesa de Renda Variável (B3)", p.get("renda_variavel", "")),
        ("4. Mesa Global (Câmbio/Forex & Cripto)", p.get("global_cripto", "")),
        ("5. Comitê de Risco — Advogado do Diabo", p.get("advogado_diabo", "")),
        ("6. Parecer da Diretoria Executiva", p.get("diretoria", "")),
    ]
    blocos = "".join(
        f"<h2 style='color:#065F46;background:#ECFDF5;padding:8px;border-left:4px solid #059669;'>{html.escape(t)}</h2>"
        f"<p style='color:#334155;line-height:1.6;'>{html.escape(str(c)).replace(chr(10), '<br>')}</p>"
        for t, c in secoes
    )
    nota_diretoria = (
        f"<p style='background:#FEF3C7;border-left:4px solid #D97706;padding:10px;color:#92400E;'>"
        f"<b>Parecer Final / Despacho do Sócio-Diretor:</b> {html.escape(despacho)}</p>"
        if despacho.strip()
        else ""
    )
    return (
        f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'><title>Dossiê {html.escape(b['nome'])}</title></head>"
        f"<body style='font-family:Arial,sans-serif;margin:32px;color:#1E293B;'>"
        f"<h1 style='color:#064E3B;border-bottom:3px solid #059669;padding-bottom:10px;'>DOSSIÊ EXECUTIVO DE ALOCAÇÃO</h1>"
        f"<p><b>Cliente:</b> {html.escape(b['nome'])} | <b>Capital Inicial:</b> {brl(b['capital'])} | <b>Aporte Mensal:</b> {brl(aporte_m)} | <b>Perfil:</b> {html.escape(b['perfil'])} | <b>Emissão:</b> {data_hoje}</p>"
        f"<p><b>Renda Anual Estimada:</b> {brl(renda_anual)} | <b>Renda Mensal Estimada:</b> {brl(renda_anual / 12)}</p>"
        f"{nota_diretoria}{blocos}</body></html>"
    )


def aba_gestora(resultados):
    titulo_secao("Gestora de Investimentos — Comitê de Clientes")
    st.caption("Recepção de briefing: preencha os dados do cliente (com patrimônio inicial ou começando do zero) para acionar os 6 departamentos.")

    if "historico_gestora" not in st.session_state:
        st.session_state["historico_gestora"] = []
    with st.expander("📂 Carregar Cliente Salvo (.json)", expanded=False):
        arq_json = st.file_uploader("Selecione o arquivo .json", type=["json"], key="up_cli_json")
        if st.button("Restaurar Ficha", disabled=arq_json is None, use_container_width=True):
            try:
                dados_cli = json.loads(arq_json.read().decode("utf-8"))
                if "briefing" in dados_cli and "pareceres" in dados_cli:
                    st.session_state["historico_gestora"].append({
                        "briefing": dados_cli["briefing"],
                        "pareceres": dados_cli["pareceres"],
                        "despacho": dados_cli.get("despacho", ""),
                    })
                    st.session_state["indice_gestora_atual"] = len(st.session_state["historico_gestora"]) - 1
                    if "carteira_atual" in dados_cli:
                        st.session_state["carteira_diagnostico_cliente"] = dados_cli["carteira_atual"]
                    if "objetivos" in dados_cli:
                        st.session_state["objetivos_cliente"] = dados_cli["objetivos"]

				 

                    st.rerun()
                else:
                    st.error("Arquivo inválido.")
            except Exception as erro:
                st.error(f"Erro: {erro}")


    with st.form("form_briefing_cliente"):
        c1, c2 = st.columns(2)
        with c1:
            proximo_num = len(st.session_state["historico_gestora"]) + 1
            nome_cliente = st.text_input("Nome ou Código do Cliente", value=f"Cliente #{proximo_num:02d}")
            sub_c1, sub_c2 = st.columns(2)
            with sub_c1:
                capital = st.number_input(
                    "Capital Inicial (R$)",
                    min_value=0.0,
                    value=0.0,
                    step=1000.0,
                    help="Deixe R$ 0,00 se o cliente estiver começando agora sem reserva."
                )
            with sub_c2:
                aporte_mensal = st.number_input(
                    "Aporte Mensal (R$)",
                    min_value=0.0,
                    value=1000.0,
                    step=100.0,
                    help="Quanto o cliente pretende investir por mês."
                )
            prazo = st.selectbox(
                "Horizonte de Tempo",
                ["Curto Prazo (até 1 ano)", "Médio Prazo (1 a 5 anos)", "Longo Prazo (acima de 5 anos)"]
            )
        with c2:
            perfil = st.selectbox(
                "Perfil de Risco",
                ["Conservador", "Moderado", "Arrojado"]
            )
            objetivo = st.selectbox(
                "Objetivo Principal",
                ["Renda Passiva (Dividendos/Juros)", "Crescimento de Patrimônio", "Proteção Cambial e Reserva", "Operações / Curto Prazo"]
            )
            incluir_global = st.checkbox("Habilitar Mesa Global (Câmbio/Forex & Cripto)", value=True)

        observacoes = st.text_area(
            "Restrições ou Preferências do Cliente",
            placeholder="Ex: Está começando do zero, não quer cripto, prefere ações de dividendos..."
        )
        acionar = st.form_submit_button("Convocar Comitê dos 6 Departamentos", use_container_width=True)

    if acionar:
        if capital == 0 and aporte_mensal == 0:
            st.warning("Informe pelo menos um valor de Capital Inicial ou de Aporte Mensal para convocar o comitê.")
        else:
            briefing = {
                "nome": nome_cliente,
                "capital": capital,
                "aporte_mensal": aporte_mensal,
                "prazo": prazo,
                "perfil": perfil,
                "objetivo": objetivo,
                "global": incluir_global,
                "obs": observacoes,
            }
            with st.spinner("Reunindo os 6 departamentos (Planejamento, Renda Fixa, B3, Global/Forex/Cripto, Risco e Diretoria)..."):
                try:
                    pareceres = _gerar_dossie_gestora(briefing, resultados)
                    st.session_state["historico_gestora"].append({"briefing": briefing, "pareceres": pareceres, "despacho": ""})
                    st.session_state["indice_gestora_atual"] = len(st.session_state["historico_gestora"]) - 1
                    if capital > 0:
                        st.session_state["carteira_diagnostico_cliente"] = [{
                            "produto": "Saldo Atual Declarado (Bancão / Conta)",
                            "classe": "Liquidez",
                            "valor": float(capital),
                            "retorno_aa": 10.5,
                            "taxa_adm": 1.0,
                    }]
                    else:
                        st.session_state["carteira_diagnostico_cliente"] = []

                except Exception as erro:
                    st.error(f"Não foi possível concluir a reunião do comitê: {erro}")

    historico = st.session_state.get("historico_gestora", [])
    if historico:
        st.divider()
        idx_atual = 0
        if len(historico) > 1:
            opcoes_hist = [
                f"{i + 1}. {item['briefing']['nome']} (Inic: {brl(item['briefing']['capital'])} | Mês: {brl(item['briefing'].get('aporte_mensal', 0.0))} · {item['briefing']['perfil']})"
                for i, item in enumerate(historico)
            ]
            idx_padrao = min(st.session_state.get("indice_gestora_atual", len(historico) - 1), len(historico) - 1)
            escolhido_hist = st.selectbox("Histórico de Clientes Atendidos na Sessão", opcoes_hist, index=idx_padrao)
            idx_atual = opcoes_hist.index(escolhido_hist)

        b = historico[idx_atual]["briefing"]
        p = historico[idx_atual]["pareceres"]
        despacho_salvo = historico[idx_atual].get("despacho", "")
        renda_anual = numero(p.get("renda_anual_estimada")) or 0.0
        aporte_m_salvo = float(b.get("aporte_mensal", 0.0))

        cartao_css = "background:#0F172A;border:1px solid #1E293B;border-radius:8px;padding:10px 12px;"
        st.markdown(
            f"<div style='display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0 14px;'>"
            f"<div style='{cartao_css}border-top:2px solid #00E676;'>"
            f"<div style='color:#94A3B8;font-size:10px;text-transform:uppercase;'>Cliente · Perfil</div>"
            f"<div style='color:#FAFAFA;font-size:14px;font-weight:700;margin-top:2px;'>{html.escape(b['nome'])}</div>"
            f"<div style='color:#00E676;font-size:11px;'>{html.escape(b['perfil'])}</div></div>"
            f"<div style='{cartao_css}'>"
            f"<div style='color:#94A3B8;font-size:10px;text-transform:uppercase;'>Capital Inicial / Mensal</div>"
            f"<div style='color:#FAFAFA;font-size:15px;font-weight:800;margin-top:2px;'>{brl(b['capital'])}</div>"
            f"<div style='color:#38BDF8;font-size:11px;font-weight:700;'>+ {brl(aporte_m_salvo)} / mês</div></div>"
            f"<div style='{cartao_css}'>"
            f"<div style='color:#94A3B8;font-size:10px;text-transform:uppercase;'>Renda Anual Est.</div>"
            f"<div style='color:#FAFAFA;font-size:15px;font-weight:800;margin-top:4px;'>{brl(renda_anual)}</div></div>"
            f"<div style='{cartao_css}border-left:3px solid #00E676;'>"
            f"<div style='color:#94A3B8;font-size:10px;text-transform:uppercase;'>Renda Mensal Est.</div>"
            f"<div style='color:#00E676;font-size:15px;font-weight:800;margin-top:4px;'>{brl(renda_anual / 12)}</div></div>"
            f"</div>",
            unsafe_allow_html=True,
        )

        sub_abas = st.tabs([
            "1. Alocação",
            "2. Renda Fixa",
            "3. B3 (Ações/FIIs)",
            "4. Global (Forex/Cripto)",
            "5. Advogado do Diabo",
            "6. Dossiê Final"
        ])

        with sub_abas[0]:
            st.markdown(f'<div class="caixa-parecer">\n\n{p.get("alocacao", "")}\n\n</div>', unsafe_allow_html=True)
        with sub_abas[1]:
            st.markdown(f'<div class="caixa-parecer">\n\n{p.get("renda_fixa", "")}\n\n</div>', unsafe_allow_html=True)
        with sub_abas[2]:
            st.markdown(f'<div class="caixa-parecer">\n\n{p.get("renda_variavel", "")}\n\n</div>', unsafe_allow_html=True)
        with sub_abas[3]:
            st.markdown(f'<div class="caixa-parecer">\n\n{p.get("global_cripto", "")}\n\n</div>', unsafe_allow_html=True)
        with sub_abas[4]:
            st.markdown(f'<div class="caixa-parecer" style="border-top-color:#FF5252;">\n\n{p.get("advogado_diabo", "")}\n\n</div>', unsafe_allow_html=True)
        with sub_abas[5]:
            st.markdown(f'<div class="caixa-parecer">\n\n{p.get("diretoria", "")}\n\n</div>', unsafe_allow_html=True)

        st.subheader("Despacho e Parecer Final do Sócio-Diretor")
        with st.form(f"form_revisao_{idx_atual}"):
            ordem_diretor = st.text_area(
                "Ordem de Revisão ou Observação Final da Diretoria",
                value=despacho_salvo,
                placeholder="Ex: Não concordei com a exposição em cripto. Zere cripto, reduza ações para 25% e reforce Tesouro IPCA+..."
            )
            c_rev1, c_rev2 = st.columns(2)
            btn_refazer = c_rev1.form_submit_button("Mandar Comitê Refazer Proposta", use_container_width=True)
            btn_assinar = c_rev2.form_submit_button("Aprovar e Carimbar Parecer Final", use_container_width=True)

        if btn_refazer:
            if not ordem_diretor.strip():
                st.warning("Escreva acima o que você quer que o comitê altere antes de mandar refazer.")
            else:
                with st.spinner("Comitê revisando a proposta conforme determinação do Sócio-Diretor..."):
                    try:
                        novos_pareceres = _gerar_dossie_gestora(b, resultados, ajuste_diretoria=ordem_diretor)
                        st.session_state["historico_gestora"][idx_atual]["pareceres"] = novos_pareceres
                        st.session_state["historico_gestora"][idx_atual]["despacho"] = ordem_diretor
                        st.rerun()
                    except Exception as erro:
                        st.error(f"Erro ao revisar proposta: {erro}")

        if btn_assinar:
            st.session_state["historico_gestora"][idx_atual]["despacho"] = ordem_diretor or "Aprovado sem ressalvas pelo Sócio-Diretor."
            st.success("Parecer final do Sócio-Diretor registrado no Dossiê!")
            st.rerun()

        html_relatorio = _montar_html_relatorio(b, p, renda_anual, despacho=st.session_state["historico_gestora"][idx_atual].get("despacho", ""))
        nome_arquivo = f"dossie_{b['nome'].lower().replace(' ', '_').replace('#', '')}.html"
        st.download_button(
            "Baixar Dossiê Executivo Oficial (.html / Imprimir PDF)",
            data=html_relatorio.encode("utf-8"),
            file_name=nome_arquivo,
            mime="text/html",
            use_container_width=True,
        )
        dados_backup = json.dumps(historico[idx_atual], ensure_ascii=False, indent=2)
        nome_json = f"ficha_{b['nome'].lower().replace(' ', '_').replace('#', '')}.json"
        st.download_button(
            "Salvar Ficha Editável (.json)",
            data=dados_backup.encode("utf-8"),
            file_name=nome_json,
            mime="application/json",
            use_container_width=True,
        )


def renderizar_raiox_cliente():
    titulo_secao("1. Diagnóstico da Carteira Atual & Plano de Transição")
    st.caption("Avalia o que o cliente já possui, preserva os bons ativos (evitando IR) e migra apenas o que está ineficiente.")

    if "carteira_diagnostico_cliente" not in st.session_state:
        st.session_state.carteira_diagnostico_cliente = [
            {"produto": "Poupança / Conta Parada", "classe": "Liquidez", "valor": 30000.0, "retorno_aa": 6.17, "taxa_adm": 0.0},
            {"produto": "Fundo DI Bancão", "classe": "Renda Fixa", "valor": 50000.0, "retorno_aa": 11.50, "taxa_adm": 2.0},
            {"produto": "Ações Itaú (ITUB4) - Já possui", "classe": "Ações / FIIs", "valor": 40000.0, "retorno_aa": 14.50, "taxa_adm": 0.0},
        ]

    with st.expander("Adicionar ou Editar Ativos Atuais do Cliente (Onde ele investe hoje)", expanded=False):
        with st.form("form_add_ativo_cliente", clear_on_submit=True):
            c1, c2 = st.columns([2, 1])
            prod = c1.text_input("Nome do Investimento Atual", placeholder="Ex: CDB 105% CDI, Ações Itaú, Fundo DI...")
            classe = c2.selectbox("Categoria", ["Liquidez", "Renda Fixa", "Multimercado", "Ações / FIIs", "Previdência"])
            c3, c4, c5 = st.columns(3)
            val = c3.number_input("Valor Atual (R$)", min_value=100.0, value=10000.0, step=1000.0)
            ret = c4.number_input("Retorno Bruto Est. (% a.a.)", min_value=0.0, max_value=50.0, value=12.0, step=0.5)
            tax = c5.number_input("Taxa Adm. / Carregamento (% a.a.)", min_value=0.0, max_value=10.0, value=0.0, step=0.1)
            if st.form_submit_button("Adicionar ao Diagnóstico", use_container_width=True) and prod.strip():
                st.session_state.carteira_diagnostico_cliente.append({
                    "produto": prod.strip(),
                    "classe": classe,
                    "valor": float(val),
                    "retorno_aa": float(ret),
                    "taxa_adm": float(tax),
                })
                st.rerun()

        if st.session_state.carteira_diagnostico_cliente:
            st.caption("Remover ativo específico (1 clique):")
            for idx_a, ativo_item in enumerate(st.session_state.carteira_diagnostico_cliente):
                if st.button(
                    f"Remover: {ativo_item['produto']} ({brl(ativo_item['valor'])})",
                    key=f"del_ativo_diag_{idx_a}",
                    use_container_width=True
                ):
                    st.session_state.carteira_diagnostico_cliente.pop(idx_a)
                    st.rerun()

        if st.button("Limpar Lista para Novo Cliente", key="btn_limpar_diag"):
            st.session_state.carteira_diagnostico_cliente = []
            st.rerun()

    itens = st.session_state.carteira_diagnostico_cliente
    if not itens:
        st.info("Adicione pelo menos um investimento acima para gerar o Raio-X.")
        return

    taxas_bcb = buscar_taxas_bcb()
    selic_ref = float(taxas_bcb.get("selic", 13.75))

    diagnostico_itens = []
    valor_mantido = 0.0
    valor_migrar = 0.0

    for i in itens:
        ret_liq = i["retorno_aa"] - i["taxa_adm"]
        if i["taxa_adm"] <= 0.5 and ret_liq >= (selic_ref * 0.85):
            acao = "MANTER (Aproveitar)"
            motivo = "Bom retorno e baixa taxa. Evita IR/giro."
            valor_mantido += i["valor"]
        elif i["taxa_adm"] <= 1.0 and ret_liq >= (selic_ref * 0.75):
            acao = "AVALIAR VENCIMENTO"
            motivo = "Razoável; aguardar vencimento sem IR."
            valor_mantido += i["valor"]
        else:
            acao = "MIGRAR AGORA"
            motivo = "Taxa alta ou retorno abaixo da Selic."
            valor_migrar += i["valor"]

        diagnostico_itens.append({
            "Produto Atual": i["produto"],
            "Categoria": i["classe"],
            "Saldo": i["valor"],
            "Retorno Líq.": ret_liq,
            "Decisão Técnica": acao,
            "Justificativa": motivo,
        })

    patrimonio_atual = sum(i["valor"] for i in itens)
    retorno_liq_ponderado = sum(i["valor"] * (i["retorno_aa"] - i["taxa_adm"]) for i in itens) / patrimonio_atual
    custo_anual_taxas = sum(i["valor"] * (i["taxa_adm"] / 100.0) for i in itens)

    historico = st.session_state.get("historico_gestora", [])
    usando_mesa = False
    alocacao_modelo = []
    titulo_proposta = "Proposta Padrão"

    if historico:
        idx = min(st.session_state.get("indice_gestora_atual", len(historico) - 1), len(historico) - 1)
        dossie = historico[idx]
        p = dossie.get("pareceres", {})
        b = dossie.get("briefing", {})
        ativos_mesa = p.get("carteira_sugerida") or p.get("ativos") or []

        if isinstance(ativos_mesa, list) and len(ativos_mesa) > 0:
            for item_m in ativos_mesa:
                if isinstance(item_m, dict):
                    nome_at = item_m.get("ativo") or item_m.get("ticker") or item_m.get("nome") or "Ativo Recomendado"
                    peso_at = float(numero(item_m.get("peso") or item_m.get("percentual") or item_m.get("pct")) or 0.0)
                    ret_at = float(numero(item_m.get("retorno_est") or item_m.get("dy")) or (selic_ref + 1.0))
                    if peso_at > 0:
                        alocacao_modelo.append({"ativo": str(nome_at), "pct": peso_at, "ret_est": ret_at})

        if not alocacao_modelo and p.get("alocacao"):
            renda_anual_mesa = float(numero(p.get("renda_anual_estimada")) or 0.0)
            cap_mesa = float(b.get("capital") or patrimonio_atual)
            yield_mesa = (renda_anual_mesa / cap_mesa * 100.0) if (renda_anual_mesa > 0 and cap_mesa > 0) else (selic_ref + 1.2)
            alocacao_modelo = [
                {"ativo": f"Carteira Aprovada pelo Comitê ({b.get('perfil', 'Sob Medida')})", "pct": 100.0, "ret_est": yield_mesa}
            ]

        if alocacao_modelo:
            usando_mesa = True
            titulo_proposta = f"Carteira Aprovada pela Mesa ({b.get('nome', 'Cliente')})"

    anos_proj = st.slider("Prazo da Projeção (Anos)", min_value=3, max_value=20, value=10, step=1, key="slider_raiox_anos")

    if not usando_mesa:
        estrategia_alvo = st.selectbox(
            "Modelo de Carteira (Ou gere uma personalizada na aba Gestora)",
            ["Conservadora (Foco Liquidez e Isentos)", "Moderada (Equilíbrio Renda + Valor)", "Arrojada (Foco Dividendos e Crescimento)"],
            index=1,
            key="sel_estrategia_raiox"
        )
        if "Conservadora" in estrategia_alvo:
            alocacao_modelo = [
                {"ativo": "Tesouro Selic / CDB Liquidez Diária (100% CDI)", "pct": 50.0, "ret_est": selic_ref},
                {"ativo": "LCI / LCA Isentas de IR (95% CDI equiv.)", "pct": 35.0, "ret_est": selic_ref * 1.05},
                {"ativo": "Tesouro IPCA+ (Proteção Inflação)", "pct": 15.0, "ret_est": selic_ref + 0.5},
            ]
        elif "Arrojada" in estrategia_alvo:
            alocacao_modelo = [
                {"ativo": "Tesouro Selic / Pós-fixado (Reserva e Caixa)", "pct": 30.0, "ret_est": selic_ref},
                {"ativo": "Fundos Imobiliários (Renda Mensal Isenta)", "pct": 35.0, "ret_est": selic_ref + 1.5},
                {"ativo": "Ações Pagadoras de Dividendos (Carteira B3)", "pct": 35.0, "ret_est": selic_ref + 2.5},
            ]
        else:
            alocacao_modelo = [
                {"ativo": "Tesouro Selic / CDB 102% CDI (Liquidez)", "pct": 45.0, "ret_est": selic_ref * 1.02},
                {"ativo": "LCI / LCA e Debêntures Incentivadas (Isentas)", "pct": 30.0, "ret_est": selic_ref + 0.6},
                {"ativo": "FIIs & Ações de Dividendos (Geração de Renda)", "pct": 25.0, "ret_est": selic_ref + 1.6},
            ]
        titulo_proposta = f"Proposta {estrategia_alvo.split(' ')[0]} (Modelo)"

    soma_pesos = sum(a["pct"] for a in alocacao_modelo) or 100.0
    retorno_mesa_aa = sum((a["pct"] / soma_pesos) * a["ret_est"] for a in alocacao_modelo)

    retorno_mantido_aa = (
        sum(i["valor"] * (i["retorno_aa"] - i["taxa_adm"]) for i in itens if (i["taxa_adm"] <= 1.0 and (i["retorno_aa"] - i["taxa_adm"]) >= (selic_ref * 0.75))) / valor_mantido
        if valor_mantido > 0 else 0.0
    )
    retorno_hibrido_aa = (
        (valor_mantido * retorno_mantido_aa + valor_migrar * retorno_mesa_aa) / patrimonio_atual
        if patrimonio_atual > 0 else retorno_mesa_aa
    )

    futuro_atual = patrimonio_atual * ((1 + max(0.0, retorno_liq_ponderado) / 100.0) ** anos_proj)
    futuro_adaptado = patrimonio_atual * ((1 + retorno_hibrido_aa / 100.0) ** anos_proj)
    diferenca_patrimonial = futuro_adaptado - futuro_atual

    st.markdown(
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0;">'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Preservado (Manter)</div>'
        f'<div style="color:#00E676;font-size:16px;font-weight:800;">{brl(valor_mantido)}</div>'
        f'<div style="color:#64748B;font-size:10px;">Sem giro / sem IR</div></div>'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #FACC15;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Realocar (Migrar)</div>'
        f'<div style="color:#FACC15;font-size:16px;font-weight:800;">{brl(valor_migrar)}</div>'
        f'<div style="color:#EF4444;font-size:10px;">-{brl(custo_anual_taxas)}/ano em taxas</div></div>'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #EF4444;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Sem Mudar ({anos_proj}a)</div>'
        f'<div style="color:#FAFAFA;font-size:16px;font-weight:800;">{brl(futuro_atual)}</div>'
        f'<div style="color:#94A3B8;font-size:10px;">{retorno_liq_ponderado:.2f}% a.a.</div></div>'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Adaptada ({anos_proj}a)</div>'
        f'<div style="color:#00E676;font-size:16px;font-weight:800;">{brl(futuro_adaptado)}</div>'
        f'<div style="color:#00E676;font-size:10px;">+{brl(diferenca_patrimonial)}</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )


    st.markdown("**1A. Auditoria dos Ativos Atuais (O que Manter vs. O que Migrar)**")
    df_diag = pd.DataFrame(diagnostico_itens)
    tabela_html(df_diag, formatos={
        "Saldo": brl,
        "Retorno Líq.": lambda v: num_br(v, 2, "%"),
    })

    st.markdown(f"**1B. Onde Aplicar Apenas os {brl(valor_migrar)} Realocados — {titulo_proposta}**")
    if valor_migrar <= 0:
        st.success("Toda a carteira atual do cliente já está eficiente! Basta direcionar os próximos aportes mensais para os ativos recomendados pela Mesa.")
    else:
        if usando_mesa:
            st.success("Alocação carregada do Comitê dos 6 Departamentos, aplicada exclusivamente sobre o capital realocado.")
            p_mesa = historico[min(st.session_state.get("indice_gestora_atual", len(historico) - 1), len(historico) - 1)]["pareceres"]
            if p_mesa.get("alocacao"):
                st.markdown(f'<div class="caixa-parecer">{p_mesa.get("alocacao")}</div>', unsafe_allow_html=True)

        df_otim = pd.DataFrame([
            {
                "Destino do Capital Migrado": a["ativo"],
                "Peso": a["pct"],
                "Valor a Aplicar": valor_migrar * (a["pct"] / soma_pesos),
                "Retorno Est. a.a.": a["ret_est"],
            }
            for a in alocacao_modelo
            ])
        tabela_html(df_otim, formatos={
            "Peso": lambda v: num_br(v, 0, "%"),
            "Valor a Aplicar": brl,
            "Retorno Est. a.a.": lambda v: num_br(v, 2, "%"),
        })

    eixo_anos = list(range(0, anos_proj + 1))
    curva_atual = [patrimonio_atual * ((1 + max(0.0, retorno_liq_ponderado) / 100.0) ** a) for a in eixo_anos]
    curva_adaptada = [patrimonio_atual * ((1 + retorno_hibrido_aa / 100.0) ** a) for a in eixo_anos]

    fig_comp = go.Figure()
    fig_comp.add_trace(go.Scatter(
        x=eixo_anos, y=curva_adaptada, name=f"Carteira Adaptada ({brl(futuro_adaptado)})",
        mode="lines+markers", line=dict(color="#00E676", width=3)
    ))
    fig_comp.add_trace(go.Scatter(
        x=eixo_anos, y=curva_atual, name=f"Carteira Atual ({brl(futuro_atual)})",
        mode="lines+markers", line=dict(color="#EF4444", width=2, dash="dash")
    ))
    fig_comp.update_layout(
        template="plotly_dark", paper_bgcolor="#09090B", plot_bgcolor="#09090B",
        title=f"Evolução Patrimonial em {anos_proj} Anos (Preservando Bons Ativos)",
        xaxis_title="Anos", yaxis_title="Patrimônio (R$)",
        hovermode="x unified", height=380, legend=dict(orientation="h", y=-0.2)
    )
    fig_comp.update_xaxes(gridcolor="#1E293B")
    fig_comp.update_yaxes(gridcolor="#1E293B")
    st.plotly_chart(fig_comp, width="stretch", theme=None)

    

     
     
def renderizar_simulador_cliente(patrimonio_inicial, aporte_inicial):
    titulo_secao("2. Simulador de Independência Financeira & Estresse")
    st.caption("Ajuste os controles em tempo real durante a reunião para projetar patrimônio e renda passiva.")

    c1, c2 = st.columns(2)
    with c1:
        cap_sim = st.number_input("Patrimônio Inicial (R$)", min_value=0.0, value=float(patrimonio_inicial), step=5000.0, key="sim_cli_cap")
        renda_alvo = st.number_input("Renda Passiva Alvo (R$/mês)", min_value=500.0, value=8000.0, step=500.0, key="sim_cli_renda")
    with c2:
        aporte_sim = st.number_input("Aporte Mensal (R$)", min_value=0.0, value=float(aporte_inicial), step=250.0, key="sim_cli_aporte")
        anos_sim = st.slider("Prazo (Anos)", min_value=3, max_value=35, value=15, step=1, key="sim_cli_anos")
    st.caption(f"Resumo dos parâmetros: Capital inicial **{brl(cap_sim)}** · Aporte **{brl(aporte_sim)}/mês** · Meta **{brl(renda_alvo)}/mês**")

    cenario = st.radio(
        "Cenário Econômico:",
        ["Base (Equilibrado)", "Juros em Queda (Selic 9,5%)", "Estresse (Conservador)"],
        horizontal=True,
        key="sim_cli_cenario"
    )

    taxas_bcb = buscar_taxas_bcb()
    selic_ref = float(taxas_bcb.get("selic", 13.75))

    if "Juros em Queda" in cenario:
        taxa_anual = max(8.5, selic_ref - 3.5)
        yield_renda = 0.65
    elif "Estresse" in cenario:
        taxa_anual = max(7.5, selic_ref - 4.5)
        yield_renda = 0.60
    else:
        taxa_anual = selic_ref + 0.5
        yield_renda = 0.80

    taxa_mensal = ((1 + taxa_anual / 100.0) ** (1 / 12.0)) - 1
    saldo = cap_sim
    historico_anos = [0]
    historico_renda = [cap_sim * (yield_renda / 100.0)]

    for m in range(1, anos_sim * 12 + 1):
        saldo = saldo * (1 + taxa_mensal) + aporte_sim
        if m % 12 == 0:
            historico_anos.append(m // 12)
            historico_renda.append(saldo * (yield_renda / 100.0))

    renda_final_mensal = saldo * (yield_renda / 100.0)
    patrimonio_meta = renda_alvo / (yield_renda / 100.0)
    pct_meta = min(100.0, (renda_final_mensal / renda_alvo * 100.0)) if renda_alvo > 0 else 100.0
    diferenca_meta = saldo - patrimonio_meta
    cor_status = "#00E676" if diferenca_meta >= 0 else "#FACC15"
    txt_status = f"+{brl(diferenca_meta)}" if diferenca_meta >= 0 else f"Falta {brl(abs(diferenca_meta))}"

    st.markdown(
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0;">'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Patrimônio ({anos_sim}a)</div>'
        f'<div style="color:#FAFAFA;font-size:16px;font-weight:800;">{brl(saldo)}</div>'
        f'<div style="color:#94A3B8;font-size:10px;">{taxa_anual:.2f}% a.a.</div></div>'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Renda Passiva</div>'
        f'<div style="color:#00E676;font-size:16px;font-weight:800;">{brl(renda_final_mensal)}/mês</div>'
        f'<div style="color:#94A3B8;font-size:10px;">{pct_meta:.0f}% da meta</div></div>'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Capital p/ Meta</div>'
        f'<div style="color:#FAFAFA;font-size:16px;font-weight:800;">{brl(patrimonio_meta)}</div>'
        f'<div style="color:#94A3B8;font-size:10px;">Yield {yield_renda:.2f}% a.m.</div></div>'
        f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid {cor_status};border-radius:8px;padding:10px;">'
        f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Saldo vs. Meta</div>'
        f'<div style="color:{cor_status};font-size:16px;font-weight:800;">{txt_status}</div>'
        f'<div style="color:#94A3B8;font-size:10px;">Alvo: {brl(renda_alvo)}/mês</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    fig_sim = go.Figure()
    fig_sim.add_trace(go.Scatter(
        x=historico_anos, y=historico_renda, name="Renda Mensal (R$)",
        mode="lines+markers", line=dict(color="#00E676", width=3)
    ))
    fig_sim.add_hline(
        y=renda_alvo, line_dash="dash", line_color="#FACC15",
        annotation_text=f"Meta: {brl(renda_alvo)}/mês", annotation_position="top left"
    )
    fig_sim.update_layout(
        template="plotly_dark", paper_bgcolor="#09090B", plot_bgcolor="#09090B",
        title="Evolução da Renda Passiva vs. Meta",
        xaxis_title="Anos", yaxis_title="Renda Mensal (R$)",
        hovermode="x unified", height=350
    )
    fig_sim.update_xaxes(gridcolor="#1E293B")
    fig_sim.update_yaxes(gridcolor="#1E293B")
    st.plotly_chart(fig_sim, width="stretch", theme=None)

def renderizar_objetivos_cliente(patrimonio_disponivel):
    titulo_secao("3. Planejamento por Objetivos de Vida")
    st.caption("Divida o patrimônio em metas concretas por prazo para evitar resgates emocionais.")

    if "objetivos_cliente" not in st.session_state:
        st.session_state.objetivos_cliente = [
            {"meta": "Reserva de Tranquilidade", "alvo": 40000.0, "prazo_anos": 1},
            {"meta": "Troca de Imóvel / Projeto", "alvo": 150000.0, "prazo_anos": 5},
            {"meta": "Independência Financeira", "alvo": 600000.0, "prazo_anos": 15},
        ]

    with st.expander("Adicionar Novo Objetivo", expanded=False):
        with st.form("form_obj_cliente", clear_on_submit=True):
            c1, c2 = st.columns([2, 1])
            nome_m = c1.text_input("Nome do Objetivo", placeholder="Ex: Faculdade, Viagem, Casa...")
            prazo_m = c2.number_input("Prazo (Anos)", min_value=1, max_value=40, value=5, step=1)
            val_m = st.number_input("Valor Alvo (R$)", min_value=1000.0, value=50000.0, step=5000.0)
            if st.form_submit_button("Salvar Objetivo", use_container_width=True) and nome_m.strip():
                st.session_state.objetivos_cliente.append({
                    "meta": nome_m.strip(),
                    "alvo": float(val_m),
                    "prazo_anos": int(prazo_m),
                })
                st.rerun()

        if st.session_state.objetivos_cliente:
            st.caption("Remover objetivo específico (1 clique):")
            for idx_o, obj_item in enumerate(st.session_state.objetivos_cliente):
                if st.button(
                    f"Remover: {obj_item['meta']} ({brl(obj_item['alvo'])})",
                    key=f"del_obj_direto_{idx_o}",
                    use_container_width=True
                ):
                    st.session_state.objetivos_cliente.pop(idx_o)
                    st.rerun()

        if st.button("Limpar Todos", key="btn_limpar_obj"):
            st.session_state.objetivos_cliente = []
            st.rerun()



    objs = st.session_state.objetivos_cliente
    if not objs:
        st.info("Cadastre um objetivo acima para montar a linha do tempo patrimonial.")
        return

    objs_ordenados = sorted(objs, key=lambda x: x["prazo_anos"])
    saldo_restante = float(patrimonio_disponivel)
    linhas_obj = []

    for o in objs_ordenados:
        alocado = min(saldo_restante, o["alvo"])
        saldo_restante = max(0.0, saldo_restante - alocado)
        pct_coberto = (alocado / o["alvo"] * 100.0) if o["alvo"] > 0 else 100.0
        falta = max(0.0, o["alvo"] - alocado)
        aporte_necessario = falta / max(1, o["prazo_anos"] * 12)

        linhas_obj.append({
            "Objetivo": o["meta"],
            "Prazo": f"{o['prazo_anos']}a",
            "Meta": o["alvo"],
            "Garantido": alocado,
            "Cobertura": pct_coberto,
            "Aporte/Mês": aporte_necessario,
        })

    df_obj = pd.DataFrame(linhas_obj)
    tabela_html(df_obj, formatos={
        "Meta": brl,
        "Garantido": brl,
        "Cobertura": lambda v: num_br(v, 0, "%"),
        "Aporte/Mês": brl,
    })

 
def aba_apresentacao_cliente(resultados):
    st.markdown(
        '<div style="background:#0F172A;border:1px solid #1E293B;border-left:4px solid #00E676;border-radius:10px;padding:14px 16px;margin-bottom:14px;">'
        '<div style="color:#00E676;font-size:11px;font-weight:800;letter-spacing:0.08em;text-transform:uppercase;">Modo Apresentação · Atendimento ao Cliente</div>'
        '<div style="color:#FAFAFA;font-size:17px;font-weight:700;margin-top:2px;">Planejamento Patrimonial & Simulações</div></div>',
        unsafe_allow_html=True,
    )

    historico = st.session_state.get("historico_gestora", [])
    if historico:
        idx = min(st.session_state.get("indice_gestora_atual", len(historico) - 1), len(historico) - 1)
        cliente_atual = historico[idx]["briefing"]
        st.caption(
            f"Cliente ativo na sessão: **{cliente_atual['nome']}** · "
            f"Capital Inicial: **{brl(cliente_atual['capital'])}** · "
            f"Aporte Mensal: **{brl(cliente_atual.get('aporte_mensal', 0.0))}** · "
            f"Perfil: **{cliente_atual['perfil']}**"
        )
    else:
        st.info("Dica: Preencha o briefing do cliente na aba **Gestora** (no Terminal do Gestor) para carregar os dados dele automaticamente aqui.")

    abas_cliente = st.tabs([
        "1. Raio-X & Custos",
        "2. Simulador Interativo",
        "3. Objetivos & Metas",
        "4. Proposta do Comitê"
    ])

    with abas_cliente[0]:
        renderizar_raiox_cliente()

    with abas_cliente[1]:
        itens_diag = st.session_state.get("carteira_diagnostico_cliente", [])
        pat_base = sum(i["valor"] for i in itens_diag) if itens_diag else 100000.0
        ap_base = cliente_atual.get("aporte_mensal", 2000.0) if historico else 2000.0
        renderizar_simulador_cliente(pat_base, ap_base)

    with abas_cliente[2]:
        itens_diag = st.session_state.get("carteira_diagnostico_cliente", [])
        pat_base = sum(i["valor"] for i in itens_diag) if itens_diag else 100000.0
        renderizar_objetivos_cliente(pat_base)


    with abas_cliente[3]:
        titulo_secao("4. Parecer Executivo & Proposta para o Cliente")
        itens_diag = st.session_state.get("carteira_diagnostico_cliente", [])
        pat_total = sum(i["valor"] for i in itens_diag) if itens_diag else 0.0
        objs_cli = st.session_state.get("objetivos_cliente", [])

        if historico:
            idx = min(st.session_state.get("indice_gestora_atual", len(historico) - 1), len(historico) - 1)
            p = historico[idx]["pareceres"]
            b = historico[idx]["briefing"]
            renda_anual = numero(p.get("renda_anual_estimada")) or 0.0
            nome_cli = b.get("nome", "Cliente")

            st.markdown(
                '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin:10px 0;">'
                f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:8px;padding:10px;">'
                f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Perfil</div>'
                f'<div style="color:#FAFAFA;font-size:15px;font-weight:800;">{html.escape(b["perfil"])}</div></div>'
                f'<div style="background:#0F172A;border:1px solid #1E293B;border-radius:8px;padding:10px;">'
                f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Renda Anual</div>'
                f'<div style="color:#FAFAFA;font-size:15px;font-weight:800;">{brl(renda_anual)}</div></div>'
                f'<div style="background:#0F172A;border:1px solid #1E293B;border-top:2px solid #00E676;border-radius:8px;padding:10px;">'
                f'<div style="color:#94A3B8;font-size:10px;text-transform:uppercase;">Renda Mensal</div>'
                f'<div style="color:#00E676;font-size:15px;font-weight:800;">{brl(renda_anual / 12)}</div></div>'
                '</div>',
                unsafe_allow_html=True,
            )

            st.markdown(f'<div class="caixa-parecer"><h3>Estratégia de Alocação</h3>\n\n{p.get("alocacao", "")}\n\n</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="caixa-parecer"><h3>Resumo Executivo da Diretoria</h3>\n\n{p.get("diretoria", "")}\n\n</div>', unsafe_allow_html=True)

            linhas_relatorio = [
                f"PROPOSTA DE PLANEJAMENTO PATRIMONIAL - {nome_cli.upper()}",
                "=" * 55,
                f"Perfil de Investidor: {b.get('perfil', '-')}",
                f"Capital Inicial Declarado: {brl(b.get('capital', 0.0))}",
                f"Aporte Mensal Planejado: {brl(b.get('aporte_mensal', 0.0))}",
                f"Renda Anual Estimada: {brl(renda_anual)} ({brl(renda_anual / 12)}/mês)",
                "",
                "1. DIAGNOSTICO DA CARTEIRA ATUAL",
                "-" * 35,
            ]
            for it in itens_diag:
                linhas_relatorio.append(f"- {it['produto']}: {brl(it['valor'])} (Taxa: {it['taxa_adm']:.2f}% a.a.)")

            if objs_cli:
                linhas_relatorio.extend(["", "2. OBJETIVOS MAPEADOS", "-" * 35])
                for ob in objs_cli:
                    linhas_relatorio.append(f"- {ob['meta']} ({ob['prazo_anos']} anos): Meta de {brl(ob['alvo'])}")

            linhas_relatorio.extend([
                "",
                "3. ESTRATEGIA DE ALOCACAO RECOMENDADA",
                "-" * 35,
                str(p.get("alocacao", "")),
                "",
                "4. PARECER EXECUTIVO DA DIRETORIA",
                "-" * 35,
                str(p.get("diretoria", "")),
            ])
            texto_proposta = "\n".join(linhas_relatorio)

            st.download_button(
                label="Baixar Proposta Executiva para Enviar ao Cliente (.txt)",
                data=texto_proposta.encode("utf-8"),
                file_name=f"proposta_{nome_cli.lower().replace(' ', '_')}.txt",
                mime="text/plain",
                use_container_width=True,
                key="btn_baixar_proposta_cliente"
            )
        else:
            st.warning("Nenhum dossiê gerado ainda. Vá até o **Terminal do Gestor > Gestora** e clique em **Convocar Comitê dos 6 Departamentos**.")
            if pat_total > 0:
                resumo_rapido = (
                    f"DIAGNOSTICO PRELIMINAR DE CARTEIRA\n"
                    f"Patrimonio Avaliado: {brl(pat_total)}\n"
                    + "\n".join([f"- {it['produto']}: {brl(it['valor'])}" for it in itens_diag])
                )
                st.download_button(
                    label="Baixar Resumo do Diagnóstico Preliminar (.txt)",
                    data=resumo_rapido.encode("utf-8"),
                    file_name="diagnostico_preliminar.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key="btn_baixar_diag_preliminar"
                )
   
def main():
    if "tickers" not in st.session_state:
        st.session_state.tickers = TICKERS_PADRAO.copy()
    if "modo_app" not in st.session_state:
        st.session_state.modo_app = "gestor"

    cabecalho()

    css_nav = (
        "<style>"
        "div[data-testid='stHorizontalBlock']:has(button[kind='primary']),"
        "div[data-testid='stHorizontalBlock']:has(button[kind='secondary']){"
        "display:flex!important;flex-direction:row!important;align-items:stretch!important;gap:8px!important;margin:4px 0 12px!important;}"
        "div[data-testid='stHorizontalBlock']:has(button[kind='primary'])>div,"
        "div[data-testid='stHorizontalBlock']:has(button[kind='secondary'])>div{flex:1 1 0!important;min-width:0!important;}"
        "div[data-testid='stHorizontalBlock']:has(button[kind='primary']) button,"
        "div[data-testid='stHorizontalBlock']:has(button[kind='secondary']) button{"
        "width:100%!important;height:40px!important;border-radius:7px!important;padding:0 10px!important;"
        "font-family:ui-monospace,'SF Mono',Menlo,Consolas,monospace!important;font-size:12px!important;font-weight:800!important;letter-spacing:0.06em!important;margin:0!important;}"
        "div[data-testid='stHorizontalBlock']:has(button[kind='primary']) button[kind='primary'],"
        "div[data-testid='stHorizontalBlock']:has(button[kind='secondary']) button[kind='primary']{"
        "background:#063729!important;color:#00E676!important;border:1px solid #00E676!important;}"
        "div[data-testid='stHorizontalBlock']:has(button[kind='primary']) button[kind='secondary'],"
        "div[data-testid='stHorizontalBlock']:has(button[kind='secondary']) button[kind='secondary']{"
        "background:#111827!important;color:#94A3B8!important;border:1px solid #1E293B!important;}"
        "</style>"
    )
    st.markdown(css_nav, unsafe_allow_html=True)

    col_nav1, col_nav2 = st.columns(2)
    with col_nav1:
        if st.button(
            "TERMINAL DO GESTOR",
            type="primary" if st.session_state.modo_app == "gestor" else "secondary",
            use_container_width=True,
            key="nav_btn_gestor"
        ):
            st.session_state.modo_app = "gestor"
            st.rerun()

    with col_nav2:
        if st.button(
            "ÁREA DO CLIENTE",
            type="primary" if st.session_state.modo_app == "cliente" else "secondary",
            use_container_width=True,
            key="nav_btn_cliente"
        ):
            st.session_state.modo_app = "cliente"
            st.rerun()

    if st.session_state.modo_app == "gestor":
        barra_lateral()
        resultados = carregar_acoes(st.session_state.tickers)
        variacoes = painel_resumo(st.session_state.tickers)
        painel_radar(resultados, variacoes)
        abas = st.tabs([
            "Ranking", "Raio-X", "Preço Teto", "Batalha",
            "Day Trade", "FIIs", "Notícias", "Minha Carteira",
            "Simulador Renda Passiva", "Renda Fixa", "Calendário", "Gestora"
        ])
        with abas[0]:
            aba_ranking(resultados, variacoes)
        with abas[1]:
            aba_raiox(resultados, variacoes)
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
        with abas[7]:
            aba_minha_carteira(resultados)
        with abas[8]:
            aba_simulador_renda_passiva()
        with abas[9]:
            aba_renda_fixa()
        with abas[10]:
            aba_calendario()
        with abas[11]:
            aba_gestora(resultados)
    else:
        resultados = carregar_acoes(st.session_state.tickers)
        aba_apresentacao_cliente(resultados)


main()

                   
     
	 
 
