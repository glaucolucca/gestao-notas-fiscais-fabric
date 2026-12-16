CREATE TABLE [dbo].[Dim_Recorrencia] (
    [ID_Recorrencia]        INT          IDENTITY (1, 1) NOT NULL,
    [Descricao_Recorrencia] VARCHAR (20) NOT NULL,
    [Unidade]               VARCHAR (3)  NULL,
    [Quantidade]            INT          NULL,
    PRIMARY KEY CLUSTERED ([ID_Recorrencia] ASC),
    CONSTRAINT [CK_Dim_Recorrencia_Intervalo] CHECK ([Unidade] IS NULL AND [Quantidade] IS NULL OR [Unidade] IS NOT NULL AND [Quantidade]>(0)),
    CONSTRAINT [CK_Dim_Recorrencia_Unidade] CHECK ([Unidade]='MES' OR [Unidade]='DIA'),
    UNIQUE NONCLUSTERED ([Descricao_Recorrencia] ASC)
);


GO

