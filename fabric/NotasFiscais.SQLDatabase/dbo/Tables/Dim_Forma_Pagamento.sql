CREATE TABLE [dbo].[Dim_Forma_Pagamento] (
    [ID_Forma_Pagamento]        INT          IDENTITY (1, 1) NOT NULL,
    [Descricao_Forma_Pagamento] VARCHAR (30) NOT NULL,
    PRIMARY KEY CLUSTERED ([ID_Forma_Pagamento] ASC),
    UNIQUE NONCLUSTERED ([Descricao_Forma_Pagamento] ASC)
);


GO

