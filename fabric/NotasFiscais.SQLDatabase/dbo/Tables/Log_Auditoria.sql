CREATE TABLE [dbo].[Log_Auditoria] (
    [ID_Auditoria]   BIGINT          IDENTITY (1, 1) NOT NULL,
    [Data_Hora]      DATETIME2 (0)   CONSTRAINT [DF_Log_Auditoria_DataHora] DEFAULT (sysutcdatetime()) NOT NULL,
    [Tabela]         VARCHAR (50)    NOT NULL,
    [ID_Registro]    VARCHAR (50)    NOT NULL,
    [Operacao]       CHAR (1)        NOT NULL,
    [Coluna]         VARCHAR (50)    NOT NULL,
    [Valor_Anterior] NVARCHAR (4000) NULL,
    [Valor_Novo]     NVARCHAR (4000) NULL,
    [Usuario]        VARCHAR (255)   NOT NULL,
    CONSTRAINT [PK_Log_Auditoria] PRIMARY KEY CLUSTERED ([ID_Auditoria] ASC),
    CONSTRAINT [CK_Log_Auditoria_Operacao] CHECK ([Operacao]='D' OR [Operacao]='U' OR [Operacao]='I')
);


GO

CREATE NONCLUSTERED INDEX [IX_Log_Auditoria_Registro]
    ON [dbo].[Log_Auditoria]([Tabela] ASC, [ID_Registro] ASC, [Data_Hora] ASC);


GO

