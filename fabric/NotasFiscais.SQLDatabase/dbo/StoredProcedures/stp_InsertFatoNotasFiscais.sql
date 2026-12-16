CREATE PROCEDURE [dbo].[stp_InsertFatoNotasFiscais]
    @Num_Nota           VARCHAR(50),
    @SK_Fornecedor      INT,
    @Valor_Total        DECIMAL(18,2),
    @SK_Data_Emissao    INT,
    @SK_Data_Vencimento INT,
    @SK_Recorrencia     INT,
    @SK_Data_Pagamento  INT           = NULL,
    @Valor_Pago         DECIMAL(18,2) = 0,
    @SK_Forma_Pagamento INT           = NULL,
    @Observacao         VARCHAR(MAX)  = NULL,
    @EmailUsuario       VARCHAR(255),
    @NomeUsuario        VARCHAR(255)  = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    -- Quem está gravando, para o gatilho de auditoria
    EXEC sp_set_session_context @key = N'Usuario', @value = @EmailUsuario;

    BEGIN TRANSACTION;

    -- Cadastra quem está lançando em Dim_Usuarios, caso ainda não exista, e devolve o ID
    DECLARE @SK_Usuario INT;
    EXEC [dbo].[stp_GarantirUsuario] @EmailUsuario, @NomeUsuario, @SK_Usuario OUTPUT;

    INSERT INTO [dbo].[Fato_NotasFiscais] (
        [Num_Nota],
        [SK_Fornecedor],
        [Valor_Total],
        [SK_Data_Emissao],
        [SK_Data_Vencimento],
        [SK_Data_Pagamento],
        [Valor_Pago],
        [SK_Forma_Pagamento],
        [SK_Recorrencia],
        [Observacao],
        [SK_Usuario]
    )
    VALUES (
        @Num_Nota,
        @SK_Fornecedor,
        @Valor_Total,
        @SK_Data_Emissao,
        @SK_Data_Vencimento,
        @SK_Data_Pagamento,
        ISNULL(@Valor_Pago, 0),
        @SK_Forma_Pagamento,
        @SK_Recorrencia,
        NULLIF(@Observacao, ''),
        @SK_Usuario
    );

    COMMIT TRANSACTION;
END

GO

