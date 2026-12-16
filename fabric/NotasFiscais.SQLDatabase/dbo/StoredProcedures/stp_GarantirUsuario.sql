CREATE   PROCEDURE [dbo].[stp_GarantirUsuario]
    @EmailUsuario VARCHAR(255),
    @NomeUsuario  VARCHAR(255),
    @ID_Usuario   INT = NULL OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT @ID_Usuario = [ID_Usuario]
    FROM [dbo].[Dim_Usuarios] WITH (UPDLOCK, HOLDLOCK)
    WHERE [Email_Usuario] = @EmailUsuario;

    IF @ID_Usuario IS NULL
    BEGIN
        INSERT INTO [dbo].[Dim_Usuarios] ([Email_Usuario], [Nome_Completo])
        VALUES (@EmailUsuario, COALESCE(NULLIF(@NomeUsuario, ''), [dbo].[fn_NomeDoEmail](@EmailUsuario)));

        SET @ID_Usuario = SCOPE_IDENTITY();
    END
END

GO

