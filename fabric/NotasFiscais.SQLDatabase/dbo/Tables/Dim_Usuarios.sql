CREATE TABLE [dbo].[Dim_Usuarios] (
    [ID_Usuario]    INT           IDENTITY (1, 1) NOT NULL,
    [Email_Usuario] VARCHAR (255) NOT NULL,
    [Nome_Completo] VARCHAR (255) NOT NULL,
    [Admin]         BIT           CONSTRAINT [DF_Dim_Usuarios_Admin] DEFAULT ((0)) NOT NULL,
    CONSTRAINT [PK_Dim_Usuarios] PRIMARY KEY CLUSTERED ([ID_Usuario] ASC),
    CONSTRAINT [UQ_Dim_Usuarios_Email] UNIQUE NONCLUSTERED ([Email_Usuario] ASC)
);


GO

-- Grava em Log_Auditoria
CREATE TRIGGER [dbo].[trg_Auditoria_Dim_Usuarios]
ON [dbo].[Dim_Usuarios]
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
        'Dim_Usuarios',
        CONVERT(VARCHAR(50), COALESCE(i.[ID_Usuario], d.[ID_Usuario])),
        @Operacao,
        c.[Coluna],
        c.[Anterior],
        c.[Novo],
        @Usuario
    FROM inserted AS i
    FULL OUTER JOIN deleted AS d ON d.[ID_Usuario] = i.[ID_Usuario]
    CROSS APPLY (VALUES
        ('Email_Usuario', CONVERT(NVARCHAR(4000), d.[Email_Usuario]), CONVERT(NVARCHAR(4000), i.[Email_Usuario])),
        ('Nome_Completo', CONVERT(NVARCHAR(4000), d.[Nome_Completo]), CONVERT(NVARCHAR(4000), i.[Nome_Completo])),
        ('Admin',         CONVERT(NVARCHAR(4000), d.[Admin]),         CONVERT(NVARCHAR(4000), i.[Admin]))
    ) AS c ([Coluna], [Anterior], [Novo])
    WHERE (c.[Anterior] COLLATE Latin1_General_BIN2 <> c.[Novo] COLLATE Latin1_General_BIN2)
       OR (c.[Anterior] IS NULL AND c.[Novo] IS NOT NULL)
       OR (c.[Anterior] IS NOT NULL AND c.[Novo] IS NULL);
END

GO

