CREATE TABLE [dbo].[Dim_Fornecedores] (
    [ID_Fornecedor]           INT           IDENTITY (1, 1) NOT NULL,
    [CNPJ]                    VARCHAR (18)  NOT NULL,
    [Razao_Social]            VARCHAR (255) NOT NULL,
    [Nome_Fantasia]           VARCHAR (255) NULL,
    [Nome_Contato]            VARCHAR (100) NULL,
    [Email_Contato]           VARCHAR (255) NULL,
    [Telefone_Contato]        VARCHAR (20)  NULL,
    [Ativo]                   BIT           DEFAULT ((1)) NULL,
    [Data_Criacao]            DATETIME      DEFAULT (getdate()) NULL,
    [Data_Ultima_Atualizacao] DATETIME      DEFAULT (getdate()) NULL,
    [Usuario_Responsavel]     VARCHAR (255) NULL,
    [SK_Categoria_Servico]    INT           NULL,
    PRIMARY KEY CLUSTERED ([ID_Fornecedor] ASC),
    CONSTRAINT [FK_Fornecedores_CategoriaServico] FOREIGN KEY ([SK_Categoria_Servico]) REFERENCES [dbo].[Dim_Categoria_Servico] ([ID_Categoria_Servico]),
    UNIQUE NONCLUSTERED ([CNPJ] ASC),
    UNIQUE NONCLUSTERED ([Razao_Social] ASC)
);


GO

-- Grava em Log_Auditoria cada coluna que mudou no cadastro de fornecedores.
CREATE TRIGGER [dbo].[trg_Auditoria_Dim_Fornecedores]
ON [dbo].[Dim_Fornecedores]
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
        'Dim_Fornecedores',
        CONVERT(VARCHAR(50), COALESCE(i.[ID_Fornecedor], d.[ID_Fornecedor])),
        @Operacao,
        c.[Coluna],
        c.[Anterior],
        c.[Novo],
        @Usuario
    FROM inserted AS i
    FULL OUTER JOIN deleted AS d ON d.[ID_Fornecedor] = i.[ID_Fornecedor]
    CROSS APPLY (VALUES
        ('CNPJ',                 CONVERT(NVARCHAR(4000), d.[CNPJ]),                 CONVERT(NVARCHAR(4000), i.[CNPJ])),
        ('Razao_Social',         CONVERT(NVARCHAR(4000), d.[Razao_Social]),         CONVERT(NVARCHAR(4000), i.[Razao_Social])),
        ('Nome_Fantasia',        CONVERT(NVARCHAR(4000), d.[Nome_Fantasia]),        CONVERT(NVARCHAR(4000), i.[Nome_Fantasia])),
        ('Nome_Contato',         CONVERT(NVARCHAR(4000), d.[Nome_Contato]),         CONVERT(NVARCHAR(4000), i.[Nome_Contato])),
        ('Email_Contato',        CONVERT(NVARCHAR(4000), d.[Email_Contato]),        CONVERT(NVARCHAR(4000), i.[Email_Contato])),
        ('Telefone_Contato',     CONVERT(NVARCHAR(4000), d.[Telefone_Contato]),     CONVERT(NVARCHAR(4000), i.[Telefone_Contato])),
        ('Ativo',                CONVERT(NVARCHAR(4000), d.[Ativo]),                CONVERT(NVARCHAR(4000), i.[Ativo])),
        ('SK_Categoria_Servico', CONVERT(NVARCHAR(4000), d.[SK_Categoria_Servico]), CONVERT(NVARCHAR(4000), i.[SK_Categoria_Servico]))
    ) AS c ([Coluna], [Anterior], [Novo])
    WHERE (c.[Anterior] COLLATE Latin1_General_BIN2 <> c.[Novo] COLLATE Latin1_General_BIN2)
       OR (c.[Anterior] IS NULL AND c.[Novo] IS NOT NULL)
       OR (c.[Anterior] IS NOT NULL AND c.[Novo] IS NULL);
END

GO

