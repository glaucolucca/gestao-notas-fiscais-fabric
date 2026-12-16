CREATE TABLE [dbo].[Dim_Calendario] (
    [ID_Calendario]      INT          NOT NULL,
    [Data]               DATE         NOT NULL,
    [Ano]                INT          NOT NULL,
    [Mes]                INT          NOT NULL,
    [Nome_Mes]           VARCHAR (20) NULL,
    [Nome_Mes_Maiusculo] VARCHAR (20) NULL,
    [Mes_Abreviado]      VARCHAR (3)  NULL,
    [Trimestre]          INT          NOT NULL,
    [Dia_Semana]         VARCHAR (20) NULL,
    PRIMARY KEY CLUSTERED ([ID_Calendario] ASC),
    -- a chave é a data no formato AAAAMMDD, então a ordem das chaves é a ordem das datas (usada em CK_Fato_Datas)
    CONSTRAINT [CK_Calendario_Chave] CHECK ([ID_Calendario]=((datepart(year,[Data])*(10000)+datepart(month,[Data])*(100))+datepart(day,[Data])))
);


GO

