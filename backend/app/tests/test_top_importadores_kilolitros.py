"""Top importadores por Kilolitros (selector «CIF USD | Kilolitros» del dashboard de Plaguicidas).

El Top importadores en Kilolitros debe ser EXACTAMENTE una consulta SQL directa sobre dbo.Importacion (SUM(cantidad) por
empresa efectiva = COALESCE(EmpresaHomologada, importador) con COLLATE explícito, orden por la métrica, 20 filas) con todos los
filtros del dashboard (año, desde/hasta, ingrediente, aplicación, producto, país). El Excel (botón del gráfico y «Exportar todo»)
trae la métrica elegida. La lista por CIF USD de siempre no cambia.

Año de prueba propio (2083); se borra al terminar."""

import io

import pandas as pd
import pytest
from sqlalchemy import text

from app.core.collation import sql_coalesce_homologado
from app.core.db import engine
from app.tests.helpers import limpiar_importacion_anio

ANIO = 2083
COAL = sql_coalesce_homologado("EmpresaHomologada", "importador")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _filas() -> list[dict]:
    filas = []
    # 25 importadores: el de mayor cantidad es el de MENOR CIF, así los dos rankings difieren
    for i in range(1, 26):
        filas.append({
            "importador": f"IMPORTADOR KL {i:02d}", "homolog": None, "origen": "MEXICO" if i % 2 else "CHINA",
            "mes": i % 12 + 1, "aplicacion": "HERBICIDA" if i % 2 else "FUNGICIDA", "grupo": "GRUPO KL A" if i <= 12 else "GRUPO KL B",
            "producto": f"PROD KL {i:02d}", "cantidad": 1000 - i * 10, "cif": i * 1000,
        })
    # una misma empresa escrita de dos formas, homologada: debe sumar en UNA barra (600 + 500 = 1100, la mayor)
    filas.append({"importador": "ALFA KL, S.A.", "homolog": "ALFA KL HOMOLOGADA", "origen": "MEXICO", "mes": 2, "aplicacion": "HERBICIDA",
                  "grupo": "GRUPO KL A", "producto": "PROD ALFA 1", "cantidad": 600, "cif": 10})
    filas.append({"importador": "ALFA KL SA", "homolog": "ALFA KL HOMOLOGADA", "origen": "CHINA", "mes": 5, "aplicacion": "FUNGICIDA",
                  "grupo": "GRUPO KL B", "producto": "PROD ALFA 2", "cantidad": 500, "cif": 10})
    # sin cantidad: no suma nada y no debe romper
    filas.append({"importador": "NULO KL", "homolog": None, "origen": "MEXICO", "mes": 7, "aplicacion": "HERBICIDA",
                  "grupo": "GRUPO KL A", "producto": "PROD NULO", "cantidad": None, "cif": 5})
    return filas


@pytest.fixture(scope="module", autouse=True)
def datos():
    limpiar_importacion_anio(ANIO)
    with engine.begin() as conn:
        for n, f in enumerate(_filas(), start=1):
            conn.execute(
                text(
                    "INSERT INTO dbo.Importacion (anio, recibointerno, fecha, importador, producto, ingrediente_act, origen, aplicacion, "
                    "cantidad, unidad_medida, cif_USD, cif_Q, Grupo, EmpresaHomologada, fechamod) "
                    "VALUES (:a, :r, :fecha, :imp, :prod, :ing, :ori, :apl, :cant, 'LITROS', :cif, :cifq, :grp, :hom, GETDATE())"
                ),
                {"a": ANIO, "r": f"KL{n:03d}", "fecha": f"{ANIO}/{f['mes']:02d}/10", "imp": f["importador"], "prod": f["producto"],
                 "ing": "MOLECULA KL", "ori": f["origen"], "apl": f["aplicacion"], "cant": f["cantidad"], "cif": f["cif"],
                 "cifq": f["cif"] * 7.7, "grp": f["grupo"], "hom": f["homolog"]},
            )
    yield
    limpiar_importacion_anio(ANIO)


def _sql_directo(where: str = "", metrica: str = "cantidad") -> list[tuple[str, float]]:
    """La consulta que debe coincidir con el gráfico: independiente del ORM."""
    sql = (
        f"SELECT TOP 20 {COAL} AS etiqueta, CAST(SUM(CAST({metrica} AS FLOAT)) AS FLOAT) AS valor "
        f"FROM dbo.Importacion WHERE anio = :a AND {COAL} IS NOT NULL {where} "
        f"GROUP BY {COAL} ORDER BY SUM(CAST({metrica} AS FLOAT)) DESC, {COAL} ASC"
    )
    with engine.connect() as conn:
        return [(r[0], round(float(r[1] or 0), 2)) for r in conn.execute(text(sql), {"a": ANIO})]


def _api(client, headers, **params) -> dict:
    r = client.get("/api/dashboard/plaguicidas", headers=headers, params={"anio": ANIO, **params})
    assert r.status_code == 200, r.text
    return r.json()


def _kl(d) -> list[tuple[str, float]]:
    return [(f["etiqueta"], round(f["kilolitros"], 2)) for f in d["top_importadores_kilolitros"]]


def _cif(d) -> list[tuple[str, float]]:
    return [(f["etiqueta"], round(f["cif_usd"], 2)) for f in d["top_importadores"]]


# Cada caso: parámetros del dashboard y su equivalente escrito a mano en SQL
CASOS = {
    "sin filtros": ({}, ""),
    "pais": ({"origen": ["MEXICO"]}, "AND origen IN ('MEXICO')"),
    "desde-hasta": ({"mes_desde": 3, "mes": 6}, "AND CAST(SUBSTRING(fecha, 6, 2) AS INT) BETWEEN 3 AND 6"),
    "ingrediente": ({"ingrediente_act": ["GRUPO KL A"]}, "AND Grupo IN ('GRUPO KL A')"),
    "aplicacion": ({"aplicacion": ["Herbicida"]}, "AND aplicacion IN ('HERBICIDA')"),
    "producto": ({"producto": ["PROD KL 03", "PROD KL 04", "PROD ALFA 1"]}, "AND producto IN ('PROD KL 03', 'PROD KL 04', 'PROD ALFA 1')"),
    "todos juntos": (
        {"origen": ["CHINA"], "aplicacion": ["Fungicida"], "ingrediente_act": ["GRUPO KL B"], "mes_desde": 2, "mes": 11},
        "AND origen IN ('CHINA') AND aplicacion IN ('FUNGICIDA') AND Grupo IN ('GRUPO KL B') "
        "AND CAST(SUBSTRING(fecha, 6, 2) AS INT) BETWEEN 2 AND 11",
    ),
}


@pytest.mark.parametrize("nombre", list(CASOS))
def test_top_importadores_kilolitros_coincide_con_sql_directo(client, admin_headers, nombre):
    params, where = CASOS[nombre]
    d = _api(client, admin_headers, **params)
    esperado = _sql_directo(where)
    assert esperado, "el caso de prueba debe tener datos"
    assert _kl(d) == esperado


@pytest.mark.parametrize("nombre", list(CASOS))
def test_la_lista_por_cif_usd_no_cambia(client, admin_headers, nombre):
    """El selector arranca en CIF USD: lo que ya se veía (SUM(cif_USD), orden por CIF) sigue igual con los mismos filtros."""
    params, where = CASOS[nombre]
    assert _cif(_api(client, admin_headers, **params)) == _sql_directo(where, metrica="cif_USD")


def test_orden_limite_y_rankings_distintos(client, admin_headers):
    d = _api(client, admin_headers)
    kl, cif = d["top_importadores_kilolitros"], d["top_importadores"]
    assert len(kl) == 20 and len(cif) == 20
    valores = [f["kilolitros"] for f in kl]
    assert valores == sorted(valores, reverse=True)
    assert kl[0]["etiqueta"] == "ALFA KL HOMOLOGADA" and kl[0]["kilolitros"] == 1100  # 600 + 500 de dos escrituras de la misma empresa
    assert [f["etiqueta"] for f in kl[1:4]] == ["IMPORTADOR KL 01", "IMPORTADOR KL 02", "IMPORTADOR KL 03"]
    # por CIF el primero es otro (el de menor cantidad): ordena por la métrica elegida, no por la otra
    assert cif[0]["etiqueta"] == "IMPORTADOR KL 25"
    assert [f["etiqueta"] for f in kl] != [f["etiqueta"] for f in cif]


def test_empresa_homologada_suma_en_una_sola_barra(client, admin_headers):
    etiquetas = [f["etiqueta"] for f in _api(client, admin_headers)["top_importadores_kilolitros"]]
    assert "ALFA KL, S.A." not in etiquetas and "ALFA KL SA" not in etiquetas
    assert etiquetas.count("ALFA KL HOMOLOGADA") == 1


def test_importador_sin_cantidad_aparece_con_cero(client, admin_headers):
    d = _api(client, admin_headers, producto=["PROD NULO"])
    assert _kl(d) == [("NULO KL", 0.0)] == _sql_directo("AND producto IN ('PROD NULO')")


def test_el_dashboard_sigue_devolviendo_las_otras_listas(client, admin_headers):
    d = _api(client, admin_headers)
    for clave in ("top_ingredientes", "top_ingredientes_kilolitros", "top_importadores", "top_importadores_kilolitros", "top_origenes"):
        assert clave in d


# ----------------------------------------------------------------------------------- exportación a Excel
def _excel(r) -> dict[str, pd.DataFrame]:
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(XLSX)
    return pd.read_excel(io.BytesIO(r.content), sheet_name=None)


@pytest.mark.parametrize("nombre", ["sin filtros", "pais", "todos juntos"])
def test_boton_del_grafico_exporta_la_metrica_elegida(client, admin_headers, nombre):
    params, where = CASOS[nombre]
    r = client.get("/api/dashboard/plaguicidas/export/top-importadores-kilolitros", headers=admin_headers, params={"anio": ANIO, **params})
    hojas = _excel(r)
    df = list(hojas.values())[0]
    assert list(df.columns) == ["Importador", "Kilolitros"]
    assert [(a, round(float(b), 2)) for a, b in zip(df["Importador"], df["Kilolitros"])] == _sql_directo(where)
    assert f"{ANIO}" in r.headers["content-disposition"] and "top_importadores_kilolitros" in r.headers["content-disposition"]


def test_boton_del_grafico_por_cif_sigue_igual(client, admin_headers):
    r = client.get("/api/dashboard/plaguicidas/export/top-importadores", headers=admin_headers, params={"anio": ANIO, "origen": ["MEXICO"]})
    df = list(_excel(r).values())[0]
    assert list(df.columns) == ["Importador", "CIF USD"]
    assert [(a, round(float(b), 2)) for a, b in zip(df["Importador"], df["CIF USD"])] == _sql_directo("AND origen IN ('MEXICO')", metrica="cif_USD")


def test_exportar_todo_trae_la_metrica_elegida_y_solo_esa(client, admin_headers):
    base = {"anio": ANIO, "origen": ["CHINA"]}
    por_defecto = _excel(client.get("/api/dashboard/plaguicidas/export-todo", headers=admin_headers, params=base))
    assert "Top importadores" in por_defecto and "Top importadores (Kilolitros)" not in por_defecto
    assert list(por_defecto["Top importadores"].columns) == ["Importador", "CIF USD"]

    kl = _excel(client.get("/api/dashboard/plaguicidas/export-todo", headers=admin_headers, params={**base, "metrica_importadores": "kilolitros"}))
    assert "Top importadores (Kilolitros)" in kl and "Top importadores" not in kl
    df = kl["Top importadores (Kilolitros)"]
    assert [(a, round(float(b), 2)) for a, b in zip(df["Importador"], df["Kilolitros"])] == _sql_directo("AND origen IN ('CHINA')")
    # mismas hojas que antes (una por elemento), solo cambia la de importadores
    assert len(kl) == len(por_defecto)

    explicito = _excel(client.get("/api/dashboard/plaguicidas/export-todo", headers=admin_headers, params={**base, "metrica_importadores": "cif_usd"}))
    assert list(explicito) == list(por_defecto)


def test_exportar_todo_rechaza_una_metrica_invalida(client, admin_headers):
    r = client.get("/api/dashboard/plaguicidas/export-todo", headers=admin_headers, params={"anio": ANIO, "metrica_importadores": "dolares"})
    assert r.status_code == 422


def test_exportar_en_kilolitros_pide_permiso_de_exportacion(client, usuario_headers):
    r = client.get("/api/dashboard/plaguicidas/export/top-importadores-kilolitros", headers=usuario_headers, params={"anio": ANIO})
    assert r.status_code == 403
    r = client.get("/api/dashboard/plaguicidas/export/top-importadores-kilolitros", params={"anio": ANIO})
    assert r.status_code in (401, 403)
