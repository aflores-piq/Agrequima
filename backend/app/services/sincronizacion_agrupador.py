"""Sincroniza Grupo/CodigoAgrupador (plaguicidas) y
ProductoAgrupado/CodigoAgrupador (nutrientes) en las tablas finales
contra el catálogo actual — misma lógica reutilizada por:
  1. el backfill retroactivo de una sola vez (script), y
  2. el guardado de un Agrupador/ProductoAgrupado desde la pantalla de
     Nomenclatura (para que aplique de inmediato a todas las filas que
     comparten esa misma clave, no solo la fila que se estaba editando).

La clave de cruce se recalcula aquí mismo en vez de depender de una
columna persistida, porque dbo.Importacion / dbo.Nutrientes no guardan
la clave normalizada — solo el ETL de carga la usa como staging
temporal.

La clave del catálogo se calcula en Python con normalizar()
(text_utils.py): TRIM + UPPER + colapsar espacios internos múltiples a
uno solo. El JOIN debe calcular la MISMA clave sobre
ingrediente_act/NombreComercial — UPPER(LTRIM(RTRIM(...))) por sí solo
NO colapsa espacios internos, así que un valor con doble espacio
interno nunca hacía match contra el catálogo (la fila se quedaba con
Grupo/ProductoAgrupado NULL para siempre, aunque el catálogo ya tuviera
el agrupador correcto) — exactamente el bug de "sigue apareciendo sin
agrupador después de guardar". _normalizar_sql() replica el colapsado
de espacios encadenando REPLACE('  ', ' ') varias veces (cada pasada
reduce a la mitad el largo de una racha de espacios)."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def _normalizar_sql(columna: str) -> str:
    """Expresión SQL equivalente a normalizar() (text_utils.py): TRIM +
    UPPER + colapsar espacios internos múltiples a uno solo."""
    expr = columna
    for _ in range(5):  # colapsa rachas de hasta 2^5 = 32 espacios
        expr = f"REPLACE({expr}, '  ', ' ')"
    return f"UPPER(LTRIM(RTRIM({expr})))"


def sincronizar_agrupador_plaguicidas(db: Session) -> int:
    clave_importacion = _normalizar_sql("i.ingrediente_act")
    resultado = db.execute(text(f"""
        UPDATE i
        SET i.Grupo = c.Agrupador, i.CodigoAgrupador = c.Codigo
        FROM dbo.Importacion i
        JOIN dbo.CatalogoNomenclaturaPlaguicidas c
          ON c.IngredienteActivo_Key = {clave_importacion}
        WHERE i.ingrediente_act IS NOT NULL
          AND (
              ISNULL(i.Grupo, '') <> ISNULL(c.Agrupador, '')
           OR ISNULL(i.CodigoAgrupador, '') <> ISNULL(c.Codigo, '')
          )
    """))
    return resultado.rowcount


# Exclusiones "por regla" (a nivel de fila). Son las MISMAS que ya aplican el cargador y el script 23:
#   - regla de la letra F: se conserva la fila solo si No_Registro es texto con la letra F (etl_nutrientes.py,
#     _filtrar_solo_con_f_en_no_registro; script 23_excluir_nutrientes_sin_letra_F.sql). NULL/vacío NO tiene F => excluida.
#   - fórmulas excluidas: Componentes con Mancozeb, Propamocarbhydrocloride o paraq (usp_CargarNutrientes, script 26).
# Si cambia alguna de las dos reglas en el cargador, hay que cambiarla también aquí.
_REGLA_SIN_LETRA_F = "(n.No_Registro IS NULL OR UPPER(n.No_Registro) NOT LIKE '%F%')"
_REGLA_FORMULA_EXCLUIDA = (
    "(n.Componentes LIKE '%Mancozeb%' OR n.Componentes LIKE '%Propamocarbhydrocloride%' OR n.Componentes LIKE '%paraq%')"
)
# Excluido esperado de una fila = el catálogo la excluye O alguna regla de fila la excluye.
_EXCLUIDO_ESPERADO = f"CASE WHEN c.Excluido = 1 OR {_REGLA_SIN_LETRA_F} OR {_REGLA_FORMULA_EXCLUIDA} THEN 1 ELSE 0 END"


def sincronizar_agrupador_nutrientes(db: Session) -> int:
    """También sincroniza Excluido (no solo ProductoAgrupado/Codigo): un
    producto marcado como excluido en el catálogo (ver Excluido en
    CatalogoAgrupadorNutrientes) debe dejar de mostrarse en
    dashboards/exports de inmediato en TODAS las filas que ya estaban
    cargadas con ese NombreComercial, no solo en las que se carguen de
    ahora en adelante.

    Excluido de una fila = (catálogo Excluido = 1) O (regla de la letra F) O (regla de fórmulas excluidas). Las
    exclusiones por regla viven solo en la fila, no en el catálogo, así que copiar el valor del catálogo a ciegas las
    revertía (reaparecían productos que no son nutrientes). Reincluir un producto desde el catálogo (Excluido = 0)
    sigue funcionando para las filas que ninguna regla excluye."""
    clave_nutriente = _normalizar_sql("n.NombreComercial")
    resultado = db.execute(text(f"""
        UPDATE n
        SET n.ProductoAgrupado = c.ProductoAgrupado, n.CodigoAgrupador = c.Codigo,
            n.Excluido = {_EXCLUIDO_ESPERADO}
        FROM dbo.Nutrientes n
        JOIN dbo.CatalogoAgrupadorNutrientes c
          ON c.NombreComercial_Key = {clave_nutriente}
        WHERE n.NombreComercial IS NOT NULL
          AND (
              ISNULL(n.ProductoAgrupado, '') <> ISNULL(c.ProductoAgrupado, '')
           OR ISNULL(n.CodigoAgrupador, '') <> ISNULL(c.Codigo, '')
           OR CAST(n.Excluido AS INT) <> {_EXCLUIDO_ESPERADO}
          )
    """))
    return resultado.rowcount
