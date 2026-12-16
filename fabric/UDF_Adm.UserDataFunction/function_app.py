import fabric.functions as fn
import pyodbc

udf = fn.UserDataFunctions()


# Auxiliares

def _usuario_existe(cur, email: str) -> bool:
    cur.execute("SELECT 1 FROM [dbo].[Dim_Usuarios] WHERE [Email_Usuario] = ?", (email,))
    return cur.fetchone() is not None


def _solicitante(ctx: fn.UserDataFunctionContext) -> str:
    return ctx.executing_user['PreferredUsername']


def _exigir_admin(cur, ctx: fn.UserDataFunctionContext, acao: str = "gerenciar usuários") -> str:
    """Barra quem não é administrador e registra na sessão o e-mail de quem chamou."""
    email = _solicitante(ctx)
    cur.execute(
        "SELECT 1 FROM [dbo].[Dim_Usuarios] WHERE [Email_Usuario] = ? AND [Admin] = 1",
        (email,)
    )
    if cur.fetchone() is None:
        raise fn.UserThrownError(
            f"Apenas administradores podem {acao}.",
            {"solicitante": email}
        )
    cur.execute("EXEC sp_set_session_context @key = N'Usuario', @value = ?", (email,))
    return email


# Adicionar

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def inserir_usuario(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    emailUsuario: str,
    nomeCompleto: str
) -> str:

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        _exigir_admin(cur, ctx)

        if _usuario_existe(cur, emailUsuario):
            raise fn.UserThrownError(
                "Já existe um usuário cadastrado com esse e-mail.",
                {"email": emailUsuario}
            )

        cur.execute(
            "INSERT INTO [dbo].[Dim_Usuarios] ([Email_Usuario], [Nome_Completo]) VALUES (?, ?)",
            (emailUsuario, nomeCompleto)
        )
        conn.commit()
    except pyodbc.Error as e:
        conn.rollback()
        raise fn.UserThrownError(
            "Não foi possível cadastrar o usuário.",
            {"detalhe": str(e)}
        )
    finally:
        cur.close()
        conn.close()

    return f"Usuário {emailUsuario} cadastrado com sucesso."


#  Alterar

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def alterar_usuario(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    emailUsuario: str,
    novoNome: str = "",
    novoEmail: str = ""
) -> str:

    novoNome = (novoNome or "").strip()
    novoEmail = (novoEmail or "").strip()

    if not novoNome and not novoEmail:
        raise fn.UserThrownError("Informe o novo nome e/ou o novo e-mail.")

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        _exigir_admin(cur, ctx)

        if not _usuario_existe(cur, emailUsuario):
            raise fn.UserThrownError(
                "Usuário não encontrado.",
                {"email": emailUsuario}
            )

        if novoNome:
            cur.execute(
                "UPDATE [dbo].[Dim_Usuarios] SET [Nome_Completo] = ? WHERE [Email_Usuario] = ?",
                (novoNome, emailUsuario)
            )

        if novoEmail and novoEmail.lower() != emailUsuario.lower():
            if _usuario_existe(cur, novoEmail):
                raise fn.UserThrownError(
                    "Já existe um usuário cadastrado com o novo e-mail.",
                    {"novoEmail": novoEmail}
                )

            # as notas apontam para ID_Usuario, então só a linha do usuário muda
            cur.execute(
                "UPDATE [dbo].[Dim_Usuarios] SET [Email_Usuario] = ? WHERE [Email_Usuario] = ?",
                (novoEmail, emailUsuario)
            )

        conn.commit()
    except fn.UserThrownError:
        conn.rollback()
        raise
    except pyodbc.Error as e:
        conn.rollback()
        raise fn.UserThrownError(
            "Não foi possível alterar o usuário.",
            {"detalhe": str(e)}
        )
    finally:
        cur.close()
        conn.close()

    return f"Usuário {novoEmail or emailUsuario} alterado com sucesso."


#  Excluir

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def excluir_usuario(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    emailUsuario: str
) -> str:

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        emailSolicitante = _exigir_admin(cur, ctx)

        # impedir autoexclusão
        if emailUsuario.lower() == emailSolicitante.lower():
            raise fn.UserThrownError(
                "Você não pode excluir a própria conta.",
                {"solicitante": emailSolicitante}
            )

        cur.execute("DELETE FROM [dbo].[Dim_Usuarios] WHERE [Email_Usuario] = ?", (emailUsuario,))
        if cur.rowcount == 0:
            raise fn.UserThrownError(
                "Usuário não encontrado.",
                {"email": emailUsuario}
            )

        conn.commit()
    except pyodbc.IntegrityError as e:
        conn.rollback()
        if "FK_Fato_Usuario" in str(e):
            # RN08: toda nota tem um responsável, então quem tem notas não pode sumir do cadastro
            raise fn.UserThrownError(
                "Este usuário é responsável por notas e não pode ser excluído. "
                "Transfira as notas ou mantenha o cadastro.",
                {"email": emailUsuario}
            )
        raise fn.UserThrownError(
            "Não foi possível excluir o usuário.",
            {"detalhe": str(e)}
        )
    except pyodbc.Error as e:
        conn.rollback()
        raise fn.UserThrownError(
            "Não foi possível excluir o usuário.",
            {"detalhe": str(e)}
        )
    finally:
        cur.close()
        conn.close()

    return f"Usuário {emailUsuario} excluído com sucesso."


# Tornar / deixar de ser administrador

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def alternar_admin(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    emailUsuario: str
) -> str:

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        emailSolicitante = _exigir_admin(cur, ctx)

        cur.execute("SELECT [Admin] FROM [dbo].[Dim_Usuarios] WHERE [Email_Usuario] = ?", (emailUsuario,))
        linha = cur.fetchone()
        if linha is None:
            raise fn.UserThrownError(
                "Usuário não encontrado.",
                {"email": emailUsuario}
            )

        novo = 0 if linha[0] else 1

        # quem remove o próprio perfil perderia o acesso a esta tela
        if novo == 0 and emailUsuario.lower() == emailSolicitante.lower():
            raise fn.UserThrownError(
                "Você não pode remover o seu próprio perfil de administrador.",
                {"solicitante": emailSolicitante}
            )

        cur.execute(
            "UPDATE [dbo].[Dim_Usuarios] SET [Admin] = ? WHERE [Email_Usuario] = ?",
            (novo, emailUsuario)
        )
        conn.commit()
    except pyodbc.Error as e:
        conn.rollback()
        raise fn.UserThrownError(
            "Não foi possível alterar o perfil do usuário.",
            {"detalhe": str(e)}
        )
    finally:
        cur.close()
        conn.close()

    if novo:
        return f"{emailUsuario} agora é administrador."
    return f"{emailUsuario} deixou de ser administrador."


# Categorias de serviço

@udf.connection(argName="sqlDB", alias="NotasFiscais")
@udf.context(argName="ctx")
@udf.function()
def inserir_categoria(
    sqlDB: fn.FabricSqlConnection,
    ctx: fn.UserDataFunctionContext,
    descricaoCategoria: str
) -> str:

    descricao = " ".join((descricaoCategoria or "").split())
    if not descricao:
        raise fn.UserThrownError("Informe o nome da categoria.")
    if len(descricao) > 100:
        raise fn.UserThrownError(
            "O nome da categoria pode ter no máximo 100 caracteres.",
            {"tamanho": len(descricao)}
        )

    conn = sqlDB.connect()
    cur = conn.cursor()

    try:
        _exigir_admin(cur, ctx, "adicionar categorias")

        cur.execute(
            "SELECT [Descricao_Categoria] FROM [dbo].[Dim_Categoria_Servico] "
            "WHERE UPPER(LTRIM(RTRIM([Descricao_Categoria]))) = UPPER(?)",
            (descricao,)
        )
        existente = cur.fetchone()
        if existente is not None:
            raise fn.UserThrownError(
                f"Já existe a categoria \"{existente[0]}\".",
                {"categoria": descricao}
            )

        cur.execute(
            "INSERT INTO [dbo].[Dim_Categoria_Servico] ([Descricao_Categoria]) VALUES (?)",
            (descricao,)
        )
        conn.commit()
    except pyodbc.Error as e:
        conn.rollback()
        raise fn.UserThrownError(
            "Não foi possível cadastrar a categoria.",
            {"detalhe": str(e)}
        )
    finally:
        cur.close()
        conn.close()

    return f"Categoria \"{descricao}\" cadastrada com sucesso."
