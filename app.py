import csv
import io
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="Portal da Transparência (StayFam BR)",
    page_icon="assets/logo.jpg" if Path("assets/logo.jpg").exists() else None,
    layout="wide",
)

# ==========================================
# PERSONALIZAÇÃO RÁPIDA (edite só aqui!)
# ==========================================
TITULO = "Portal da Transparência (StayFam BR)"
BIO_FANBASE = """
Espaço dedicado à prestação de contas da **StayFam BR**.
Aqui você acompanha as entradas, saídas, projetos de stream, rifas e comprovantes atualizados.
"""
INFO_EXTRA = "Dúvidas ou comprovantes? Confira a pasta oficial no Google Drive abaixo."
LOGO_PATH = Path("assets/logo.jpg")

# Cores baseadas na sua logo
COR_FUNDO = "#F2F7F0"
COR_CARD = "#FFFFFF"
COR_BORDA = "#CFE0C8"
COR_TEXTO = "#111111"
COR_ENTRADA = "#1E7E34"
COR_SAIDA = "#B91C1C"
COR_LINHA_SALDO = "#111111"

st.markdown(f"""
<style>
  .stApp {{
    background-color: {COR_FUNDO};
    color: {COR_TEXTO};
  }}
  div[data-testid="stMetric"] {{
    background-color: {COR_CARD};
    border: 1.5px solid {COR_BORDA};
    border-radius: 14px;
    padding: 14px 16px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
  }}
  .bio-box {{
    background-color: #E4F0DF;
    border-left: 4px solid {COR_TEXTO};
    border-radius: 10px;
    padding: 14px 16px;
    margin-top: 8px;
    margin-bottom: 18px;
    font-size: 15px;
    line-height: 1.5;
  }}
  .stLinkButton > a {{
    border-radius: 10px;
    border: 1.5px solid {COR_TEXTO};
    font-weight: 600;
  }}
  div[data-testid="stDataFrame"] {{
    background-color: {COR_CARD};
    border: 1px solid {COR_BORDA};
    border-radius: 12px;
    padding: 6px;
  }}
</style>
""", unsafe_allow_html=True)

URLS = {
    "2026": "https://docs.google.com/spreadsheets/d/e/2PACX-1vRq1KItBcgM6VSqkTR6gg2ZgzHQmQEMpU2SJL8BnVGHhVIPAGypg8QzwEb1rkM0ESCPiI8ScPCX2sjr/pub?output=csv",
    "2025": "https://docs.google.com/spreadsheets/d/e/2PACX-1vRvD1Pv6nb645t9Tvba2XtnJ3Qtwx3RtYKFQcOQGeKw5VLcuXbDUdeK6q-K92mzX5dseZ6WIyDRPgI0/pub?output=csv",
}
DRIVE_COMPROVANTES_URL = "https://drive.google.com/drive/folders/14atPa1OiPet_ypVpptyUJ4blnEVM8ACT"

ORDEM_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]
MESES_SET = {m.upper(): m for m in ORDEM_MESES}


def parse_num(val):
    if val is None:
        return None
    s = str(val).strip().replace("R$", "").replace("\u00a0", "").replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def formatar_brl(valor):
    if valor is None or pd.isna(valor):
        return "—"
    neg = valor < 0
    abs_val = abs(float(valor))
    texto = f"{abs_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {texto}" if neg else f"R$ {texto}"


def parse_blocos_csv(csv_text: str):
    rows = list(csv.reader(io.StringIO(csv_text)))
    itens = []
    saldos = {}
    totais = {}

    for r_idx, row in enumerate(rows):
        for c_idx, cell in enumerate(row):
            chave = (cell or "").strip().upper()
            if chave not in MESES_SET:
                continue

            mes_label = MESES_SET[chave]
            col_saidas = c_idx + 5
            dentro = False

            for i in range(r_idx + 1, len(rows)):
                curr = rows[i]
                head = (curr[c_idx] or "").strip().upper() if c_idx < len(curr) else ""
                if head in MESES_SET:
                    break

                trecho_topo = " ".join((curr[k] or "") for k in range(c_idx, min(c_idx + 9, len(curr)))).upper()
                if "TOTAL ARRECADO" in trecho_topo or "TOTAL ARRECADADO" in trecho_topo:
                    ent_tot = parse_num(curr[c_idx + 1]) if c_idx + 1 < len(curr) else None
                    sai_tot = parse_num(curr[c_idx + 6]) if c_idx + 6 < len(curr) else None
                    totais[mes_label] = {
                        "ent": abs(ent_tot) if ent_tot is not None else None,
                        "sai": abs(sai_tot) if sai_tot is not None else None,
                    }

                if head == "NOME":
                    dentro = True
                    for off in range(3, 9):
                        if c_idx + off < len(curr) and (curr[c_idx + off] or "").strip().upper() == "NOME":
                            col_saidas = c_idx + off
                            break
                    continue

                if not dentro:
                    continue

                if head in ("SALDO", "TOTAL"):
                    s_val = parse_num(curr[c_idx + 1]) if c_idx + 1 < len(curr) else None
                    if s_val is not None:
                        saldos[mes_label] = s_val
                else:
                    e_nome = (curr[c_idx] or "").strip() if c_idx < len(curr) else ""
                    e_val = parse_num(curr[c_idx + 1]) if c_idx + 1 < len(curr) else None
                    e_data = (curr[c_idx + 2] or "").strip() if c_idx + 2 < len(curr) else ""
                    e_comp = (curr[c_idx + 3] or "").strip() if c_idx + 3 < len(curr) else ""
                    if e_nome and e_val is not None:
                        itens.append({
                            "Mês": mes_label,
                            "Data": e_data or "—",
                            "Tipo": "Entrada",
                            "Descrição": e_nome,
                            "Valor": e_val,
                            "Comprovante": e_comp,
                        })

                s_off = col_saidas
                if s_off < len(curr) and not (curr[s_off] or "").strip():
                    for extra in (1, 2):
                        if s_off + extra + 1 < len(curr):
                            cand_nome = (curr[s_off + extra] or "").strip()
                            cand_val = parse_num(curr[s_off + extra + 1])
                            if cand_nome and cand_val is not None:
                                s_off += extra
                                break

                s_nome = (curr[s_off] or "").strip() if s_off < len(curr) else ""
                s_val = parse_num(curr[s_off + 1]) if s_off + 1 < len(curr) else None
                s_data = (curr[s_off + 2] or "").strip() if s_off + 2 < len(curr) else ""
                s_comp = (curr[s_off + 3] or "").strip() if s_off + 3 < len(curr) else ""
                if s_nome and s_val is not None and s_nome.upper() not in ("SALDO", "TOTAL", "NOME"):
                    itens.append({
                        "Mês": mes_label,
                        "Data": s_data or "—",
                        "Tipo": "Saída",
                        "Descrição": s_nome,
                        "Valor": s_val,
                        "Comprovante": s_comp,
                    })

    df = pd.DataFrame(itens)
    meses_presentes = [
        m for m in ORDEM_MESES
        if (not df.empty and m in set(df["Mês"])) or m in saldos or m in totais
    ]
    return df, saldos, totais, meses_presentes


@st.cache_data(ttl=300, show_spinner=False)
def carregar_dados_ano(ano: str):
    resp = requests.get(URLS[ano], timeout=20)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return parse_blocos_csv(resp.text)


# ==========================================
# CABEÇALHO COM LOGO + TÍTULO + BIO
# ==========================================
col_logo, col_titulo = st.columns([1, 5], vertical_alignment="center")
with col_logo:
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), width=110)
with col_titulo:
    st.title(TITULO)
    if INFO_EXTRA.strip():
        st.caption(INFO_EXTRA)

if BIO_FANBASE.strip():
    st.markdown(f'<div class="bio-box">{BIO_FANBASE.strip()}</div>', unsafe_allow_html=True)

col_top_a, col_top_b = st.columns([2, 1])
with col_top_a:
    ano = st.radio("Ano de referência", ["2026", "2025"], horizontal=True)
with col_top_b:
    st.link_button("Abrir comprovantes (Drive)", DRIVE_COMPROVANTES_URL, use_container_width=True)

try:
    df, saldos, totais, meses_ano = carregar_dados_ano(ano)
except Exception as exc:
    st.error(f"Não foi possível carregar a planilha de {ano}: {exc}")
    st.stop()

if df.empty and not saldos:
    st.warning("Nenhum lançamento ou saldo encontrado para o ano selecionado.")
    st.stop()

# Filtros
f1, f2, f3 = st.columns([1.2, 1.2, 2])
mes_sel = f1.selectbox("Mês", ["Todos os meses"] + meses_ano)
tipo_sel = f2.selectbox("Tipo", ["Todos", "Entrada", "Saída"])
busca = f3.text_input("Buscar descrição", placeholder="Ex.: Rifa, Rendimento, Vila...")

df_filt = df.copy()
if mes_sel != "Todos os meses":
    df_filt = df_filt[df_filt["Mês"] == mes_sel]
if tipo_sel != "Todos":
    df_filt = df_filt[df_filt["Tipo"] == tipo_sel]
if busca.strip():
    df_filt = df_filt[df_filt["Descrição"].str.contains(busca.strip(), case=False, na=False)]

# KPIs
if mes_sel != "Todos os meses" and tipo_sel == "Todos" and not busca.strip() and mes_sel in totais:
    total_ent = totais[mes_sel]["ent"] if totais[mes_sel]["ent"] is not None else 0.0
    total_sai = totais[mes_sel]["sai"] if totais[mes_sel]["sai"] is not None else 0.0
else:
    total_ent = float(df_filt[df_filt["Tipo"] == "Entrada"]["Valor"].sum()) if not df_filt.empty else 0.0
    total_sai = abs(float(df_filt[df_filt["Tipo"] == "Saída"]["Valor"].sum())) if not df_filt.empty else 0.0

if mes_sel != "Todos os meses" and mes_sel in saldos:
    saldo_exibido = saldos[mes_sel]
elif meses_ano and meses_ano[-1] in saldos:
    saldo_exibido = saldos[meses_ano[-1]]
else:
    saldo_exibido = total_ent - total_sai

k1, k2, k3 = st.columns(3)
k1.metric("Total Arrecadado", formatar_brl(total_ent))
k2.metric("Total Gasto", formatar_brl(total_sai))
k3.metric("Saldo", formatar_brl(saldo_exibido))

# Série mensal para gráficos
serie_rows = []
saldo_acumulado = 0.0
for m in meses_ano:
    sub = df[df["Mês"] == m] if not df.empty else pd.DataFrame()
    ent_m = totais[m]["ent"] if (m in totais and totais[m]["ent"] is not None) else (
        float(sub[sub["Tipo"] == "Entrada"]["Valor"].sum()) if not sub.empty else 0.0
    )
    sai_m = totais[m]["sai"] if (m in totais and totais[m]["sai"] is not None) else (
        abs(float(sub[sub["Tipo"] == "Saída"]["Valor"].sum())) if not sub.empty else 0.0
    )
    if m in saldos:
        saldo_acumulado = saldos[m]
    else:
        saldo_acumulado += ent_m - sai_m
    serie_rows.append({"Mês": m, "Entradas": ent_m, "Saídas": sai_m, "Saldo": saldo_acumulado})

df_serie = pd.DataFrame(serie_rows)

# Gráficos
g1, g2 = st.columns(2)
with g1:
    st.subheader("Entrada × Saída por mês")
    fig_bar = go.Figure()
    fig_bar.add_trace(go.Bar(x=df_serie["Mês"], y=df_serie["Entradas"], name="Entradas", marker_color=COR_ENTRADA))
    fig_bar.add_trace(go.Bar(x=df_serie["Mês"], y=df_serie["Saídas"], name="Saídas", marker_color=COR_SAIDA))
    fig_bar.update_layout(
        barmode="group",
        height=360,
        margin=dict(l=10, r=10, t=20, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        yaxis_title="R$",
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with g2:
    st.subheader("Evolução do saldo")
    fig_line = go.Figure()
    fig_line.add_trace(go.Scatter(
        x=df_serie["Mês"],
        y=df_serie["Saldo"],
        mode="lines+markers",
        name="Saldo",
        line=dict(color=COR_LINHA_SALDO, width=3),
        fill="tozeroy",
        fillcolor="rgba(17, 17, 17, 0.08)",
    ))
    fig_line.update_layout(
        height=360,
        margin=dict(l=10, r=10, t=20, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="R$",
    )
    st.plotly_chart(fig_line, use_container_width=True)

# Tabela
st.subheader("Extrato detalhado")
if df_filt.empty:
    st.info("Nenhum registro corresponde aos filtros selecionados.")
else:
    df_show = df_filt[["Mês", "Data", "Tipo", "Descrição", "Valor", "Comprovante"]].copy()
    df_show["Valor"] = df_show["Valor"].apply(formatar_brl)
    st.dataframe(df_show, use_container_width=True, hide_index=True)
e.update_layout(
        height=360,
        margin=dict(l=10, r=10, t=20, b=10),
        yaxis_title="R$",
    )
    st.plotly_chart(fig_line, use_container_width=True)

# Tabela de lançamentos
st.subheader("Extrato detalhado")
if df_filt.empty:
    st.info("Nenhum registro corresponde aos filtros selecionados.")
else:
    df_show = df_filt[["Mês", "Data", "Tipo", "Descrição", "Valor", "Comprovante"]].copy()
    df_show["Valor"] = df_show["Valor"].apply(formatar_brl)
    st.dataframe(df_show, use_container_width=True, hide_index=True)
