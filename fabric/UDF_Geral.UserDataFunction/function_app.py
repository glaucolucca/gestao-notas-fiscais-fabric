from decimal import Decimal, InvalidOperation

import fabric.functions as fn
import pyodbc

udf = fn.UserDataFunctions()


def _definir_usuario(cur, email: str) -> None:
    """Informa ao banco quem está gravando; os gatilhos de auditoria leem esse valor."""
    cur.execute("EXEC sp_set_session_context @key = N'Usuario', @value = ?", (email,))


# Auxiliar

def _inserir_fornecedor(sqlDB: fn.FabricSqlConnection, ctx: fn.UserDataFunctionContext, colunas: dict) -> str:
    colunas["Usuario_Responsavel"] = ctx.executing_user['PreferredUsername']

    nomes = ", ".join(f"[{c}]" for c in colunas)
    marcadores = ", ".join("?" for _ in colunas)
    insert_sql = f"INSERT INTO [dbo].[Dim_Fornecedores] ({nomes}) VALUES ({marcadores})"

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        _definir_usuario(cur, colunas["Usuario_Responsavel"])
        cur.execute(insert_sql, tuple(colunas.values()))
        conn.commit()
    except pyodbc.IntegrityError as e:
        conn.rollback()
        mensagemErro = str(e)
        if "UQ_Fornecedores_CNPJ" in mensagemErro:
            raise fn.UserThrownError(
                "Já existe um fornecedor cadastrado com esse CNPJ.",
                {"cnpj": colunas["CNPJ"]}
            )
        elif "UQ_Fornecedores_RazaoSocial" in mensagemErro:
            raise fn.UserThrownError(
                "Já existe um fornecedor cadastrado com essa Razão Social.",
                {"razaoSocial": colunas["Razao_Social"]}
            )
        elif "FK_Fornecedor_Categoria" in mensagemErro or "FK_Fornecedores_CategoriaServico" in mensagemErro:
            raise fn.UserThrownError(
                "Categoria de serviço inválida.",
                {"skCategoriaServico": colunas["SK_Categoria_Servico"]}
            )
        else:
            raise fn.UserThrownError(
                "Não foi possível cadastrar o fornecedor.",
                {"detalhe": mensagemErro}
            )
    finally:
        cur.close()
        conn.close()

    return f"Fornecedor {colunas['Razao_Social']} cadastrado com sucesso."


# Cadastro 

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def write_fornecedor(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    cnpj: str,
    razaoSocial: str,
    nomeFantasia: str = "",
    skCategoriaServico: int = 0,
    nomeContato: str = "",
    emailContato: str = "",
    telefoneContato: str = ""
) -> str:
    colunas = {
        "CNPJ": cnpj,
        "Razao_Social": razaoSocial,
        "Nome_Fantasia": nomeFantasia,
        "SK_Categoria_Servico": skCategoriaServico
    }
    if nomeContato:
        colunas["Nome_Contato"] = nomeContato
    if emailContato:
        colunas["Email_Contato"] = emailContato
    if telefoneContato:
        colunas["Telefone_Contato"] = telefoneContato
    if (emailContato or telefoneContato) and not nomeContato:
        raise fn.UserThrownError("Informe o nome do contato junto com o e-mail ou telefone.")

    return _inserir_fornecedor(sqlDB, ctx, colunas)


# Auxiliar

def _atualizar_fornecedor(sqlDB: fn.FabricSqlConnection, ctx: fn.UserDataFunctionContext, skFornecedor: int, colunas: dict) -> None:
    if not colunas:
        raise fn.UserThrownError("Informe ao menos um campo para alterar.")

    colunas["Usuario_Responsavel"] = ctx.executing_user['PreferredUsername']
    sets = ", ".join(f"[{c}] = ?" for c in colunas)

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        _definir_usuario(cur, colunas["Usuario_Responsavel"])
        cur.execute(
            f"""
            UPDATE [dbo].[Dim_Fornecedores]
            SET {sets}, [Data_Ultima_Atualizacao] = GETDATE()
            WHERE [ID_Fornecedor] = ?
            """,
            tuple(colunas.values()) + (skFornecedor,)
        )
        if cur.rowcount == 0:
            raise fn.UserThrownError("Fornecedor não encontrado.", {"skFornecedor": skFornecedor})
        conn.commit()
    except pyodbc.IntegrityError as e:
        conn.rollback()
        mensagemErro = str(e)
        if "UQ_Fornecedores_CNPJ" in mensagemErro:
            raise fn.UserThrownError(
                "Já existe um fornecedor cadastrado com esse CNPJ.",
                {"cnpj": colunas.get("CNPJ")}
            )
        elif "UQ_Fornecedores_RazaoSocial" in mensagemErro:
            raise fn.UserThrownError(
                "Já existe um fornecedor cadastrado com essa Razão Social.",
                {"razaoSocial": colunas.get("Razao_Social")}
            )
        elif "FK_Fornecedor_Categoria" in mensagemErro or "FK_Fornecedores_CategoriaServico" in mensagemErro:
            raise fn.UserThrownError(
                "Categoria de serviço inválida.",
                {"skCategoriaServico": colunas.get("SK_Categoria_Servico")}
            )
        else:
            raise fn.UserThrownError(
                "Não foi possível alterar o fornecedor.",
                {"detalhe": mensagemErro}
            )
    finally:
        cur.close()
        conn.close()


# Editar 

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def editar_fornecedor(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    skFornecedor: int,
    cnpj: str = "",
    razaoSocial: str = "",
    nomeFantasia: str = "",
    nomeContato: str = "",
    emailContato: str = "",
    telefoneContato: str = "",
    skCategoriaServico: int = 0
) -> str:
    colunas = {}
    if cnpj:
        colunas["CNPJ"] = cnpj
    if razaoSocial:
        colunas["Razao_Social"] = razaoSocial
    if nomeFantasia:
        colunas["Nome_Fantasia"] = nomeFantasia
    if nomeContato:
        colunas["Nome_Contato"] = nomeContato
    if emailContato:
        colunas["Email_Contato"] = emailContato
    if telefoneContato:
        colunas["Telefone_Contato"] = telefoneContato
    if skCategoriaServico:
        colunas["SK_Categoria_Servico"] = skCategoriaServico

    _atualizar_fornecedor(sqlDB, ctx, skFornecedor, colunas)
    return "Fornecedor atualizado com sucesso."


# Desativar / Reativar (um botão só no relatório)

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def alternar_status_fornecedor(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    skFornecedor: int
) -> str:
    """Desativa o fornecedor ativo ou reativa o inativo (um botão só no relatório)."""
    conn = sqlDB.connect()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT [Ativo], [Razao_Social] FROM [dbo].[Dim_Fornecedores] WHERE [ID_Fornecedor] = ?",
            (skFornecedor,)
        )
        linha = cur.fetchone()
    finally:
        cur.close()
        conn.close()

    if linha is None:
        raise fn.UserThrownError("Fornecedor não encontrado.", {"skFornecedor": skFornecedor})

    # Ativo nulo conta como ativo, como na rotina de recorrência
    ativo = linha[0] is None or bool(linha[0])
    _atualizar_fornecedor(sqlDB, ctx, skFornecedor, {"Ativo": 0 if ativo else 1})
    if ativo:
        return f"{linha[1]} foi desativado. O histórico de notas foi mantido."
    return f"{linha[1]} foi reativado e volta a aparecer no lançamento de notas."


#  NOTAS FISCAIS 

#  Auxiliares

def _converter_valor(texto: str, nomeCampo: str) -> Decimal:
    """Converte "1.234,56" em Decimal, sem passar por ponto flutuante (o banco guarda DECIMAL(18,2))."""
    limpo = texto.strip().replace("R$", "").replace(" ", "")
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    try:
        valor = Decimal(limpo)
        if not valor.is_finite():
            raise InvalidOperation
        return valor.quantize(Decimal("0.01"))
    except InvalidOperation:
        raise fn.UserThrownError(
            f"Valor inválido em {nomeCampo}. Use o formato 1.234,56.",
            {nomeCampo: texto}
        )


# Únicos nomes de parâmetro aceitos no comando; os valores seguem sempre separados
PARAMETROS_INSERT_NOTA = frozenset({
    "Num_Nota", "SK_Fornecedor", "Valor_Total", "SK_Data_Emissao", "SK_Data_Vencimento",
    "SK_Recorrencia", "SK_Data_Pagamento", "Valor_Pago", "SK_Forma_Pagamento", "Observacao",
    "EmailUsuario", "NomeUsuario",
})


def _inserir_nota(sqlDB: fn.FabricSqlConnection, ctx: fn.UserDataFunctionContext, parametros: dict) -> str:
    parametros["EmailUsuario"] = ctx.executing_user['PreferredUsername']
    parametros["NomeUsuario"] = ctx.executing_user.get('Name', '')

    # defesa extra: um nome fora da lista nunca chega a ser interpolado no comando SQL
    desconhecidos = set(parametros) - PARAMETROS_INSERT_NOTA
    if desconhecidos:
        raise fn.UserThrownError(
            "Parâmetro não permitido no lançamento da nota.",
            {"parametros": sorted(desconhecidos)}
        )

    atribuicoes = ", ".join(f"@{p} = ?" for p in parametros)
    exec_sql = f"EXEC [dbo].[stp_InsertFatoNotasFiscais] {atribuicoes}"

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        cur.execute(exec_sql, tuple(parametros.values()))
        conn.commit()
    except pyodbc.IntegrityError as e:
        conn.rollback()
        mensagemErro = str(e)
        if "UQ_Nota_Fornecedor" in mensagemErro:
            raise fn.UserThrownError(
                "Já existe uma nota com esse número para esse fornecedor.",
                {"numNota": parametros["Num_Nota"], "skFornecedor": parametros["SK_Fornecedor"]}
            )
        elif "FK_Fato_Fornecedor" in mensagemErro:
            raise fn.UserThrownError(
                "Fornecedor inválido.",
                {"skFornecedor": parametros["SK_Fornecedor"]}
            )
        elif "CK_Fato_ValorPago" in mensagemErro:
            raise fn.UserThrownError("O valor pago não pode ser negativo nem maior que o valor total da nota.")
        elif "CK_Fato_ValorTotal" in mensagemErro:
            raise fn.UserThrownError("O valor total da nota precisa ser maior que zero.")
        elif "CK_Fato_Pagamento" in mensagemErro:
            raise fn.UserThrownError("Informe a data e o valor do pagamento juntos.")
        elif "CK_Fato_Datas" in mensagemErro:
            raise fn.UserThrownError("O vencimento e o pagamento não podem ser anteriores à emissão.")
        elif "FK_Fato_Data" in mensagemErro:
            raise fn.UserThrownError(
                "Data inválida (não encontrada no calendário).",
                {"detalhe": mensagemErro}
            )
        elif "FK_Fato_FormaPagamento" in mensagemErro:
            raise fn.UserThrownError(
                "Forma de pagamento inválida.",
                {"skFormaPagamento": parametros.get("SK_Forma_Pagamento")}
            )
        elif "FK_Fato_Recorrencia" in mensagemErro:
            raise fn.UserThrownError(
                "Recorrência inválida.",
                {"skRecorrencia": parametros.get("SK_Recorrencia")}
            )
        else:
            raise fn.UserThrownError(
                "Não foi possível lançar a nota.",
                {"detalhe": mensagemErro}
            )
    finally:
        cur.close()
        conn.close()

    return f"Nota {parametros['Num_Nota']} lançada com sucesso."


# Nota pendente

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def write_nota_pendente(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    numNota: str,
    skFornecedor: int,
    valorTotal: str,
    skDataEmissao: int,
    skDataVencimento: int,
    skRecorrencia: int,
    observacao: str = ""
) -> str:
    return _inserir_nota(sqlDB, ctx, {
        "Num_Nota": numNota,
        "SK_Fornecedor": skFornecedor,
        "Valor_Total": _converter_valor(valorTotal, "valorTotal"),
        "SK_Data_Emissao": skDataEmissao,
        "SK_Data_Vencimento": skDataVencimento,
        "SK_Recorrencia": skRecorrencia,
        "Observacao": observacao
    })


# Nota já paga

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def write_nota_paga(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    numNota: str,
    skFornecedor: int,
    valorTotal: str,
    skDataEmissao: int,
    skDataVencimento: int,
    skDataPagamento: int,
    valorPago: str,
    skFormaPagamento: int,
    skRecorrencia: int,
    observacao: str = ""
) -> str:
    return _inserir_nota(sqlDB, ctx, {
        "Num_Nota": numNota,
        "SK_Fornecedor": skFornecedor,
        "Valor_Total": _converter_valor(valorTotal, "valorTotal"),
        "SK_Data_Emissao": skDataEmissao,
        "SK_Data_Vencimento": skDataVencimento,
        "SK_Data_Pagamento": skDataPagamento,
        "Valor_Pago": _converter_valor(valorPago, "valorPago"),
        "SK_Forma_Pagamento": skFormaPagamento,
        "SK_Recorrencia": skRecorrencia,
        "Observacao": observacao
    })


#  Auxiliar

def _rotulo_nota(numNota) -> str:
    return f"Nota {numNota}" if numNota else "Nota sem número"


def _atualizar_nota(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    idNota: str,
    colunas: dict,
    bloquear_se_paga: bool = False
) -> str:
    """Altera a nota pelo ID, já que as cópias da recorrência ainda não têm número."""
    if not colunas:
        raise fn.UserThrownError("Informe ao menos um campo para alterar.")

    solicitante = ctx.executing_user['PreferredUsername']
    sets = ", ".join(f"[{c}] = ?" for c in colunas)

    conn = sqlDB.connect()
    cur = conn.cursor()
    rotulo = _rotulo_nota(colunas.get("Num_Nota"))

    try:
        cur.execute(
            "SELECT f.[Cancelada], f.[SK_Data_Pagamento], u.[Email_Usuario], f.[Num_Nota] "
            "FROM [dbo].[Fato_NotasFiscais] AS f "
            "INNER JOIN [dbo].[Dim_Usuarios] AS u ON u.[ID_Usuario] = f.[SK_Usuario] "
            "WHERE f.[ID_Nota] = ?",
            (idNota,)
        )
        linha = cur.fetchone()
        if linha is None:
            raise fn.UserThrownError("Nota não encontrada.", {"idNota": idNota})
        rotulo = _rotulo_nota(colunas.get("Num_Nota") or linha[3])
        if (linha[2] or "").lower() != solicitante.lower():
            cur.execute(
                "SELECT 1 FROM [dbo].[Dim_Usuarios] WHERE [Email_Usuario] = ? AND [Admin] = 1",
                (solicitante,)
            )
            if cur.fetchone() is None:
                raise fn.UserThrownError(
                    "Esta nota é de outro responsável. Só ele ou um administrador pode alterá-la.",
                    {"nota": rotulo}
                )
        if linha[0]:
            raise fn.UserThrownError("Esta nota está cancelada e não pode ser alterada.", {"nota": rotulo})
        if bloquear_se_paga and linha[1] is not None:
            raise fn.UserThrownError("Esta nota já está paga e não pode ser alterada por aqui.", {"nota": rotulo})

        _definir_usuario(cur, solicitante)
        cur.execute(
            f"""
            UPDATE [dbo].[Fato_NotasFiscais]
            SET {sets}, [Data_Ultima_Atualizacao] = GETDATE()
            WHERE [ID_Nota] = ?
            """,
            tuple(colunas.values()) + (idNota,)
        )
        conn.commit()
    except pyodbc.IntegrityError as e:
        conn.rollback()
        mensagemErro = str(e)
        if "UQ_Nota_Fornecedor" in mensagemErro:
            raise fn.UserThrownError(
                "Já existe uma nota com esse número para esse fornecedor.",
                {"numNota": colunas.get("Num_Nota")}
            )
        elif "CK_Fato_Cancelamento" in mensagemErro:
            raise fn.UserThrownError("Informe o motivo do cancelamento.")
        elif "CK_Fato_ValorPago" in mensagemErro:
            raise fn.UserThrownError("O valor pago não pode ser negativo nem maior que o valor total da nota.")
        elif "CK_Fato_ValorTotal" in mensagemErro:
            raise fn.UserThrownError("O valor total da nota precisa ser maior que zero.")
        elif "CK_Fato_Pagamento" in mensagemErro:
            raise fn.UserThrownError("Informe a data e o valor do pagamento juntos.")
        elif "CK_Fato_Datas" in mensagemErro:
            raise fn.UserThrownError("O vencimento e o pagamento não podem ser anteriores à emissão.")
        elif "FK_Fato_Data" in mensagemErro:
            raise fn.UserThrownError(
                "Data inválida (não encontrada no calendário).",
                {"detalhe": mensagemErro}
            )
        elif "FK_Fato_FormaPagamento" in mensagemErro:
            raise fn.UserThrownError(
                "Forma de pagamento inválida.",
                {"skFormaPagamento": colunas.get("SK_Forma_Pagamento")}
            )
        elif "FK_Fato_Recorrencia" in mensagemErro:
            raise fn.UserThrownError(
                "Recorrência inválida.",
                {"skRecorrencia": colunas.get("SK_Recorrencia")}
            )
        else:
            raise fn.UserThrownError(
                "Não foi possível alterar a nota.",
                {"detalhe": mensagemErro}
            )
    except pyodbc.Error as e:
        conn.rollback()
        if "RN05" in str(e):
            # o banco também bloqueia (trg_Bloqueio_Nota_Fechada), caso a nota tenha sido paga entre a leitura e a gravação
            raise fn.UserThrownError("Esta nota já está paga ou cancelada e não pode ser alterada.", {"nota": rotulo})
        raise fn.UserThrownError("Não foi possível alterar a nota.", {"detalhe": str(e)})
    finally:
        cur.close()
        conn.close()

    return rotulo


# Registrar pagamento de uma nota pendente

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def registrar_pagamento_nota(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    idNota: str,
    skDataPagamento: int,
    valorPago: str,
    skFormaPagamento: int
) -> str:
    rotulo = _atualizar_nota(sqlDB, ctx, idNota, {
        "SK_Data_Pagamento": skDataPagamento,
        "Valor_Pago": _converter_valor(valorPago, "valorPago"),
        "SK_Forma_Pagamento": skFormaPagamento
    }, bloquear_se_paga=True)
    return f"Pagamento registrado: {rotulo}."


# Editar dados de uma nota ainda não paga

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def editar_nota(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    idNota: str,
    numNota: str = "",
    valorTotal: str = "",
    skDataVencimento: int = 0,
    skRecorrencia: int = 0,
    observacao: str = ""
) -> str:
    colunas = {}
    if numNota and numNota.strip():
        # informar o número da nota real (cópias da recorrência nascem sem número)
        colunas["Num_Nota"] = numNota.strip()
    if valorTotal:
        colunas["Valor_Total"] = _converter_valor(valorTotal, "valorTotal")
    if skDataVencimento:
        colunas["SK_Data_Vencimento"] = skDataVencimento
    if skRecorrencia:
        colunas["SK_Recorrencia"] = skRecorrencia
    if observacao:
        colunas["Observacao"] = observacao

    rotulo = _atualizar_nota(sqlDB, ctx, idNota, colunas, bloquear_se_paga=True)
    return f"{rotulo} atualizada com sucesso."


# Cancelar uma nota lançada por engano

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def cancelar_nota(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    idNota: str,
    motivo: str
) -> str:
    # RN04: o banco também recusa (CK_Fato_Cancelamento); aqui a mensagem sai antes de abrir conexão
    motivo = " ".join((motivo or "").split())
    if not motivo:
        raise fn.UserThrownError("Informe o motivo do cancelamento.")
    rotulo = _atualizar_nota(sqlDB, ctx, idNota, {
        "Cancelada": 1,
        "Motivo_Cancelamento": motivo[:255]
    }, bloquear_se_paga=True)
    return f"{rotulo} cancelada."


# Encerrar ou reativar a recorrência de uma série sem cancelar a nota original

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def alternar_recorrencia(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    idNota: str
) -> str:
    """Encerra a série ativa ou reativa a encerrada, sem recuperar o período parado."""
    solicitante = ctx.executing_user['PreferredUsername']
    hoje_sql = "CAST(SYSDATETIMEOFFSET() AT TIME ZONE 'E. South America Standard Time' AS DATE)"

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        cur.execute(
            "SELECT o.[ID_Nota], o.[Num_Nota], o.[Cancelada], o.[Fim_Recorrencia], u.[Email_Usuario], r.[Unidade] "
            "FROM [dbo].[Fato_NotasFiscais] AS n "
            "INNER JOIN [dbo].[Fato_NotasFiscais] AS o ON o.[ID_Nota] = COALESCE(n.[ID_Nota_Origem], n.[ID_Nota]) "
            "INNER JOIN [dbo].[Dim_Usuarios] AS u ON u.[ID_Usuario] = o.[SK_Usuario] "
            "INNER JOIN [dbo].[Dim_Recorrencia] AS r ON r.[ID_Recorrencia] = o.[SK_Recorrencia] "
            "WHERE n.[ID_Nota] = ?",
            (idNota,)
        )
        linha = cur.fetchone()
        if linha is None:
            raise fn.UserThrownError("Nota não encontrada.", {"idNota": idNota})
        idOrigem, numOrigem, cancelada, fim, responsavel, unidade = linha
        rotulo = _rotulo_nota(numOrigem)

        if (responsavel or "").lower() != solicitante.lower():
            cur.execute(
                "SELECT 1 FROM [dbo].[Dim_Usuarios] WHERE [Email_Usuario] = ? AND [Admin] = 1",
                (solicitante,)
            )
            if cur.fetchone() is None:
                raise fn.UserThrownError(
                    "Esta série é de outro responsável. Só ele ou um administrador pode alterá-la.",
                    {"nota": rotulo}
                )
        if unidade is None:
            raise fn.UserThrownError("Esta nota não é recorrente.", {"nota": rotulo})
        if cancelada:
            raise fn.UserThrownError("A nota original está cancelada e não gera mais cópias.", {"nota": rotulo})

        _definir_usuario(cur, solicitante)
        if fim is None:
            cur.execute(
                f"UPDATE [dbo].[Fato_NotasFiscais] SET [Fim_Recorrencia] = {hoje_sql}, "
                "[Data_Ultima_Atualizacao] = GETDATE() WHERE [ID_Nota] = ?",
                (idOrigem,)
            )
        else:
            cur.execute(
                f"UPDATE [dbo].[Fato_NotasFiscais] SET [Fim_Recorrencia] = NULL, [Reinicio_Recorrencia] = {hoje_sql}, "
                "[Data_Ultima_Atualizacao] = GETDATE() WHERE [ID_Nota] = ?",
                (idOrigem,)
            )
        conn.commit()
    except pyodbc.Error as e:
        conn.rollback()
        raise fn.UserThrownError(
            "Não foi possível alterar a recorrência.",
            {"detalhe": str(e)}
        )
    finally:
        cur.close()
        conn.close()

    if fim is None:
        return f"Recorrência encerrada ({rotulo}). As cópias já geradas foram mantidas."
    return f"Recorrência reativada ({rotulo}). As próximas cópias serão geradas a partir de hoje."
