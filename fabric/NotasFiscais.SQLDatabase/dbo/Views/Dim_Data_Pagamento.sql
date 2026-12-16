-- Papel "data de pagamento" de Dim_Calendario, como visão para o calendário existir em um lugar só
CREATE VIEW [dbo].[Dim_Data_Pagamento]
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

