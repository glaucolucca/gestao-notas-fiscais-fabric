CREATE TABLE [dbo].[Log_Recorrencia] (
    [ID_Execucao]                INT             IDENTITY (1, 1) NOT NULL,
    [Data_Referencia]            DATE            NOT NULL,
    [Inicio]                     DATETIME2 (0)   NOT NULL,
    [Fim]                        DATETIME2 (0)   NULL,
    [Status]                     VARCHAR (20)    NOT NULL,
    [Notas_Geradas]              INT             NULL,
    [Ocorrencias_Sem_Calendario] INT             NULL,
    [Mensagem]                   NVARCHAR (4000) NULL,
    PRIMARY KEY CLUSTERED ([ID_Execucao] ASC)
);


GO

