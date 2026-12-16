-- Papel "data de emissão" de Dim_Calendario, como visão para o calendário existir em um lugar só
CREATE VIEW [dbo].[Dim_Data_Emissao]
AS
SELECT
    [ID_Calendario],
    [Data],
    [Ano],
    [Mes],
    [Nome_Mes],
    [Nome_Mes_Maiusculo],
    [Mes_Abreviado],
    [Trimestre],
    [Dia_Semana]
FROM [dbo].[Dim_Calendario];

GO

