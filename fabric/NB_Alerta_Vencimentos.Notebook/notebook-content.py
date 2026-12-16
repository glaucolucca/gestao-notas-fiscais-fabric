# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "mirrored_db": {
# META       "known_mirrored_dbs": [
# META         {
# META           "id": "00000000-0000-0000-0000-000000000000"
# META         }
# META       ]
# META     }
# META   }
# META }

# MARKDOWN ********************

# # Alerta de vencimentos
# Monta um e-mail por responsável com as notas em aberto vencidas ou a vencer; quem envia é o pipeline `PL_Envio_Email`.

# PARAMETERS CELL ********************

EMAIL_ADMIN = ""                 
MODO_ADMIN = "copia"            
DIAS_ALERTA = 3                  
DATA_REFERENCIA = ""             
EMAIL_TESTE = "seu.email@empresa.com"                 
DRY_RUN = False                  

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import datetime as dt
import html
import json
from zoneinfo import ZoneInfo

import pandas as pd
from decimal import Decimal

SERVIDOR = "<seu-servidor>.database.fabric.microsoft.com"
BANCO = "NotasFiscais-<id-do-banco>"
FUSO = ZoneInfo("America/Sao_Paulo")

if MODO_ADMIN not in ("consolidado", "copia"):
    raise ValueError("MODO_ADMIN deve ser 'consolidado' ou 'copia'.")

hoje = dt.date.fromisoformat(DATA_REFERENCIA) if DATA_REFERENCIA else dt.datetime.now(FUSO).date()
DIAS_ALERTA = int(DIAS_ALERTA)


def consultar(sql: str) -> pd.DataFrame:
    """Lê do banco NotasFiscais com o token de quem executa o notebook/pipeline."""
    token = notebookutils.credentials.getToken("https://database.windows.net/")
    return (
        spark.read.format("jdbc")
        .option("url", f"jdbc:sqlserver://{SERVIDOR}:1433;database={BANCO};encrypt=true;"
                       "trustServerCertificate=false;loginTimeout=60")
        .option("accessToken", token)
        .option("query", sql)
        .load()
        .toPandas()
    )


def brl(valor) -> str:
    # o banco devolve DECIMAL(18,2) como Decimal; formatar sem converter para float evita erro de arredondamento
    valor = Decimal(0) if valor is None or pd.isna(valor) else Decimal(str(valor))
    texto = f"{valor:,.2f}"
    return "R$ " + texto.replace(",", "#").replace(".", ",").replace("#", ".")


def data_br(valor) -> str:
    return pd.to_datetime(valor).strftime("%d/%m/%Y") if pd.notna(valor) else "—"


def ou(*valores) -> str:
    """Primeiro valor preenchido (o banco devolve vazio como None ou NaN)."""
    return next((str(v) for v in valores if v is not None and not pd.isna(v) and str(v).strip()), "")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

limite = (hoje + dt.timedelta(days=DIAS_ALERTA)).isoformat()
abertas = consultar(f"""
    SELECT
        ISNULL(f.[Num_Nota], 'Sem número') AS [Num_Nota],  -- cópias da recorrência ainda sem a nota real
        forn.[Razao_Social]                 AS [Fornecedor],
        cat.[Descricao_Categoria]           AS [Categoria],
        f.[Valor_Total]                     AS [Valor_Total],
        cv.[Data]                           AS [Vencimento],
        LOWER(u.[Email_Usuario])            AS [Responsavel],
        u.[Nome_Completo]                   AS [Nome_Responsavel]
    FROM [dbo].[Fato_NotasFiscais] AS f
    INNER JOIN [dbo].[Dim_Calendario] AS cv ON cv.[ID_Calendario] = f.[SK_Data_Vencimento]
    INNER JOIN [dbo].[Dim_Fornecedores] AS forn ON forn.[ID_Fornecedor] = f.[SK_Fornecedor]
    LEFT JOIN [dbo].[Dim_Categoria_Servico] AS cat ON cat.[ID_Categoria_Servico] = forn.[SK_Categoria_Servico]
    INNER JOIN [dbo].[Dim_Usuarios] AS u ON u.[ID_Usuario] = f.[SK_Usuario]
    WHERE f.[Cancelada] = 0
      AND f.[SK_Data_Pagamento] IS NULL
      AND cv.[Data] <= '{limite}'
""")

abertas["Dias"] = (pd.to_datetime(abertas["Vencimento"]) - pd.Timestamp(hoje)).dt.days
abertas = abertas.sort_values(["Dias", "Fornecedor"])
print(f"{hoje}: {len(abertas)} nota(s) vencidas ou vencendo em até {DIAS_ALERTA} dias")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# HTML do e-mail 
AZUL, INK, INK2, BORDA, FUNDO = "#0F6CBD", "#262B36", "#5B6270", "#E4E7EC", "#F4F5F8"
VERMELHO, AMBAR = "#C4314B", "#9A6B00"
E = html.escape
QUEBRA = {"Fornecedor", "Responsável", "Categoria"} 


def kpi(rotulo, valor, detalhe, cor):
    return f"""
      <td width="33%" style="padding:6px;">
        <table width="100%" cellpadding="0" cellspacing="0" style="background:{FUNDO};border-radius:10px;border-left:4px solid {cor};">
          <tr><td style="padding:12px 14px;font-family:Segoe UI,Arial,sans-serif;">
            <div style="font-size:12px;color:{INK2};">{E(rotulo)}</div>
            <div style="font-size:20px;font-weight:600;color:{INK};margin-top:2px;">{E(valor)}</div>
            <div style="font-size:12px;color:{INK2};margin-top:2px;">{E(detalhe)}</div>
          </td></tr>
        </table>
      </td>"""


def situacao(dias):
    if dias < 0:
        n = -dias
        return f'<span style="color:{VERMELHO};font-weight:600;">Vencida há {n} dia{"s" if n > 1 else ""}</span>'
    if dias == 0:
        return f'<span style="color:{AMBAR};font-weight:600;">Vence hoje</span>'
    texto = "Vence amanhã" if dias == 1 else f"Vence em {dias} dias"
    return f'<span style="color:{AZUL};font-weight:600;">{texto}</span>'


def secao(titulo, cor, df, visao_geral):
    if df.empty:
        return ""
    colunas = [("Nota", "left"), ("Fornecedor", "left")]
    if visao_geral:
        colunas.append(("Responsável", "left"))
    colunas += [("Vencimento", "left"), ("Situação", "left"), ("Valor", "right")]
    cab = "".join(
        f'<th align="{a}" style="padding:8px 10px;font-size:12px;color:{INK2};font-weight:600;'
        f'border-bottom:1px solid {BORDA};">{E(c)}</th>' for c, a in colunas)
    linhas = ""
    for r in df.itertuples():
        valores = [E(r.Num_Nota), E(r.Fornecedor)]
        if visao_geral:
            valores.append(E(ou(r.Nome_Responsavel, r.Responsavel, "—")))
        valores += [data_br(r.Vencimento), situacao(r.Dias), brl(r.Valor_Total)]
        linhas += "<tr>" + "".join(
            f'<td align="{a}" style="padding:8px 10px;font-size:13px;color:{INK};border-bottom:1px solid #EEF0F4;'
                f'{"" if c in QUEBRA else "white-space:nowrap;"}">{v}</td>'
            for v, (c, a) in zip(valores, colunas)) + "</tr>"
    return f"""
      <tr><td style="padding:22px 24px 4px;font-family:Segoe UI,Arial,sans-serif;">
        <div style="font-size:15px;font-weight:600;color:{INK};margin-bottom:8px;border-left:4px solid {cor};padding-left:8px;">
          {E(titulo)} · {len(df)} nota(s) · {brl(df["Valor_Total"].sum())}
        </div>
        <table width="100%" cellpadding="0" cellspacing="0" style="font-family:Segoe UI,Arial,sans-serif;border-collapse:collapse;">
          <tr style="background:{FUNDO};">{cab}</tr>{linhas}
        </table>
      </td></tr>"""


def email_alerta(nome, df, visao_geral):
    vencidas, hoje_df, proximas = df[df["Dias"] < 0], df[df["Dias"] == 0], df[df["Dias"] > 0]
    saudacao = f"Olá, {E(nome)}!" if nome else "Olá!"
    intro = ("Estas são todas as notas em aberto que pedem atenção" if visao_geral
             else "Estas notas sob sua responsabilidade pedem atenção")
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:{FUNDO};">
<table width="100%" cellpadding="0" cellspacing="0" style="background:{FUNDO};padding:24px 0;">
<tr><td align="center">
  <table width="640" cellpadding="0" cellspacing="0" style="background:#FFFFFF;border-radius:12px;overflow:hidden;border:1px solid {BORDA};">
    <tr><td style="background:{VERMELHO if len(vencidas) else AMBAR};padding:22px 24px;font-family:Segoe UI,Arial,sans-serif;">
      <div style="font-size:12px;color:#FFE9EC;letter-spacing:.5px;">ALERTA DE VENCIMENTO</div>
      <div style="font-size:22px;font-weight:600;color:#FFFFFF;margin-top:4px;">{len(df)} nota(s) para acompanhar</div>
    </td></tr>
    <tr><td style="padding:20px 24px 4px;font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:{INK};">
      {saudacao}<br>{intro} em <b>{hoje:%d/%m/%Y}</b>.
    </td></tr>
    <tr><td style="padding:10px 18px 0;">
      <table width="100%" cellpadding="0" cellspacing="0"><tr>
        {kpi("Vencidas", brl(vencidas["Valor_Total"].sum()), f"{len(vencidas)} nota(s)", VERMELHO)}
        {kpi("Vencem hoje", brl(hoje_df["Valor_Total"].sum()), f"{len(hoje_df)} nota(s)", AMBAR)}
        {kpi(f"Próximos {DIAS_ALERTA} dias", brl(proximas["Valor_Total"].sum()), f"{len(proximas)} nota(s)", AZUL)}
      </tr></table>
    </td></tr>
    {secao("Vencidas", VERMELHO, vencidas, visao_geral)}
    {secao("Vencem hoje", AMBAR, hoje_df, visao_geral)}
    {secao(f"Vencem nos próximos {DIAS_ALERTA} dias", AZUL, proximas, visao_geral)}
    <tr><td style="padding:24px;font-family:Segoe UI,Arial,sans-serif;font-size:11px;color:#9AA1AD;">
      Ao registrar o pagamento no sistema, a nota sai deste alerta.<br>
      Enviado automaticamente pelo sistema de gestão de notas fiscais. Não responda este e-mail.
    </td></tr>
  </table>
</td></tr></table>
</body></html>"""

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# quem recebe o quê
admins = sorted(
    set(consultar("SELECT LOWER([Email_Usuario]) AS [Email] FROM [dbo].[Dim_Usuarios] WHERE [Admin] = 1")["Email"])
    | {e.strip().lower() for e in EMAIL_ADMIN.split(";") if e.strip()}
)
if not admins:
    raise ValueError("Nenhum administrador: marque Admin = 1 em Dim_Usuarios ou informe EMAIL_ADMIN.")
print("Admins: " + ", ".join(admins))
envios = []


def assunto(df):
    vencidas = int((df["Dias"] < 0).sum())
    if vencidas:
        return f"⚠ {vencidas} nota(s) vencida(s) — alerta de {hoje:%d/%m/%Y}"
    return f"Notas a vencer — alerta de {hoje:%d/%m/%Y}"


for email in sorted(abertas["Responsavel"].dropna().unique()):
    if MODO_ADMIN == "consolidado" and email in admins:
        continue  # o admin já recebe o consolidado
    df = abertas[abertas["Responsavel"] == email]
    nome = ou(*df["Nome_Responsavel"])
    envios.append({
        "para": email,
        "cc": ";".join(a for a in admins if a != email) if MODO_ADMIN == "copia" else "",
        "assunto": assunto(df),
        "corpo": email_alerta(nome, df, visao_geral=False),
    })

if MODO_ADMIN == "consolidado" and len(abertas):
    envios.append({"para": ";".join(admins), "cc": "", "assunto": assunto(abertas) + " (geral)",
                   "corpo": email_alerta("", abertas, visao_geral=True)})
elif MODO_ADMIN == "copia" and abertas["Responsavel"].isna().any():
    df = abertas[abertas["Responsavel"].isna()]
    envios.append({"para": ";".join(admins), "cc": "", "assunto": assunto(df) + " (sem responsável)",
                   "corpo": email_alerta("", df, visao_geral=True)})

print(f"{len(envios)} e-mail(s): " + ", ".join(e["para"] for e in envios))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# modo teste e dry run
if EMAIL_TESTE.strip():
    for e in envios:
        aviso = (
            '<table width="640" cellpadding="0" cellspacing="0" style="margin-bottom:12px;"><tr>'
            '<td style="background:#FFF8EC;border:1px solid #E8C887;border-radius:8px;padding:12px 16px;'
            'font-family:Segoe UI,Arial,sans-serif;font-size:12px;line-height:18px;color:#6B4B00;">'
            f'<b>ENVIO DE TESTE</b><br>Na produção iria para: <b>{E(e["para"])}</b><br>'
            f'Com cópia para: {E(e["cc"]) or "(ninguém)"}</td></tr></table>')
        e["corpo"] = e["corpo"].replace('<td align="center">', '<td align="center">' + aviso, 1)
        e["assunto"] = "[TESTE] " + e["assunto"]
        e["para"], e["cc"] = EMAIL_TESTE.strip(), ""
    print(f"Modo teste: tudo vai para {EMAIL_TESTE.strip()}")

if DRY_RUN:
    for e in envios:
        print(f"  DRY RUN -> {e['para']} | cc: {e['cc'] or '-'} | {e['assunto']}")
    envios = [] 

# Devolve a lista para o pipeline: @json(activity('<atividade do notebook>').output.result.exitValue)
notebookutils.notebook.exit(json.dumps(envios, ensure_ascii=False))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
