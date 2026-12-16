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

# # Resumo diário de notas
# Monta um e-mail por responsável com as notas pagas e geradas no dia anterior; quem envia é o pipeline `PL_Envio_Email`.

# PARAMETERS CELL ********************

EMAIL_ADMIN = ""                 # opcional
MODO_ADMIN = "copia"             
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

hoje = dt.datetime.now(FUSO).date()
dia = dt.date.fromisoformat(DATA_REFERENCIA) if DATA_REFERENCIA else hoje - dt.timedelta(days=1)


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

BASE = """
    SELECT
        ISNULL(f.[Num_Nota], 'Sem número') AS [Num_Nota],  -- cópias da recorrência ainda sem a nota real
        forn.[Razao_Social]                 AS [Fornecedor],
        cat.[Descricao_Categoria]           AS [Categoria],
        fp.[Descricao_Forma_Pagamento]      AS [Forma_Pagamento],
        f.[Valor_Total]                     AS [Valor_Total],
        f.[Valor_Pago]                      AS [Valor_Pago],
        ce.[Data]                           AS [Emissao],
        cv.[Data]                           AS [Vencimento],
        cp.[Data]                           AS [Pagamento],
        CAST(CAST(f.[Data_Criacao] AS DATETIMEOFFSET) AT TIME ZONE 'E. South America Standard Time' AS DATE)
                                            AS [Criacao],
        CASE WHEN f.[ID_Nota_Origem] IS NULL THEN 0 ELSE 1 END AS [Automatica],
        LOWER(u.[Email_Usuario])            AS [Responsavel],
        u.[Nome_Completo]                   AS [Nome_Responsavel]
    FROM [dbo].[Fato_NotasFiscais] AS f
    INNER JOIN [dbo].[Dim_Fornecedores] AS forn ON forn.[ID_Fornecedor] = f.[SK_Fornecedor]
    LEFT JOIN [dbo].[Dim_Categoria_Servico] AS cat ON cat.[ID_Categoria_Servico] = forn.[SK_Categoria_Servico]
    LEFT JOIN [dbo].[Dim_Forma_Pagamento] AS fp ON fp.[ID_Forma_Pagamento] = f.[SK_Forma_Pagamento]
    LEFT JOIN [dbo].[Dim_Calendario] AS ce ON ce.[ID_Calendario] = f.[SK_Data_Emissao]
    LEFT JOIN [dbo].[Dim_Calendario] AS cv ON cv.[ID_Calendario] = f.[SK_Data_Vencimento]
    LEFT JOIN [dbo].[Dim_Calendario] AS cp ON cp.[ID_Calendario] = f.[SK_Data_Pagamento]
    INNER JOIN [dbo].[Dim_Usuarios] AS u ON u.[ID_Usuario] = f.[SK_Usuario]
    WHERE f.[Cancelada] = 0
"""

d = dia.isoformat()  
pagas = consultar(f"SELECT * FROM ({BASE}) AS b WHERE b.[Pagamento] = '{d}'")
geradas = consultar(f"SELECT * FROM ({BASE}) AS b WHERE b.[Criacao] = '{d}'")

pagas = pagas.sort_values(["Fornecedor", "Num_Nota"])
geradas = geradas.sort_values(["Vencimento", "Fornecedor"])
print(f"{dia}: {len(pagas)} pagas, {len(geradas)} geradas")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# HTML do e-mail
AZUL, INK, INK2, BORDA, FUNDO = "#0F6CBD", "#262B36", "#5B6270", "#E4E7EC", "#F4F5F8"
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


def tabela(titulo, colunas, linhas, vazio):
    cab = "".join(
        f'<th align="{a}" style="padding:8px 10px;font-size:12px;color:{INK2};font-weight:600;'
        f'border-bottom:1px solid {BORDA};">{E(c)}</th>' for c, a in colunas)
    if linhas:
        corpo = "".join(
            "<tr>" + "".join(
                f'<td align="{a}" style="padding:8px 10px;font-size:13px;color:{INK};border-bottom:1px solid #EEF0F4;'
                f'{"" if c in QUEBRA else "white-space:nowrap;"}">{v}</td>'
                for v, (c, a) in zip(l, colunas)) + "</tr>"
            for l in linhas)
    else:
        corpo = (f'<tr><td colspan="{len(colunas)}" style="padding:14px 10px;font-size:13px;color:{INK2};">'
                 f'{E(vazio)}</td></tr>')
    return f"""
      <tr><td style="padding:22px 24px 4px;font-family:Segoe UI,Arial,sans-serif;">
        <div style="font-size:15px;font-weight:600;color:{INK};margin-bottom:8px;">{E(titulo)}</div>
        <table width="100%" cellpadding="0" cellspacing="0" style="font-family:Segoe UI,Arial,sans-serif;border-collapse:collapse;">
          <tr style="background:{FUNDO};">{cab}</tr>{corpo}
        </table>
      </td></tr>"""


def selo(texto, cor_fundo, cor_texto):
    return (f'<span style="display:inline-block;padding:2px 8px;border-radius:10px;font-size:11px;'
            f'background:{cor_fundo};color:{cor_texto};">{E(texto)}</span>')


def email_resumo(nome, df_pagas, df_geradas, visao_geral):
    linhas_pagas = [
        (E(r.Num_Nota), E(r.Fornecedor), E(ou(r.Forma_Pagamento, "—")), data_br(r.Vencimento), brl(r.Valor_Pago))
        for r in df_pagas.itertuples()]
    linhas_geradas = [
        (E(r.Num_Nota) + (" " + selo("recorrente", "#EBF3FC", AZUL) if r.Automatica else ""),
         E(r.Fornecedor), E(ou(r.Categoria, "—")), data_br(r.Vencimento), brl(r.Valor_Total))
        for r in df_geradas.itertuples()]
    if visao_geral:
        # o admin vê também de quem é cada nota
        linhas_pagas = [l[:2] + (E(ou(r.Nome_Responsavel, r.Responsavel, "—")),) + l[2:]
                        for l, r in zip(linhas_pagas, df_pagas.itertuples())]
        linhas_geradas = [l[:2] + (E(ou(r.Nome_Responsavel, r.Responsavel, "—")),) + l[2:]
                          for l, r in zip(linhas_geradas, df_geradas.itertuples())]

    col_pagas = [("Nota", "left"), ("Fornecedor", "left"), ("Forma", "left"), ("Vencimento", "left"), ("Valor pago", "right")]
    col_geradas = [("Nota", "left"), ("Fornecedor", "left"), ("Categoria", "left"), ("Vencimento", "left"), ("Valor", "right")]
    if visao_geral:
        col_pagas.insert(2, ("Responsável", "left"))
        col_geradas.insert(2, ("Responsável", "left"))

    automaticas = int(df_geradas["Automatica"].sum()) if len(df_geradas) else 0
    saudacao = f"Olá, {E(nome)}!" if nome else "Olá!"
    intro = ("Este é o resumo geral de todas as notas" if visao_geral else "Este é o resumo das suas notas")

    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:{FUNDO};">
<table width="100%" cellpadding="0" cellspacing="0" style="background:{FUNDO};padding:24px 0;">
<tr><td align="center">
  <table width="640" cellpadding="0" cellspacing="0" style="background:#FFFFFF;border-radius:12px;overflow:hidden;border:1px solid {BORDA};">
    <tr><td style="background:{AZUL};padding:22px 24px;font-family:Segoe UI,Arial,sans-serif;">
      <div style="font-size:12px;color:#CFE4FA;letter-spacing:.5px;">RESUMO DIÁRIO</div>
      <div style="font-size:22px;font-weight:600;color:#FFFFFF;margin-top:4px;">Notas fiscais de {dia:%d/%m/%Y}</div>
    </td></tr>
    <tr><td style="padding:20px 24px 4px;font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:{INK};">
      {saudacao}<br>{intro} movimentadas em <b>{dia:%d/%m/%Y}</b>.
    </td></tr>
    <tr><td style="padding:10px 18px 0;">
      <table width="100%" cellpadding="0" cellspacing="0"><tr>
        {kpi("Pagas", brl(df_pagas["Valor_Pago"].sum()), f"{len(df_pagas)} nota(s)", "#1AAB40")}
        {kpi("Geradas", brl(df_geradas["Valor_Total"].sum()), f"{len(df_geradas)} nota(s)", AZUL)}
        {kpi("Por recorrência", str(automaticas), "geradas automaticamente", "#744EC2")}
      </tr></table>
    </td></tr>
    {tabela("Notas pagas", col_pagas, linhas_pagas, "Nenhuma nota paga neste dia.")}
    {tabela("Notas geradas", col_geradas, linhas_geradas, "Nenhuma nota gerada neste dia.")}
    <tr><td style="padding:24px;font-family:Segoe UI,Arial,sans-serif;font-size:11px;color:#9AA1AD;">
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
assunto = f"Resumo de notas — {dia:%d/%m/%Y}"
envios = []

responsaveis = sorted(set(pagas["Responsavel"].dropna()) | set(geradas["Responsavel"].dropna()))
for email in responsaveis:
    if MODO_ADMIN == "consolidado" and email in admins:
        continue  
    p = pagas[pagas["Responsavel"] == email]
    g = geradas[geradas["Responsavel"] == email]
    nome = ou(*pd.concat([p, g])["Nome_Responsavel"])
    envios.append({
        "para": email,
        "cc": ";".join(a for a in admins if a != email) if MODO_ADMIN == "copia" else "",
        "assunto": assunto,
        "corpo": email_resumo(nome, p, g, visao_geral=False),
    })

sem_responsavel = (pagas["Responsavel"].isna().any() or geradas["Responsavel"].isna().any())
tem_movimento = len(pagas) or len(geradas)  # dia sem nota: ninguém recebe e-mail
if MODO_ADMIN == "consolidado":
    if tem_movimento:
        envios.append({"para": ";".join(admins), "cc": "", "assunto": assunto + " (geral)",
                       "corpo": email_resumo("", pagas, geradas, visao_geral=True)})
elif sem_responsavel:
    p, g = pagas[pagas["Responsavel"].isna()], geradas[geradas["Responsavel"].isna()]
    envios.append({"para": ";".join(admins), "cc": "", "assunto": assunto + " (sem responsável)",
                   "corpo": email_resumo("", p, g, visao_geral=True)})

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
