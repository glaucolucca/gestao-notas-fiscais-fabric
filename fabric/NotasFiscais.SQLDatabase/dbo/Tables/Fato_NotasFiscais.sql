CREATE TABLE [dbo].[Fato_NotasFiscais] (
    [ID_Nota]                 UNIQUEIDENTIFIER DEFAULT (newid()) NOT NULL,
    [Num_Nota]                VARCHAR (50)     NULL,
    [Valor_Total]             DECIMAL (18, 2)  NOT NULL,
    [Valor_Pago]              DECIMAL (18, 2)  DEFAULT ((0)) NULL,
    [Observacao]              VARCHAR (MAX)    NULL,
    [SK_Data_Emissao]         INT              NOT NULL,
    [SK_Data_Vencimento]      INT              NOT NULL,
    [SK_Data_Pagamento]       INT              NULL,
    [SK_Fornecedor]           INT              NOT NULL,
    [SK_Recorrencia]          INT              NOT NULL,
    [SK_Forma_Pagamento]      INT              NULL,
    [SK_Usuario]              INT              NOT NULL,
    [Cancelada]               BIT              DEFAULT ((0)) NOT NULL,
    [Motivo_Cancelamento]     VARCHAR (255)    NULL,
    [Fim_Recorrencia]         DATE             NULL,
    [Reinicio_Recorrencia]    DATE             NULL,
    [Data_Criacao]            DATETIME         DEFAULT (getdate()) NOT NULL,
    [Data_Ultima_Atualizacao] DATETIME         DEFAULT (getdate()) NOT NULL,
    [ID_Nota_Origem]          UNIQUEIDENTIFIER NULL,
    PRIMARY KEY CLUSTERED ([ID_Nota] ASC),
    CONSTRAINT [CK_Fato_Cancelamento] CHECK ([Cancelada]=(0) OR len(ltrim(rtrim(isnull([Motivo_Cancelamento],''))))>(0)),
    CONSTRAINT [CK_Fato_ValorTotal] CHECK ([Valor_Total]>(0)),
    CONSTRAINT [CK_Fato_ValorPago] CHECK ([Valor_Pago] IS NULL OR [Valor_Pago]>=(0) AND [Valor_Pago]<=[Valor_Total]),
    CONSTRAINT [CK_Fato_Pagamento] CHECK ([SK_Data_Pagamento] IS NULL AND isnull([Valor_Pago],(0))=(0) OR [SK_Data_Pagamento] IS NOT NULL AND [Valor_Pago]>(0)),
    CONSTRAINT [CK_Fato_Datas] CHECK ([SK_Data_Vencimento]>=[SK_Data_Emissao] AND ([SK_Data_Pagamento] IS NULL OR [SK_Data_Pagamento]>=[SK_Data_Emissao])),
    CONSTRAINT [FK_Fato_DataEmissao] FOREIGN KEY ([SK_Data_Emissao]) REFERENCES [dbo].[Dim_Calendario] ([ID_Calendario]),
    CONSTRAINT [FK_Fato_DataPagamento] FOREIGN KEY ([SK_Data_Pagamento]) REFERENCES [dbo].[Dim_Calendario] ([ID_Calendario]),
    CONSTRAINT [FK_Fato_DataVencimento] FOREIGN KEY ([SK_Data_Vencimento]) REFERENCES [dbo].[Dim_Calendario] ([ID_Calendario]),
    CONSTRAINT [FK_Fato_FormaPagamento] FOREIGN KEY ([SK_Forma_Pagamento]) REFERENCES [dbo].[Dim_Forma_Pagamento] ([ID_Forma_Pagamento]),
    CONSTRAINT [FK_Fato_Fornecedor] FOREIGN KEY ([SK_Fornecedor]) REFERENCES [dbo].[Dim_Fornecedores] ([ID_Fornecedor]),
    CONSTRAINT [FK_Fato_NotaOrigem] FOREIGN KEY ([ID_Nota_Origem]) REFERENCES [dbo].[Fato_NotasFiscais] ([ID_Nota]),
    CONSTRAINT [FK_Fato_Recorrencia] FOREIGN KEY ([SK_Recorrencia]) REFERENCES [dbo].[Dim_Recorrencia] ([ID_Recorrencia]),
    CONSTRAINT [FK_Fato_Usuario] FOREIGN KEY ([SK_Usuario]) REFERENCES [dbo].[Dim_Usuarios] ([ID_Usuario])
);


GO

CREATE UNIQUE NONCLUSTERED INDEX [UQ_Nota_Fornecedor]
    ON [dbo].[Fato_NotasFiscais]([Num_Nota] ASC, [SK_Fornecedor] ASC) WHERE ([Num_Nota] IS NOT NULL AND [Cancelada] = (0));


GO

CREATE UNIQUE NONCLUSTERED INDEX [UX_Fato_Recorrencia_Ocorrencia]
    ON [dbo].[Fato_NotasFiscais]([ID_Nota_Origem] ASC, [SK_Data_Emissao] ASC) WHERE ([ID_Nota_Origem] IS NOT NULL);


GO

-- Grava em Log_Auditoria
CREATE TRIGGER [dbo].[trg_Auditoria_Fato_NotasFiscais]
ON [dbo].[Fato_NotasFiscais]
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @TemInserted BIT = CASE WHEN EXISTS (SELECT 1 FROM inserted) THEN 1 ELSE 0 END;
    DECLARE @TemDeleted  BIT = CASE WHEN EXISTS (SELECT 1 FROM deleted)  THEN 1 ELSE 0 END;
    IF @TemInserted = 0 AND @TemDeleted = 0
        RETURN;

    DECLARE @Operacao CHAR(1) = CASE
        WHEN @TemInserted = 1 AND @TemDeleted = 1 THEN 'U'
        WHEN @TemInserted = 1 THEN 'I'
        ELSE 'D'
    END;
    DECLARE @Usuario VARCHAR(255) = COALESCE(CAST(SESSION_CONTEXT(N'Usuario') AS VARCHAR(255)), ORIGINAL_LOGIN());

    INSERT INTO [dbo].[Log_Auditoria]
        ([Tabela], [ID_Registro], [Operacao], [Coluna], [Valor_Anterior], [Valor_Novo], [Usuario])
    SELECT
        'Fato_NotasFiscais',
        CONVERT(VARCHAR(50), COALESCE(i.[ID_Nota], d.[ID_Nota])),
        @Operacao,
        c.[Coluna],
        c.[Anterior],
        c.[Novo],
        @Usuario
    FROM inserted AS i
    FULL OUTER JOIN deleted AS d ON d.[ID_Nota] = i.[ID_Nota]
    CROSS APPLY (VALUES
        ('Num_Nota',            CONVERT(NVARCHAR(4000), d.[Num_Nota]),            CONVERT(NVARCHAR(4000), i.[Num_Nota])),
        ('Valor_Total',         CONVERT(NVARCHAR(4000), d.[Valor_Total]),         CONVERT(NVARCHAR(4000), i.[Valor_Total])),
        ('Valor_Pago',          CONVERT(NVARCHAR(4000), d.[Valor_Pago]),          CONVERT(NVARCHAR(4000), i.[Valor_Pago])),
        ('Observacao',          CONVERT(NVARCHAR(4000), LEFT(d.[Observacao], 4000)), CONVERT(NVARCHAR(4000), LEFT(i.[Observacao], 4000))),
        ('SK_Data_Emissao',     CONVERT(NVARCHAR(4000), d.[SK_Data_Emissao]),     CONVERT(NVARCHAR(4000), i.[SK_Data_Emissao])),
        ('SK_Data_Vencimento',  CONVERT(NVARCHAR(4000), d.[SK_Data_Vencimento]),  CONVERT(NVARCHAR(4000), i.[SK_Data_Vencimento])),
        ('SK_Data_Pagamento',   CONVERT(NVARCHAR(4000), d.[SK_Data_Pagamento]),   CONVERT(NVARCHAR(4000), i.[SK_Data_Pagamento])),
        ('SK_Fornecedor',       CONVERT(NVARCHAR(4000), d.[SK_Fornecedor]),       CONVERT(NVARCHAR(4000), i.[SK_Fornecedor])),
        ('SK_Recorrencia',      CONVERT(NVARCHAR(4000), d.[SK_Recorrencia]),      CONVERT(NVARCHAR(4000), i.[SK_Recorrencia])),
        ('SK_Forma_Pagamento',  CONVERT(NVARCHAR(4000), d.[SK_Forma_Pagamento]),  CONVERT(NVARCHAR(4000), i.[SK_Forma_Pagamento])),
        ('SK_Usuario',          CONVERT(NVARCHAR(4000), d.[SK_Usuario]),          CONVERT(NVARCHAR(4000), i.[SK_Usuario])),
        ('Cancelada',           CONVERT(NVARCHAR(4000), d.[Cancelada]),           CONVERT(NVARCHAR(4000), i.[Cancelada])),
        ('Motivo_Cancelamento', CONVERT(NVARCHAR(4000), d.[Motivo_Cancelamento]), CONVERT(NVARCHAR(4000), i.[Motivo_Cancelamento])),
        ('Fim_Recorrencia',     CONVERT(NVARCHAR(4000), d.[Fim_Recorrencia], 23), CONVERT(NVARCHAR(4000), i.[Fim_Recorrencia], 23)),
        ('Reinicio_Recorrencia', CONVERT(NVARCHAR(4000), d.[Reinicio_Recorrencia], 23), CONVERT(NVARCHAR(4000), i.[Reinicio_Recorrencia], 23)),
        ('ID_Nota_Origem',      CONVERT(NVARCHAR(4000), d.[ID_Nota_Origem]),      CONVERT(NVARCHAR(4000), i.[ID_Nota_Origem]))
    ) AS c ([Coluna], [Anterior], [Novo])
    -- só o que mudou; o collation binário faz uma troca só de maiúsculas também contar
    WHERE (c.[Anterior] COLLATE Latin1_General_BIN2 <> c.[Novo] COLLATE Latin1_General_BIN2)
       OR (c.[Anterior] IS NULL AND c.[Novo] IS NOT NULL)
       OR (c.[Anterior] IS NOT NULL AND c.[Novo] IS NULL);
END

GO

-- RN05: nota paga ou cancelada não pode ser alterada
CREATE TRIGGER [dbo].[trg_Bloqueio_Nota_Fechada]
ON [dbo].[Fato_NotasFiscais]
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted AS i
        INNER JOIN deleted AS d ON d.[ID_Nota] = i.[ID_Nota]
        WHERE (d.[Cancelada] = 1 OR d.[SK_Data_Pagamento] IS NOT NULL)
          AND EXISTS (
              SELECT d.[Num_Nota], d.[Valor_Total], d.[Valor_Pago],
                     d.[Observacao], d.[SK_Data_Emissao],
                     d.[SK_Data_Vencimento], d.[SK_Data_Pagamento],
                     d.[SK_Fornecedor], d.[SK_Recorrencia],
                     d.[SK_Forma_Pagamento], d.[SK_Usuario], d.[Cancelada],
                     d.[Motivo_Cancelamento], d.[ID_Nota_Origem]
              EXCEPT
              SELECT i.[Num_Nota], i.[Valor_Total], i.[Valor_Pago],
                     i.[Observacao], i.[SK_Data_Emissao],
                     i.[SK_Data_Vencimento], i.[SK_Data_Pagamento],
                     i.[SK_Fornecedor], i.[SK_Recorrencia],
                     i.[SK_Forma_Pagamento], i.[SK_Usuario], i.[Cancelada],
                     i.[Motivo_Cancelamento], i.[ID_Nota_Origem]
          )
    )
        THROW 50005, N'RN05: nota paga ou cancelada não pode ser alterada.', 1;
END

GO
