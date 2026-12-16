CREATE FUNCTION [dbo].[fn_RegraRecorrencia] ()
RETURNS TABLE
AS
RETURN
    SELECT
        r.[ID_Recorrencia],
        r.[Descricao_Recorrencia],
        r.[Unidade],
        r.[Quantidade]
    FROM [dbo].[Dim_Recorrencia] AS r
    WHERE r.[Unidade] IS NOT NULL;

GO

