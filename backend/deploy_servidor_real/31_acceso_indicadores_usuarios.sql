/* =====================================================================
   SCRIPT 31 - ACCESO AL MODULO INDICADORES SOLO PARA LOS USUARIOS QUE SE ELIJAN
   Base: PIQ_IA   |   Idempotente   |   Una sola transaccion
   =====================================================================
   QUE HACE
     Marca dbo.Usuarios.AccesoIndicadores = 1 UNICAMENTE para los usuarios que
     se listan abajo, en la seccion "EDITAR AQUI" (por su NombreUsuario, el que
     se escribe para entrar a la app). A TODOS los demas NO LOS TOCA: ni les
     quita ni les da acceso (los que ya lo tenian lo conservan; para quitarselo
     a alguien se usa la pantalla de Usuarios de la app).
     El rol Administrador NO da acceso a Indicadores por si solo: si el
     Administrador tambien debe verlo (y ver el panel del Copiloto), hay que
     listarlo aqui.

   COMO USARLO
     1. Abrir este script en SSMS, conectado al servidor, con la base PIQ_IA.
     2. En "EDITAR AQUI" escribir un usuario por linea, entre comillas simples,
        con N delante y una coma al final (ver el ejemplo). La linea final
        (N'') se deja como esta: es la que permite que todas las demas lleven coma.
     3. Ejecutar todo (F5). Primero se puede correr con @SoloVistaPrevia = 1:
        muestra todo pero no cambia nada.
     4. Leer los resultados, en este orden:
          [1] LISTADOS      cada usuario de la lista y que paso con el
          [2] ANTES         quienes tenian acceso antes de correr el script
          [3] DESPUES       quienes quedan con acceso (con la columna "cambio")
        Si un usuario sale NO EXISTE, revisar como esta escrito (no distingue
        mayusculas) y volver a correr; no se cambia a nadie por error.

   SEGURIDAD
     - Solo hace UPDATE de la columna AccesoIndicadores y solo de las filas
       listadas que estaban en 0. No crea, borra ni modifica ningun otro dato.
     - Si la lista esta vacia o ningun usuario existe, no cambia nada.
     - Antes de confirmar verifica que se cambiaron SOLO las filas esperadas y
       que el total de usuarios con acceso subio exactamente en esa cantidad;
       si no, deshace todo (THROW).
     - Se puede correr las veces que haga falta: una segunda vez no cambia nada.
   ===================================================================== */

USE PIQ_IA;
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

/* ========================== EDITAR AQUI ========================== */
DECLARE @SoloVistaPrevia BIT = 0;   -- 1 = solo muestra, no cambia nada

DECLARE @Elegidos TABLE (NombreUsuario VARCHAR(100) COLLATE DATABASE_DEFAULT NOT NULL);
INSERT INTO @Elegidos (NombreUsuario) VALUES
    -- Ejemplo (quitar los dos guiones de la izquierda y poner el usuario real):
    -- (N'usuario1'),
    -- (N'usuario2'),
    (N'');   -- <- dejar esta linea final; los usuarios se escriben ARRIBA de ella, cada uno con coma
/* ======================== FIN DE EDITAR AQUI ====================== */

DELETE FROM @Elegidos WHERE LTRIM(RTRIM(NombreUsuario)) = '';

DECLARE @Resuelto TABLE (
    NombreListado VARCHAR(100) COLLATE DATABASE_DEFAULT NOT NULL,
    UsuarioId     INT NULL,
    NombreUsuario VARCHAR(100) COLLATE DATABASE_DEFAULT NULL,
    NombreCompleto VARCHAR(200) COLLATE DATABASE_DEFAULT NULL,
    Rol           VARCHAR(100) COLLATE DATABASE_DEFAULT NULL,
    Activo        BIT NULL,
    TeniaAcceso   BIT NULL
);

INSERT INTO @Resuelto (NombreListado, UsuarioId, NombreUsuario, NombreCompleto, Rol, Activo, TeniaAcceso)
SELECT DISTINCT LTRIM(RTRIM(e.NombreUsuario)), u.UsuarioId, u.NombreUsuario, u.NombreCompleto, r.NombreRol, u.Activo, u.AccesoIndicadores
FROM @Elegidos e
LEFT JOIN dbo.Usuarios u ON u.NombreUsuario COLLATE DATABASE_DEFAULT = LTRIM(RTRIM(e.NombreUsuario)) COLLATE DATABASE_DEFAULT
LEFT JOIN dbo.Roles r ON r.RolId = u.RolId;

DECLARE @Listados INT = (SELECT COUNT(*) FROM @Resuelto);
DECLARE @Encontrados INT = (SELECT COUNT(*) FROM @Resuelto WHERE UsuarioId IS NOT NULL);
DECLARE @ParaCambiar INT = (SELECT COUNT(*) FROM @Resuelto WHERE UsuarioId IS NOT NULL AND TeniaAcceso = 0);
DECLARE @ConAccesoAntes INT = (SELECT COUNT(*) FROM dbo.Usuarios WHERE AccesoIndicadores = 1);

PRINT 'Base: ' + DB_NAME() + '  |  usuarios listados: ' + CAST(@Listados AS VARCHAR(10))
    + '  |  encontrados: ' + CAST(@Encontrados AS VARCHAR(10))
    + '  |  a los que se les dara acceso: ' + CAST(@ParaCambiar AS VARCHAR(10))
    + '  |  vista previa: ' + CASE WHEN @SoloVistaPrevia = 1 THEN 'SI (no se cambia nada)' ELSE 'NO' END;

-- [1] LISTADOS
SELECT '[1] LISTADOS' AS seccion, NombreListado AS usuario_escrito, NombreCompleto, Rol,
       CASE WHEN UsuarioId IS NULL THEN 'NO EXISTE - revisar como esta escrito'
            WHEN TeniaAcceso = 1 THEN 'ya tenia acceso - no se cambia'
            ELSE 'se le dara acceso' END
       + CASE WHEN UsuarioId IS NOT NULL AND Activo = 0 THEN ' (OJO: el usuario esta INACTIVO)' ELSE '' END AS que_pasa
FROM @Resuelto
ORDER BY NombreListado;

-- [2] ANTES
SELECT '[2] ANTES' AS seccion, u.NombreUsuario, u.NombreCompleto, r.NombreRol AS Rol, u.Activo
FROM dbo.Usuarios u JOIN dbo.Roles r ON r.RolId = u.RolId
WHERE u.AccesoIndicadores = 1
ORDER BY u.NombreUsuario;

IF @Listados = 0
BEGIN
    PRINT 'La lista de usuarios esta vacia (seccion EDITAR AQUI). No se cambio nada.';
    RETURN;
END
IF @Encontrados = 0
BEGIN
    PRINT 'Ninguno de los usuarios listados existe en dbo.Usuarios. No se cambio nada.';
    RETURN;
END

IF @SoloVistaPrevia = 0 AND @ParaCambiar > 0
BEGIN
    BEGIN TRANSACTION;

    UPDATE u
    SET u.AccesoIndicadores = 1
    FROM dbo.Usuarios u
    JOIN @Resuelto x ON x.UsuarioId = u.UsuarioId
    WHERE u.AccesoIndicadores = 0;

    IF @@ROWCOUNT <> @ParaCambiar
       OR (SELECT COUNT(*) FROM dbo.Usuarios WHERE AccesoIndicadores = 1) <> @ConAccesoAntes + @ParaCambiar
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50031, 'Se iba a cambiar un numero de usuarios distinto del esperado. Se deshizo todo; no se cambio nada.', 1;
    END

    COMMIT TRANSACTION;
    PRINT 'Listo: se dio acceso a Indicadores a ' + CAST(@ParaCambiar AS VARCHAR(10)) + ' usuario(s).';
END
ELSE IF @SoloVistaPrevia = 1
    PRINT 'Vista previa: no se cambio nada. Para aplicar, poner @SoloVistaPrevia = 0 y volver a ejecutar.';
ELSE
    PRINT 'Todos los usuarios listados ya tenian acceso: no se cambio nada.';

-- [3] DESPUES (en vista previa: como quedaria)
SELECT '[3] DESPUES' AS seccion, u.NombreUsuario, u.NombreCompleto, r.NombreRol AS Rol, u.Activo,
       CASE WHEN x.UsuarioId IS NOT NULL AND x.TeniaAcceso = 0 THEN 'NUEVO (este script)' ELSE 'ya tenia' END AS cambio
FROM dbo.Usuarios u
JOIN dbo.Roles r ON r.RolId = u.RolId
LEFT JOIN @Resuelto x ON x.UsuarioId = u.UsuarioId
WHERE u.AccesoIndicadores = 1 OR (@SoloVistaPrevia = 1 AND x.UsuarioId IS NOT NULL)
ORDER BY u.NombreUsuario;
GO
