CREATE TABLE [dbo].[Dim_Categoria_Servico] (
    [ID_Categoria_Servico] INT           IDENTITY (1, 1) NOT NULL,
    [Descricao_Categoria]  VARCHAR (100) NOT NULL,
    PRIMARY KEY CLUSTERED ([ID_Categoria_Servico] ASC),
    UNIQUE NONCLUSTERED ([Descricao_Categoria] ASC)
);


GO

