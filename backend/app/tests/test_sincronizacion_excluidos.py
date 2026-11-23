"""sincronizar_agrupador_nutrientes y las exclusiones por regla (letra F, Mancozeb/Propamocarb/paraquat).

Antes del arreglo, la sincronización hacía n.Excluido = c.Excluido y revertía las exclusiones hechas solo a nivel de fila
(script 23 y regla de fórmulas del cargador): la primera acción de homologación de Nutrientes volvía a contar productos que
no son nutrientes. En la base local eran 124 filas / USD 8.250.060,97; aquí se reproduce esa magnitud con datos sintéticos.

Cada prueba usa su propio año de prueba y limpia lo que crea (filas y catálogo)."""

from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import engine
from app.services.sincronizacion_agrupador import sincronizar_agrupador_nutrientes
from app.services.text_utils import normalizar
from app.tests.helpers import limpiar_nutrientes_anio

N = "/api/admin/nombres-comerciales/nutrientes"

CIF_TOTAL_REGLA = Decimal("8250060.97")  # lo que hoy medimos en la base local: 124 filas excluidas por la regla F
FILAS_REGLA = 124


def _sincronizar() -> int:
    with Session(engine) as db:
        n = sincronizar_agrupador_nutrientes(db)
        db.commit()
    return n


def _catalogo(nombre: str, producto: str, excluido: int) -> str:
    clave = normalizar(nombre)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM dbo.CatalogoAgrupadorNutrientes WHERE NombreComercial_Key = :k"), {"k": clave})
        conn.execute(
            text(
                "INSERT INTO dbo.CatalogoAgrupadorNutrientes (NombreComercial_Key, ProductoAgrupado, Codigo, FechaMod, Excluido, Confirmada) "
                "VALUES (:k, :p, NULL, GETDATE(), :e, 1)"
            ),
            {"k": clave, "p": producto, "e": excluido},
        )
    return clave


def _fila(anio: int, licencia: str, registro: str | None, nombre: str, cif, excluido: int, componentes: str | None = None) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO dbo.Nutrientes (anio, Tipo, No_Licencia, No_Registro, NombreComercial, Componentes, CIF_dolares, Excluido, fechamod) "
                "VALUES (:a, 'Licencias', :l, :r, :n, :c, :cif, :e, GETDATE())"
            ),
            {"a": anio, "l": licencia, "r": registro, "n": nombre, "c": componentes, "cif": cif, "e": excluido},
        )


def _excluidas(anio: int) -> dict[str, bool]:
    with engine.connect() as conn:
        return {r[0]: bool(r[1]) for r in conn.execute(text("SELECT No_Licencia, Excluido FROM dbo.Nutrientes WHERE anio = :a"), {"a": anio})}


def _limpiar(anios: list[int], claves: list[str]) -> None:
    for a in anios:
        limpiar_nutrientes_anio(a)
    with engine.begin() as conn:
        for k in claves:
            conn.execute(text("DELETE FROM dbo.CatalogoAgrupadorNutrientes WHERE NombreComercial_Key = :k"), {"k": k})
    _sincronizar()


@pytest.fixture
def escenario_124():
    """124 filas excluidas SOLO por la regla de la letra F (No_Registro sin F), con la clave en el catálogo con Excluido = 0:
    el caso exacto que la sincronización revertía. Suman USD 8.250.060,97."""
    anio, nombre = 2087, "PRODUCTO PRUEBA EXCLUSION REGLA F"
    clave = _catalogo(nombre, "PRODUCTO AGRUPADO PRUEBA REGLA F", 0)
    limpiar_nutrientes_anio(anio)
    for i in range(FILAS_REGLA - 1):
        _fila(anio, f"R{i:03d}", f"SIN-REG-{i}", nombre, Decimal("66000.00"), 1)
    _fila(anio, "R123", "SIN-REG-123", nombre, CIF_TOTAL_REGLA - Decimal("66000.00") * (FILAS_REGLA - 1), 1)
    try:
        yield anio, nombre, clave
    finally:
        _limpiar([anio], [clave])


def _resumen_excluidas(anio: int) -> tuple[int, Decimal]:
    with engine.connect() as conn:
        n, cif = conn.execute(
            text("SELECT COUNT(*), ISNULL(SUM(CAST(CIF_dolares AS DECIMAL(19,2))), 0) FROM dbo.Nutrientes WHERE anio = :a AND Excluido = 1"),
            {"a": anio},
        ).one()
    return int(n), Decimal(cif)


def test_las_124_filas_excluidas_por_regla_f_siguen_excluidas_tras_sincronizar(escenario_124):
    anio, _nombre, _clave = escenario_124
    assert _resumen_excluidas(anio) == (FILAS_REGLA, CIF_TOTAL_REGLA)

    _sincronizar()

    assert _resumen_excluidas(anio) == (FILAS_REGLA, CIF_TOTAL_REGLA)
    with engine.connect() as conn:
        # y siguen fuera de lo que leen los tableros (vista de activos)
        activas = conn.execute(text("SELECT COUNT(*) FROM dbo.vw_NutrientesActivos WHERE anio = :a"), {"a": anio}).scalar()
        # la sincronización no cambia filas ni CIF
        total = conn.execute(text("SELECT COUNT(*) FROM dbo.Nutrientes WHERE anio = :a"), {"a": anio}).scalar()
    assert activas == 0
    assert total == FILAS_REGLA


def test_una_accion_real_de_homologacion_no_reactiva_las_exclusiones_por_regla(client, admin_headers, escenario_124):
    """El disparador real: confirmar un grupo de Nutrientes corre sincronizar_agrupador_nutrientes en la misma transacción."""
    anio, _nombre, _clave = escenario_124
    r = client.post(f"{N}/confirmar", headers=admin_headers, json={"nombres": ["PRODUCTO AGRUPADO PRUEBA REGLA F"]})
    assert r.status_code == 200, r.text
    assert _resumen_excluidas(anio) == (FILAS_REGLA, CIF_TOTAL_REGLA)


def test_guardar_en_nomenclatura_nutrientes_no_reactiva_las_exclusiones_por_regla(client, admin_headers, escenario_124):
    anio, _nombre, clave = escenario_124
    r = client.put(
        f"/api/admin/nomenclatura/nutrientes/{clave.replace(' ', '%20')}",
        headers=admin_headers,
        json={"producto_agrupado": "PRODUCTO AGRUPADO PRUEBA REGLA F", "codigo": None},
    )
    assert r.status_code == 200, r.text
    assert _resumen_excluidas(anio) == (FILAS_REGLA, CIF_TOTAL_REGLA)


def test_las_formulas_excluidas_siguen_excluidas_aunque_el_catalogo_no_excluya():
    """Mancozeb / Propamocarbhydrocloride / paraquat: filas CON letra F (la regla F no las toca) excluidas solo por la regla de fórmulas."""
    anio = 2086
    nombre = "PRODUCTO PRUEBA FORMULA EXCLUIDA"
    clave = _catalogo(nombre, "PRODUCTO AGRUPADO PRUEBA FORMULA", 0)
    limpiar_nutrientes_anio(anio)
    try:
        _fila(anio, "M1", "F-REG-1", nombre, 100, 1, "Mancozeb 80%")
        _fila(anio, "M2", "F-REG-2", nombre, 100, 1, "Propamocarbhydrocloride")
        _fila(anio, "M3", "F-REG-3", nombre, 100, 1, "Paraquat dicloruro")
        _fila(anio, "OK", "F-REG-4", nombre, 100, 0, "N, P2O5")  # fila normal: sigue activa
        _sincronizar()
        assert _excluidas(anio) == {"M1": True, "M2": True, "M3": True, "OK": False}
    finally:
        _limpiar([anio], [clave])


def test_la_regla_f_incluye_no_registro_nulo_y_no_distingue_mayusculas():
    anio = 2085
    nombre = "PRODUCTO PRUEBA REGLA F BORDES"
    clave = _catalogo(nombre, "PRODUCTO AGRUPADO PRUEBA BORDES", 0)
    limpiar_nutrientes_anio(anio)
    try:
        _fila(anio, "NULO", None, nombre, 10, 0)  # sin registro: no tiene F => se excluye
        _fila(anio, "MIN", "abc-f-1", nombre, 10, 1)  # f minúscula: tiene F => el catálogo manda (0)
        _fila(anio, "MAY", "ABC-F-1", nombre, 10, 1)  # F mayúscula: tiene F => el catálogo manda (0)
        _sincronizar()
        assert _excluidas(anio) == {"NULO": True, "MIN": False, "MAY": False}
    finally:
        _limpiar([anio], [clave])


def test_reincluir_desde_el_catalogo_sigue_funcionando(escenario_124):
    """Sin pantalla de por medio: el catálogo marca Excluido = 1 -> las filas con F salen; Excluido = 0 -> vuelven.
    Las filas excluidas por regla (sin F) NO vuelven aunque el catálogo las reincluya."""
    anio, nombre, clave = escenario_124  # 124 filas sin F (regla), catálogo en 0
    anio_b = 2088
    nombre_b = "PRODUCTO PRUEBA REINCLUIR CATALOGO"
    clave_b = _catalogo(nombre_b, "PRODUCTO AGRUPADO PRUEBA REINCLUIR", 1)
    limpiar_nutrientes_anio(anio_b)
    try:
        _fila(anio_b, "A", "F-1", nombre_b, 100, 1)  # con F, excluida por el catálogo
        _fila(anio_b, "B", "F-2", nombre_b, 100, 1)
        _sincronizar()
        assert _excluidas(anio_b) == {"A": True, "B": True}

        # reincluir explícitamente desde el catálogo
        with engine.begin() as conn:
            conn.execute(text("UPDATE dbo.CatalogoAgrupadorNutrientes SET Excluido = 0 WHERE NombreComercial_Key = :k"), {"k": clave_b})
        assert _sincronizar() >= 2
        assert _excluidas(anio_b) == {"A": False, "B": False}
        with engine.connect() as conn:
            activas = conn.execute(text("SELECT COUNT(*) FROM dbo.vw_NutrientesActivos WHERE anio = :a"), {"a": anio_b}).scalar()
        assert activas == 2

        # excluir de nuevo desde el catálogo
        with engine.begin() as conn:
            conn.execute(text("UPDATE dbo.CatalogoAgrupadorNutrientes SET Excluido = 1 WHERE NombreComercial_Key = :k"), {"k": clave_b})
        _sincronizar()
        assert _excluidas(anio_b) == {"A": True, "B": True}

        # lo excluido por regla (letra F) sigue excluido aunque su catálogo diga 0
        assert _resumen_excluidas(anio) == (FILAS_REGLA, CIF_TOTAL_REGLA)
    finally:
        _limpiar([anio_b], [clave_b])


def test_la_sincronizacion_es_idempotente_y_no_cambia_filas_ni_cif(escenario_124):
    anio, _nombre, _clave = escenario_124
    _sincronizar()
    with engine.connect() as conn:
        antes = conn.execute(text("SELECT COUNT(*), SUM(CAST(CIF_dolares AS DECIMAL(19,2))) FROM dbo.Nutrientes WHERE anio = :a"), {"a": anio}).one()
    _sincronizar()
    with engine.connect() as conn:
        despues = conn.execute(text("SELECT COUNT(*), SUM(CAST(CIF_dolares AS DECIMAL(19,2))) FROM dbo.Nutrientes WHERE anio = :a"), {"a": anio}).one()
    assert tuple(antes) == tuple(despues)
    assert _resumen_excluidas(anio) == (FILAS_REGLA, CIF_TOTAL_REGLA)
