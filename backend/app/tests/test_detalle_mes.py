"""Selector «Mes» de la tabla de detalle (Nutrientes: «Detalle de licencias»; Plaguicidas: detalle de transacciones).

Con datos de varios meses (uno sin filas) se compara contra SQL DIRECTO (independiente del ORM):
  - la cantidad de filas por mes que devuelve el dashboard (`detalle.meses`), con y sin filtros y con rango Desde/Hasta;
  - las filas de cada mes (todas las páginas) y el total, con `mes_detalle` y sin él;
  - que `mes_detalle` cambia SOLO la tabla (tarjetas y gráficos idénticos) y que el Excel del detalle trae lo seleccionado.
Año de prueba propio (2059) en cada tabla; se borra al terminar."""

import io

import pandas as pd
import pytest
from sqlalchemy import text

from app.core.collation import sql_coalesce_homologado
from app.core.db import engine
from app.tests.helpers import limpiar_importacion_anio, limpiar_nutrientes_anio

ANIO = 2059
PRODUCTO_EFECTIVO = sql_coalesce_homologado("NombreComercialHomologado", "producto")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MESES_CON_DATOS = [1, 2, 3, 5, 6, 7, 8, 9, 10, 11]          # abril (4) sin filas; noviembre (11) es el mes más reciente
FILAS_POR_MES = {1: 7, 2: 3, 3: 4, 5: 6, 6: 5, 7: 9, 8: 3, 9: 4, 10: 8, 11: 60}   # noviembre llena más de un bloque


def _especificaciones() -> list[dict]:
    filas, n = [], 0
    for mes in MESES_CON_DATOS:
        for i in range(FILAS_POR_MES[mes]):
            n += 1
            filas.append({
                "n": n, "mes": mes, "dia": 1 + (i * 3) % 28,
                "origen": "MEXICO" if n % 2 else "CHINA",
                "producto": "PRODUCTO DM A" if n % 3 else "PRODUCTO DM B",
                "grupo": "GRUPO DM A" if n % 4 else "GRUPO DM B",
                "aplicacion": "HERBICIDA" if n % 2 else "FUNGICIDA",
                "componente": "N" if n % 5 else "P2O5",
                "cif": 100 + n,
            })
    return filas


@pytest.fixture(scope="module", autouse=True)
def datos():
    limpiar_importacion_anio(ANIO)
    limpiar_nutrientes_anio(ANIO)
    with engine.begin() as conn:
        for f in _especificaciones():
            conn.execute(
                text(
                    "INSERT INTO dbo.Importacion (anio, recibointerno, fecha, importador, producto, ingrediente_act, origen, aplicacion, "
                    "cantidad, unidad_medida, cif_USD, cif_Q, Grupo, fechamod) "
                    "VALUES (:a, :r, :fecha, :imp, :prod, 'MOLECULA DM', :ori, :apl, 10, 'LITROS', :cif, :cifq, :grp, GETDATE())"
                ),
                {"a": ANIO, "r": f"DM{f['n']:03d}", "fecha": f"{ANIO}/{f['mes']:02d}/{f['dia']:02d}", "imp": f"IMPORTADOR DM {f['n'] % 6}",
                 "prod": f["producto"], "ori": f["origen"], "apl": f["aplicacion"], "cif": f["cif"], "cifq": f["cif"] * 7.7, "grp": f["grupo"]},
            )
            conn.execute(
                text(
                    "INSERT INTO dbo.Nutrientes (anio, Tipo, No_Licencia, No_Registro, NombreComercial, EmpresaImportadora, FechaEmision, "
                    "UMedida, Cantidad, PaisOrigen, AduanadeIngreso, Componentes, ProductoAgrupado, CIF_dolares, Excluido, fechamod) "
                    "VALUES (:a, 'LICENCIAS', :l, :reg, :nom, :emp, :fecha, 'Kilogramos', 10, :ori, 'Puerto DM', :comp, :grp, :cif, 0, GETDATE())"
                ),
                {"a": ANIO, "l": f"DM-{f['n']:03d}", "reg": f"REG-F-DM{f['n']:03d}", "nom": f["producto"], "emp": f"EMPRESA DM {f['n'] % 6}",
                 "fecha": f"{ANIO}-{f['mes']:02d}-{f['dia']:02d}", "ori": f["origen"], "comp": f["componente"], "grp": f["grupo"], "cif": f["cif"]},
            )
        # una fila EXCLUIDA en noviembre: no debe contarse ni mostrarse (la vista de nutrientes la oculta)
        conn.execute(
            text(
                "INSERT INTO dbo.Nutrientes (anio, Tipo, No_Licencia, No_Registro, NombreComercial, FechaEmision, PaisOrigen, Componentes, "
                "ProductoAgrupado, CIF_dolares, Excluido, fechamod) "
                "VALUES (:a, 'LICENCIAS', 'DM-EXCL', 'REG-F-EXCL', 'PRODUCTO DM A', :fecha, 'MEXICO', 'N', 'GRUPO DM A', 1, 1, GETDATE())"
            ),
            {"a": ANIO, "fecha": f"{ANIO}-11-15"},
        )
    yield
    limpiar_importacion_anio(ANIO)
    limpiar_nutrientes_anio(ANIO)


# ---------------------------------------------------------------------------------------------------- SQL directo
class Modulo:
    def __init__(self, nombre, url, tabla, expr_mes, col_id, col_orden, filtros_sql, params_api):
        self.nombre, self.url, self.tabla, self.expr_mes, self.col_id, self.col_orden = nombre, url, tabla, expr_mes, col_id, col_orden
        self.filtros_sql, self.params_api = filtros_sql, params_api


PLAGUICIDAS = Modulo(
    "plaguicidas", "/api/dashboard/plaguicidas", "dbo.Importacion", "CAST(SUBSTRING(fecha, 6, 2) AS INT)", "recibointerno", "fecha",
    {"sin filtros": "", "origen": "AND origen = 'MEXICO'", "producto": f"AND {PRODUCTO_EFECTIVO} = 'PRODUCTO DM B'",
     "grupo": "AND Grupo = 'GRUPO DM B'", "aplicacion": "AND aplicacion = 'FUNGICIDA'",
     "todos juntos": "AND origen = 'CHINA' AND Grupo = 'GRUPO DM A' AND aplicacion = 'FUNGICIDA'"},
    {"sin filtros": {}, "origen": {"origen": ["MEXICO"]}, "producto": {"producto": ["PRODUCTO DM B"]},
     "grupo": {"ingrediente_act": ["GRUPO DM B"]}, "aplicacion": {"aplicacion": ["Fungicida"]},
     "todos juntos": {"origen": ["CHINA"], "ingrediente_act": ["GRUPO DM A"], "aplicacion": ["Fungicida"]}},
)
NUTRIENTES = Modulo(
    "nutrientes", "/api/dashboard/nutrientes", "dbo.vw_NutrientesActivos", "MONTH(FechaEmision)", "No_Licencia", "FechaEmision",
    {"sin filtros": "", "origen": "AND PaisOrigen = 'MEXICO'", "producto": "AND NombreComercial = 'PRODUCTO DM B'",
     "grupo": "AND ProductoAgrupado = 'GRUPO DM B'", "aplicacion": "AND Componentes = 'P2O5'",
     "todos juntos": "AND PaisOrigen = 'CHINA' AND ProductoAgrupado = 'GRUPO DM A' AND Componentes = 'N'"},
    {"sin filtros": {}, "origen": {"origen": ["MEXICO"]}, "producto": {"nombre_comercial_raw": ["PRODUCTO DM B"]},
     "grupo": {"nombre_comercial": ["GRUPO DM B"]}, "aplicacion": {"componente": ["P2O5"]},
     "todos juntos": {"origen": ["CHINA"], "nombre_comercial": ["GRUPO DM A"], "componente": ["N"]}},
)
MODULOS = [PLAGUICIDAS, NUTRIENTES]
CASOS = list(PLAGUICIDAS.filtros_sql)
RANGOS = {"todo el año": {}, "febrero a septiembre": {"mes_desde": 2, "mes": 9}, "solo octubre": {"mes_desde": 10, "mes": 10}}


def _sql_meses(m: Modulo, caso: str, rango: dict) -> dict[int, int]:
    desde, hasta = rango.get("mes_desde", 1), rango.get("mes", 11)
    sql = (
        f"SELECT {m.expr_mes}, COUNT(*) FROM {m.tabla} WHERE anio = :a {m.filtros_sql[caso]} "
        f"{'AND Tipo <> :t' if m is NUTRIENTES else ''} AND {m.expr_mes} BETWEEN :d AND :h GROUP BY {m.expr_mes}"
    )
    params = {"a": ANIO, "d": desde, "h": hasta, **({"t": "PLAGUICIDA"} if m is NUTRIENTES else {})}
    with engine.connect() as conn:
        return {int(mes): int(n) for mes, n in conn.execute(text(sql), params)}


def _sql_ids(m: Modulo, caso: str, rango: dict, mes: int | None) -> set[str]:
    desde, hasta = rango.get("mes_desde", 1), rango.get("mes", 11)
    sql = (
        f"SELECT {m.col_id} FROM {m.tabla} WHERE anio = :a {m.filtros_sql[caso]} "
        f"{'AND Tipo <> :t' if m is NUTRIENTES else ''} AND {m.expr_mes} BETWEEN :d AND :h "
        f"{'AND ' + m.expr_mes + ' = :mes' if mes else ''}"
    )
    params = {"a": ANIO, "d": desde, "h": hasta}
    if m is NUTRIENTES:
        params["t"] = "PLAGUICIDA"
    if mes:
        params["mes"] = mes
    with engine.connect() as conn:
        return {r[0] for r in conn.execute(text(sql), params)}


def _api(client, headers, m: Modulo, caso: str, rango: dict, **extra) -> dict:
    r = client.get(m.url, headers=headers, params={"anio": ANIO, **m.params_api[caso], **rango, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _todas_las_filas(client, headers, m: Modulo, caso: str, rango: dict, mes: int | None) -> tuple[list[dict], dict]:
    """Recorre TODAS las páginas del detalle (bloques de 7) para el mes elegido; devuelve (filas, primera respuesta)."""
    filas, primera, pagina = [], None, 1
    while True:
        extra = {"pagina": pagina, "tamano_pagina": 7, **({"mes_detalle": mes} if mes else {})}
        d = _api(client, headers, m, caso, rango, **extra)
        primera = primera or d
        filas += d["detalle"]["filas"]
        if len(filas) >= d["detalle"]["total"] or not d["detalle"]["filas"]:
            return filas, primera
        pagina += 1


def _id_fila(m: Modulo, fila: dict) -> str:
    return fila["recibointerno"] if m is PLAGUICIDAS else fila["no_licencia"]


def _fecha_fila(m: Modulo, fila: dict) -> str:
    return (fila["fecha"] if m is PLAGUICIDAS else fila["fecha_emision"]).replace("/", "-")


# ---------------------------------------------------------------------------------------------------- conteo por mes
@pytest.mark.parametrize("rango", list(RANGOS))
@pytest.mark.parametrize("caso", CASOS)
@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_conteo_por_mes_coincide_con_sql_directo(client, admin_headers, m, caso, rango):
    d = _api(client, admin_headers, m, caso, RANGOS[rango])["detalle"]
    esperado = _sql_meses(m, caso, RANGOS[rango])
    assert {x["mes"]: x["filas"] for x in d["meses"]} == esperado
    assert [x["mes"] for x in d["meses"]] == sorted(esperado)            # ordenados de enero a diciembre
    assert d["total"] == sum(esperado.values())                          # sin mes_detalle, el total es el de todo el rango
    assert d["mes_detalle"] is None


# ---------------------------------------------------------------------------------------------------- filas de cada mes
@pytest.mark.parametrize("rango", ["todo el año", "febrero a septiembre"])
@pytest.mark.parametrize("caso", CASOS)
@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_filas_de_cada_mes_coinciden_con_sql_directo(client, admin_headers, m, caso, rango):
    rg = RANGOS[rango]
    esperado_meses = _sql_meses(m, caso, rg)
    for mes in range(1, 13):                                             # también los meses sin filas y los fuera del rango
        filas, primera = _todas_las_filas(client, admin_headers, m, caso, rg, mes)
        ids_sql = _sql_ids(m, caso, rg, mes)
        assert {_id_fila(m, f) for f in filas} == ids_sql, (mes, caso)
        assert len(filas) == len(ids_sql) == primera["detalle"]["total"] == esperado_meses.get(mes, 0)
        assert primera["detalle"]["mes_detalle"] == mes
        assert all(f["mes"] == mes and int(_fecha_fila(m, f)[5:7]) == mes for f in filas)       # columna «Mes» correcta
        # las opciones del selector no cambian al elegir un mes
        assert {x["mes"]: x["filas"] for x in primera["detalle"]["meses"]} == esperado_meses
        fechas = [_fecha_fila(m, f) for f in filas]
        assert fechas == sorted(fechas, reverse=True)                    # el orden (más reciente primero) se conserva


def test_sin_mes_el_detalle_trae_todos_los_meses_y_el_orden_de_siempre(client, admin_headers):
    for m in MODULOS:
        filas, primera = _todas_las_filas(client, admin_headers, m, "sin filtros", {}, None)
        assert len(filas) == primera["detalle"]["total"] == sum(FILAS_POR_MES.values())
        assert {f["mes"] for f in filas} == set(MESES_CON_DATOS)
        fechas = [_fecha_fila(m, f) for f in filas]
        assert fechas == sorted(fechas, reverse=True)
        assert {f["mes"] for f in filas[:50]} == {11}                    # el caso del cliente: el primer bloque es todo del mes más reciente


def test_la_fila_excluida_de_nutrientes_no_se_cuenta(client, admin_headers):
    d = _api(client, admin_headers, NUTRIENTES, "sin filtros", {})["detalle"]
    assert {x["mes"]: x["filas"] for x in d["meses"]}[11] == FILAS_POR_MES[11]


# ---------------------------------------------------------------------------------------------------- solo cambia la tabla
@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_mes_detalle_cambia_solo_la_tabla(client, admin_headers, m):
    todos = _api(client, admin_headers, m, "origen", {})
    uno = _api(client, admin_headers, m, "origen", {}, mes_detalle=3)
    for clave in todos:
        if clave != "detalle":
            assert todos[clave] == uno[clave], clave                     # tarjetas, gráficos y demás tablas idénticos
    assert uno["detalle"]["total"] < todos["detalle"]["total"]
    assert uno["mes_desde"] == todos["mes_desde"] and uno["mes_seleccionado"] == todos["mes_seleccionado"]


@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_mes_detalle_invalido_se_rechaza(client, admin_headers, m):
    for malo in (0, 13, -1):
        assert client.get(m.url, headers=admin_headers, params={"anio": ANIO, "mes_detalle": malo}).status_code == 422


@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_mes_detalle_fuera_del_rango_da_cero_filas_sin_error(client, admin_headers, m):
    d = _api(client, admin_headers, m, "sin filtros", {"mes_desde": 2, "mes": 9}, mes_detalle=11)["detalle"]
    assert d["total"] == 0 and d["filas"] == [] and d["mes_detalle"] == 11
    assert {x["mes"] for x in d["meses"]} <= set(range(2, 10))


# ---------------------------------------------------------------------------------------------------- Excel del detalle
def _excel_detalle(client, headers, m: Modulo, caso: str, rango: dict, **extra) -> pd.DataFrame:
    r = client.get(f"{m.url}/export/detalle", headers=headers, params={"anio": ANIO, **m.params_api[caso], **rango, **extra})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(XLSX)
    return list(pd.read_excel(io.BytesIO(r.content), sheet_name=None).values())[0]


@pytest.mark.parametrize("caso", ["sin filtros", "origen", "todos juntos"])
@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_excel_del_detalle_exporta_lo_seleccionado(client, admin_headers, m, caso):
    col = "Recibo interno" if m is PLAGUICIDAS else "No. licencia"
    todos = _excel_detalle(client, admin_headers, m, caso, {})
    assert set(todos[col].astype(str)) == _sql_ids(m, caso, {}, None)                  # sin mes: todos los meses del rango
    for mes in (1, 7, 11):
        df = _excel_detalle(client, admin_headers, m, caso, {}, mes_detalle=mes)
        assert set(df[col].astype(str)) == _sql_ids(m, caso, {}, mes)                   # con mes: solo ese mes
        assert len(df) == _sql_meses(m, caso, {}).get(mes, 0)
    vacio = _excel_detalle(client, admin_headers, m, caso, {}, mes_detalle=4)           # abril no tiene filas: Excel vacío, no error
    assert len(vacio) == 0


@pytest.mark.parametrize("m", MODULOS, ids=lambda m: m.nombre)
def test_exportar_todo_sigue_trayendo_todos_los_meses(client, admin_headers, m):
    r = client.get(f"{m.url}/export-todo", headers=admin_headers, params={"anio": ANIO, "mes_detalle": 3})       # el parámetro no aplica aquí
    assert r.status_code == 200
    hoja = [h for n, h in pd.read_excel(io.BytesIO(r.content), sheet_name=None).items() if "etalle" in n][0]
    assert len(hoja) == sum(FILAS_POR_MES.values())


def test_exportar_el_detalle_pide_permiso_de_exportacion(client, usuario_headers):
    for m in MODULOS:
        assert client.get(f"{m.url}/export/detalle", headers=usuario_headers, params={"anio": ANIO, "mes_detalle": 3}).status_code == 403
