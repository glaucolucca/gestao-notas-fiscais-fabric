CREATE PROCEDURE [dbo].[stp_ReplicarNotasRecorrentes]
    @DataReferencia       DATE = NULL,  -- NULL = hoje no horário de Brasília
    @LimiteRetroativoDias INT  = 31,
    @SomenteSimular       BIT  = 0
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @Hoje DATE = COALESCE(
        @DataReferencia,
        CAST(SYSDATETIMEOFFSET() AT TIME ZONE 'E. South America Standard Time' AS DATE)
    );
    DECLARE @PrimeiraData DATE = DATEADD(DAY, -@LimiteRetroativoDias, @Hoje);
    DECLARE @IdExecucao INT;
    DECLARE @SemCalendario INT = 0;
    DECLARE @Geradas INT = 0;

    -- Identifica a rotina como autora das cópias no gatilho de auditoria
    EXEC sp_set_session_context @key = N'Usuario', @value = N'stp_ReplicarNotasRecorrentes';

    IF @SomenteSimular = 0
    BEGIN
        INSERT INTO [dbo].[Log_Recorrencia] ([Data_Referencia], [Inicio], [Status])
        VALUES (@Hoje, SYSUTCDATETIME(), 'Executando');
        SET @IdExecucao = SCOPE_IDENTITY();
    END

    BEGIN TRY
        BEGIN TRANSACTION;

        -- Uma execução por vez
        DECLARE @Trava INT;
        EXEC @Trava = sp_getapplock
            @Resource    = 'stp_ReplicarNotasRecorrentes',
            @LockMode    = 'Exclusive',
            @LockOwner   = 'Transaction',
            @LockTimeout = 0;

        IF @Trava < 0
        BEGIN
            ROLLBACK TRANSACTION;
            IF @IdExecucao IS NOT NULL
                UPDATE [dbo].[Log_Recorrencia]
                SET [Fim] = SYSUTCDATETIME(), [Status] = 'Ignorada', [Notas_Geradas] = 0,
                    [Mensagem] = N'Outra execução já estava em andamento.'
                WHERE [ID_Execucao] = @IdExecucao;
            RETURN;
        END

        -- 1) Ocorrências que deveriam existir até hoje
        CREATE TABLE #Ocorrencias (
            [ID_Nota_Origem]     UNIQUEIDENTIFIER NOT NULL,
            [Data_Emissao]       DATE             NOT NULL,
            [Data_Vencimento]    DATE             NOT NULL,
            [SK_Data_Emissao]    INT              NULL,
            [SK_Data_Vencimento] INT              NULL
        );

        INSERT INTO #Ocorrencias ([ID_Nota_Origem], [Data_Emissao], [Data_Vencimento])
        SELECT
            o.[ID_Nota],
            oc.[Data_Emissao],
            DATEADD(DAY, DATEDIFF(DAY, ce.[Data], cv.[Data]), oc.[Data_Emissao])
        FROM [dbo].[Fato_NotasFiscais] AS o
        INNER JOIN [dbo].[fn_RegraRecorrencia]() AS r ON r.[ID_Recorrencia] = o.[SK_Recorrencia]
        INNER JOIN [dbo].[Dim_Calendario] AS ce ON ce.[ID_Calendario] = o.[SK_Data_Emissao]
        INNER JOIN [dbo].[Dim_Calendario] AS cv ON cv.[ID_Calendario] = o.[SK_Data_Vencimento]
        INNER JOIN [dbo].[Dim_Fornecedores] AS f ON f.[ID_Fornecedor] = o.[SK_Fornecedor]
        CROSS APPLY (
            SELECT CASE r.[Unidade]
                       WHEN 'DIA' THEN DATEDIFF(DAY, ce.[Data], @Hoje) / r.[Quantidade]
                       ELSE DATEDIFF(MONTH, ce.[Data], @Hoje) / r.[Quantidade]
                   END AS [Ultima]
        ) AS lim
        CROSS APPLY GENERATE_SERIES(1, lim.[Ultima], 1) AS n  -- vazio quando ainda não deu o 1º intervalo
        CROSS APPLY (
            SELECT CASE r.[Unidade]
                       WHEN 'DIA' THEN DATEADD(DAY, n.[value] * r.[Quantidade], ce.[Data])
                       ELSE DATEADD(MONTH, n.[value] * r.[Quantidade], ce.[Data])
                   END AS [Data_Emissao]
        ) AS oc
        WHERE o.[ID_Nota_Origem] IS NULL
          AND o.[Cancelada] = 0
          AND ISNULL(f.[Ativo], 1) = 1
          AND (o.[Fim_Recorrencia] IS NULL OR oc.[Data_Emissao] <= o.[Fim_Recorrencia])
          AND (o.[Reinicio_Recorrencia] IS NULL OR oc.[Data_Emissao] >= o.[Reinicio_Recorrencia])
          AND oc.[Data_Emissao] <= @Hoje
          AND oc.[Data_Emissao] >= @PrimeiraData;

        -- 2) Datas -> chaves do calendário (a FK exige que a data exista lá)
        UPDATE oc
        SET [SK_Data_Emissao] = ce.[ID_Calendario],
            [SK_Data_Vencimento] = cv.[ID_Calendario]
        FROM #Ocorrencias AS oc
        LEFT JOIN [dbo].[Dim_Calendario] AS ce ON ce.[Data] = oc.[Data_Emissao]
        LEFT JOIN [dbo].[Dim_Calendario] AS cv ON cv.[Data] = oc.[Data_Vencimento];

        DELETE FROM #Ocorrencias
        WHERE [SK_Data_Emissao] IS NULL OR [SK_Data_Vencimento] IS NULL;
        SET @SemCalendario = @@ROWCOUNT;

        -- 3) Tira o que já foi gerado antes
        DELETE oc
        FROM #Ocorrencias AS oc
        WHERE EXISTS (
            SELECT 1
            FROM [dbo].[Fato_NotasFiscais] AS x WITH (UPDLOCK, HOLDLOCK)
            WHERE x.[ID_Nota_Origem] = oc.[ID_Nota_Origem]
              AND x.[SK_Data_Emissao] = oc.[SK_Data_Emissao]
        );

        IF @SomenteSimular = 1
        BEGIN
            SELECT
                o.[Num_Nota]           AS [Nota_Origem],
                f.[Razao_Social]       AS [Fornecedor],
                r.[Descricao_Recorrencia] AS [Recorrencia],
                oc.[Data_Emissao],
                oc.[Data_Vencimento],
                o.[Valor_Total]
            FROM #Ocorrencias AS oc
            INNER JOIN [dbo].[Fato_NotasFiscais] AS o ON o.[ID_Nota] = oc.[ID_Nota_Origem]
            INNER JOIN [dbo].[Dim_Fornecedores] AS f ON f.[ID_Fornecedor] = o.[SK_Fornecedor]
            INNER JOIN [dbo].[Dim_Recorrencia] AS r ON r.[ID_Recorrencia] = o.[SK_Recorrencia]
            ORDER BY oc.[Data_Emissao], f.[Razao_Social];

            ROLLBACK TRANSACTION;
            RETURN;
        END

        -- 4) Grava as cópias: mesma nota, nova emissão/vencimento, em aberto
        INSERT INTO [dbo].[Fato_NotasFiscais] (
            [Num_Nota],
            [Valor_Total],
            [Valor_Pago],
            [Observacao],
            [SK_Data_Emissao],
            [SK_Data_Vencimento],
            [SK_Data_Pagamento],
            [SK_Fornecedor],
            [SK_Recorrencia],
            [SK_Forma_Pagamento],
            [Cancelada],
            [SK_Usuario],
            [ID_Nota_Origem]
        )
        SELECT
            -- sem número: a nota real ainda não foi emitida; o usuário informa o número quando ela chegar
            NULL,
            o.[Valor_Total],
            0,
            'Gerada automaticamente pela recorrência da nota ' + ISNULL(o.[Num_Nota], 'sem número')
                + ISNULL(' | ' + o.[Observacao], ''),
            oc.[SK_Data_Emissao],
            oc.[SK_Data_Vencimento],
            NULL,
            o.[SK_Fornecedor],
            o.[SK_Recorrencia],
            o.[SK_Forma_Pagamento],
            0,
            o.[SK_Usuario],
            o.[ID_Nota]
        FROM #Ocorrencias AS oc
        INNER JOIN [dbo].[Fato_NotasFiscais] AS o ON o.[ID_Nota] = oc.[ID_Nota_Origem];

        SET @Geradas = @@ROWCOUNT;

        COMMIT TRANSACTION;

        UPDATE [dbo].[Log_Recorrencia]
        SET [Fim] = SYSUTCDATETIME(),
            [Status] = 'Sucesso',
            [Notas_Geradas] = @Geradas,
            [Ocorrencias_Sem_Calendario] = @SemCalendario,
            [Mensagem] = CASE WHEN @SemCalendario > 0
                              THEN N'Algumas ocorrências foram puladas porque a data não existe em Dim_Calendario.'
                         END
        WHERE [ID_Execucao] = @IdExecucao;

        SELECT @Geradas AS [Notas_Geradas], @SemCalendario AS [Ocorrencias_Sem_Calendario];
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;

        IF @IdExecucao IS NOT NULL
            UPDATE [dbo].[Log_Recorrencia]
            SET [Fim] = SYSUTCDATETIME(), [Status] = 'Erro', [Mensagem] = ERROR_MESSAGE()
            WHERE [ID_Execucao] = @IdExecucao;

        THROW;
    END CATCH
END

GO

