-- Monta um nome a partir do e-mail: "glauco.lucca@empresa.com" -> "Glauco Lucca"
CREATE FUNCTION [dbo].[fn_NomeDoEmail] (@Email VARCHAR(255))
RETURNS VARCHAR(255)
AS
BEGIN
    DECLARE @Local VARCHAR(255) = LEFT(@Email, CHARINDEX('@', @Email + '@') - 1);
    DECLARE @Nome  VARCHAR(255);

    -- trata ".", "_" e "-" como separadores de nome
    SET @Local = REPLACE(REPLACE(@Local, '_', '.'), '-', '.');

    SELECT @Nome = STRING_AGG(UPPER(LEFT([value], 1)) + LOWER(SUBSTRING([value], 2, 255)), ' ')
                   WITHIN GROUP (ORDER BY [ordinal])
    FROM STRING_SPLIT(@Local, '.', 1)
    WHERE [value] <> '';

    RETURN COALESCE(@Nome, @Email);
END

GO

