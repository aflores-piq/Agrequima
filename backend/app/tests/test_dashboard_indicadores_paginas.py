"""Indicadores: las 6 páginas que siguen a «Resumen General» (/api/dashboard/indicadores/...).

Usa filas sintéticas en años lejanos (2091) que se borran al terminar. Las tablas de origen (script
30_copias_fieles_indicadores.sql) no existen en la base de pruebas: cada una se crea sola con las columnas que usa la
página y se elimina después; si ya existiera, solo se borran las filas de prueba."""

import re
from datetime import datetime

import pytest
from sqlalchemy import text

from app.core.db import engine
from app.tests.test_dashboard_indicadores import _headers, _usuario_con_acceso  # noqa: F401  (fixtures y ayudas del módulo hermano)

BASE = "/api/dashboard/indicadores"
MARCA = "TEST_PAG_"

DDL = {
    "vw_piq_viaticos": """CREATE TABLE dbo.vw_piq_viaticos (
        Tipo_gasto varchar(500) NULL, proveedor varchar(200) NULL, motivo varchar(500) NULL, documento bigint NULL,
        monto decimal(18,2) NULL, fecha_documento date NULL, nombre_completo varchar(150) NULL, fechainicial date NULL, fechafinal date NULL)""",
    "Carga_DTE": """CREATE TABLE dbo.Carga_DTE (
        fechaemision datetime NULL, tipodte varchar(20) NULL, serie varchar(50) NULL, numero bigint NULL,
        nombre_establecimiento varchar(300) NULL, moneda varchar(10) NULL, estado varchar(30) NULL, monto_total decimal(18,2) NULL)""",
    "vw_piq_indicadores_cuidagro": """CREATE TABLE dbo.vw_piq_indicadores_cuidagro (
        tipo_indicador varchar(200) NULL, cantidad int NULL, Departamento varchar(100) NULL, Municipio varchar(100) NULL,
        Organizacion varchar(200) NULL, cantidadhombres int NULL, cantidadmujeres int NULL, Rango_edad varchar(50) NULL,
        responsable varchar(200) NULL, fechaingreso datetime NULL)""",
    "vw_piq_ecosistemas_cuidagro": """CREATE TABLE dbo.vw_piq_ecosistemas_cuidagro (
        Actividad nvarchar(200) NULL, Cantidad decimal(18,2) NULL, Hombres int NULL, Mujeres int NULL, LitrosAgua decimal(18,2) NULL,
        Kilos decimal(18,2) NULL, Departamento varchar(100) NULL, Municipio varchar(100) NULL, Rango_edad varchar(50) NULL,
        Responsable varchar(200) NULL, FechaInicio date NULL, FechaFin date NULL, FechaIngreso datetime NULL)""",
    "vw_piq_resiliencia_cuidagro": """CREATE TABLE dbo.vw_piq_resiliencia_cuidagro (
        Programa nvarchar(200) NULL, Hombres int NULL, Mujeres int NULL, TotalPersonas int NULL, CantidadHuertos int NULL,
        Metros decimal(18,2) NULL, Departamento varchar(100) NULL, Municipio varchar(100) NULL, Rango_edad varchar(50) NULL,
        Organizacion varchar(200) NULL, FechaIngreso datetime NULL)""",
    "vw_piq_salud_cuidagro": """CREATE TABLE dbo.vw_piq_salud_cuidagro (
        Programa nvarchar(200) NULL, Actividad varchar(300) NULL, Hombres int NULL, Mujeres int NULL, Total int NULL,
        Departamento varchar(100) NULL, Municipio varchar(100) NULL, RangoEdad varchar(50) NULL, FechaIngreso datetime NULL)""",
}

# (tabla, columnas, filas)
FILAS = {
    "vw_piq_viaticos": (
        "fecha_documento, nombre_completo, Tipo_gasto, documento, proveedor, monto",
        [
            ("2091-03-05", "Ana", "Hospedaje", 700001, MARCA + "P1", 100),
            ("2091-03-06", "Beto", "Combustible", 700002, MARCA + "P2", 50),
            ("2091-03-06", "Ana", "Combustible", 700003, MARCA + "P1", 20),
        ],
    ),
    "Carga_DTE": (
        "fechaemision, tipodte, serie, numero, nombre_establecimiento, moneda, estado, monto_total",
        [
            ("2091-03-05 12:30", "FACT", "S1", 700001, MARCA + "E1", "GTQ", "Vigente", 100),
            ("2091-03-06 09:00", "FACT", "S1", 700002, MARCA + "E2", "GTQ", "Vigente", 50),
            ("2091-03-07 10:00", "FACT", "S1", 700099, MARCA + "E3", "GTQ", "Vigente", 30),  # sin viático
            ("2091-04-01 10:00", "FACT", "S1", 700100, MARCA + "E4", "GTQ", "Vigente", 10),
        ],
    ),
    "vw_piq_indicadores_cuidagro": (
        "tipo_indicador, cantidad, Departamento, Municipio, Organizacion, cantidadhombres, cantidadmujeres, responsable, fechaingreso",
        [
            ("Capacitaciones BPA", 15, "Guatemala", "M1", MARCA + "O", 10, 5, "R1", "2091-03-10"),
            ("Academia", 5, "Petén", "M2", MARCA + "O", 2, 3, "R2", "2091-03-11"),
            ("Alianzas nuevas y vigentes", 9, "Guatemala", "M1", MARCA + "O", 0, 0, "R1", "2091-03-12"),
        ],
    ),
    "vw_piq_ecosistemas_cuidagro": (
        "Actividad, Cantidad, Hombres, Mujeres, LitrosAgua, Kilos, Departamento, Municipio, Responsable, FechaIngreso",
        [
            ("Gestión del Agua", 2, 0, 0, 1000, 0, "Zacapa", "M1", "R1", "2091-03-10"),
            ("Jornada de recolección", 0, 0, 0, 0, 300, "Santa Rosa", "M2", "R1", "2091-03-11"),
            ("Charlas institucionales", 0, 6, 4, 0, 0, "Escuintla", "M3", "R2", "2091-03-12"),
        ],
    ),
    "vw_piq_resiliencia_cuidagro": (
        "Programa, Hombres, Mujeres, TotalPersonas, CantidadHuertos, Metros, Departamento, Municipio, Organizacion, FechaIngreso",
        [
            (MARCA + "Programa", 3, 7, 10, 4, 40, "Guatemala", "M1", MARCA + "O", "2091-03-10"),
            (MARCA + "Programa", 0, 5, 5, 1, 10, "Huehuetenango", "M2", MARCA + "O", "2091-03-11"),
        ],
    ),
    "vw_piq_salud_cuidagro": (
        "Programa, Actividad, Hombres, Mujeres, Total, Departamento, Municipio, FechaIngreso",
        [
            (MARCA + "Salud", "Salud y seguridad", 10, 5, 15, "Guatemala", "M1", "2091-03-10"),
            (MARCA + "Salud", "Salud y seguridad", 4, 1, 5, "Petén", "M2", "2091-03-11"),
        ],
    ),
}
# dónde se busca la marca de prueba al borrar (la fecha de las filas sintéticas es 2091)
FECHA = {
    "vw_piq_viaticos": "fecha_documento", "Carga_DTE": "fechaemision", "vw_piq_indicadores_cuidagro": "fechaingreso",
    "vw_piq_ecosistemas_cuidagro": "FechaIngreso", "vw_piq_resiliencia_cuidagro": "FechaIngreso", "vw_piq_salud_cuidagro": "FechaIngreso",
}


@pytest.fixture(scope="module")
def datos_paginas():
    creadas: list[str] = []
    with engine.begin() as conn:
        for tabla, (columnas, filas) in FILAS.items():
            existe = conn.execute(text("SELECT OBJECT_ID(:t)"), {"t": f"dbo.{tabla}"}).scalar()
            if existe and conn.execute(text("SELECT OBJECTPROPERTY(OBJECT_ID(:t), 'IsView')"), {"t": f"dbo.{tabla}"}).scalar():
                pytest.skip(f"dbo.{tabla} es una vista en esta base: la prueba no inserta filas")
            if not existe:
                conn.execute(text(DDL[tabla]))
                creadas.append(tabla)
            nombres = [c.strip() for c in columnas.split(",")]
            marcadores = ", ".join(f":p{i}" for i in range(len(nombres)))
            for fila in filas:
                # las fechas viajan como datetime: con el idioma de la base (dmy) un texto «2091-03-05» en una columna datetime
                # se leería como 3 de mayo
                valores = [datetime.fromisoformat(v) if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?", v) else v for v in fila]
                conn.execute(text(f"INSERT INTO dbo.{tabla} ({columnas}) VALUES ({marcadores})"), {f"p{i}": v for i, v in enumerate(valores)})
    yield
    with engine.begin() as conn:
        for tabla in FILAS:
            if tabla in creadas:
                conn.execute(text(f"DROP TABLE dbo.{tabla}"))
            else:
                conn.execute(text(f"DELETE FROM dbo.{tabla} WHERE YEAR({FECHA[tabla]}) = 2091"))


@pytest.fixture(scope="module")
def con_acceso(client):
    _usuario_con_acceso("test_ind_usuario", "Usuario", 1)
    return _headers(client, "test_ind_usuario")


@pytest.fixture(scope="module")
def sin_acceso(client):
    _usuario_con_acceso("test_ind_sin_acceso", "Usuario", 0)
    return _headers(client, "test_ind_sin_acceso")


RUTAS = [
    ("periodos", {"pagina": "salud"}),
    ("tecnico-tipo-gasto/datos", {"anio": 2091, "mes": 3}),
    ("registros-faltantes/datos", {"anio": 2091, "mes": 3}),
    ("cuidagro/agricultura/datos", {"anio": 2091}),
    ("cuidagro/ecosistemas/datos", {"anio": 2091}),
    ("cuidagro/resiliencia/datos", {"anio": 2091}),
    ("cuidagro/salud/datos", {"anio": 2091}),
]


@pytest.mark.parametrize("ruta,params", RUTAS)
def test_sin_sesion_no_entra(client, ruta, params):
    assert client.get(f"{BASE}/{ruta}", params=params).status_code in (401, 403)


@pytest.mark.parametrize("ruta,params", RUTAS)
def test_sin_acceso_a_indicadores_da_403_sin_nombrar_el_modulo(client, sin_acceso, ruta, params):
    r = client.get(f"{BASE}/{ruta}", params=params, headers=sin_acceso)
    assert r.status_code == 403
    assert "indicador" not in r.json()["detail"].lower()


def test_pagina_de_cuidagro_desconocida_da_422(client, con_acceso):
    assert client.get(f"{BASE}/cuidagro/otra/datos", params={"anio": 2091}, headers=con_acceso).status_code == 422
    assert client.get(f"{BASE}/periodos", params={"pagina": "otra"}, headers=con_acceso).status_code == 422


def test_periodos_cuidagro_abre_en_el_ultimo_anio_y_viaticos_en_el_ultimo_mes(client, con_acceso, datos_paginas):
    r = client.get(f"{BASE}/periodos", params={"pagina": "salud"}, headers=con_acceso).json()
    assert r["por_defecto"] == {"anio": r["anios"][0], "mes": None}
    assert 2091 in r["anios"] and r["anios"] == sorted(r["anios"], reverse=True)
    r = client.get(f"{BASE}/periodos", params={"pagina": "tecnico"}, headers=con_acceso).json()
    assert r["por_defecto"]["mes"] is not None
    assert (2091, 3) in [(m["anio"], m["mes"]) for m in r["meses"]]


def test_tecnico_y_tipo_de_gasto(client, con_acceso, datos_paginas):
    r = client.get(f"{BASE}/tecnico-tipo-gasto/datos", params={"anio": 2091, "mes": 3}, headers=con_acceso)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["titulo"] == "Control Detallado de Viáticos del 01 al 31 de Marzo de 2091"
    assert d["total_viaticos"] == 170
    assert [x["nombre"] for x in d["por_tipo"]] == ["Hospedaje", "Combustible"] and [x["valor"] for x in d["por_tipo"]] == [100, 70]
    assert [x["nombre"] for x in d["por_tecnico"]] == ["Ana", "Beto"] and [x["valor"] for x in d["por_tecnico"]] == [120, 50]
    assert d["tabla"]["totales"] == {"total_factura": 170} and len(d["tabla"]["filas"]) == 3
    assert [c["titulo"] for c in d["tabla"]["columnas"]] == ["Fecha Documento", "Técnico", "Tipo de Gasto", "Motivo", "Total Factura", "Proveedor"]
    assert "Hospedaje" in d["opciones"]["tipos"] and "Beto" in d["opciones"]["tecnicos"]


def test_tecnico_filtra_por_tipo_y_tecnico(client, con_acceso, datos_paginas):
    p = {"anio": 2091, "mes": 3}
    d = client.get(f"{BASE}/tecnico-tipo-gasto/datos", params={**p, "tipos": ["Hospedaje"]}, headers=con_acceso).json()
    assert d["total_viaticos"] == 100
    d = client.get(f"{BASE}/tecnico-tipo-gasto/datos", params={**p, "tecnicos": ["Beto"]}, headers=con_acceso).json()
    assert d["total_viaticos"] == 50 and d["opciones"]["tipos"] == ["Combustible"]
    d = client.get(f"{BASE}/tecnico-tipo-gasto/datos", params={**p, "tipos": ["Combustible"], "tecnicos": ["Ana"]}, headers=con_acceso).json()
    assert d["total_viaticos"] == 20
    # el año completo suma los meses (sin mes)
    assert client.get(f"{BASE}/tecnico-tipo-gasto/datos", params={"anio": 2091}, headers=con_acceso).json()["total_viaticos"] == 170


def test_registros_faltantes_dte_contra_viaticos(client, con_acceso, datos_paginas):
    r = client.get(f"{BASE}/registros-faltantes/datos", params={"anio": 2091, "mes": 3}, headers=con_acceso)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["titulo"] == "Comparativo DTE vs Viáticos del 01 al 31 de Marzo de 2091"
    t = {x["clave"]: x["valor"] for x in d["tarjetas"]}
    assert t == {"total_viaticos": 170, "total_dte": 180, "total_documentos": 3, "documentos_dte": 3}
    assert [x["valor"] for x in d["dona_montos"]] == [180, 170] and [x["valor"] for x in d["dona_documentos"]] == [3, 3]
    filas = d["tabla"]["filas"]
    assert [(f["numero"], f["cargada"], f["resaltada"]) for f in filas] == [(700001, "Sí", False), (700002, "Sí", False), (700099, "No", True)]
    assert filas[0]["numero_viatico"] == 700001 and filas[2]["numero_viatico"] is None
    assert d["tabla"]["totales"] == {"monto": 180}
    assert [c["titulo"] for c in d["tabla"]["columnas"]] == [
        "Fecha", "Tipo", "Serie", "Número ", "Viatico número", "Establecimiento", "Moneda", "Estado", "Monto", "Cargada",
    ]


def test_agricultura_sostenible(client, con_acceso, datos_paginas):
    d = client.get(f"{BASE}/cuidagro/agricultura/datos", params={"anio": 2091}, headers=con_acceso).json()
    assert d["titulo"] == "Resumen de Indicadores Agricultura Sostenible al 31 de Diciembre de 2091"
    t = {x["titulo"]: x["valor"] for x in d["tarjetas"]}
    assert len(d["tarjetas"]) == 11
    # CantidadGlobal = hombres + mujeres del indicador; «Todas» y «Parcela…» no filtran (total global, como el PBIX)
    assert t["Capacitaciones BPA (mercado local)"] == 15 and t["Academia"] == 5 and t["Alianzas nuevas y vigentes"] == 0
    assert t["Todas"] == 20 and t["Parcela Tecnológica demostrativa"] == 20
    assert d["genero"] == {"hombres": 12, "mujeres": 8}
    assert d["tabla"]["totales"] == {"hombres": 12, "mujeres": 8, "total": 29}
    assert [(x["nombre"], x["hombres"], x["mujeres"]) for x in d["participantes"]] == [("Guatemala", 10, 5), ("Petén", 2, 3)]
    assert {x["nombre"] for x in d["mapa"]} == {"Guatemala", "Petén"} and all(x["lat"] and x["lon"] for x in d["mapa"])
    assert d["opciones"]["responsables"] == ["R1", "R2"]


def test_cuidagro_filtros_de_departamento_municipio_y_responsable(client, con_acceso, datos_paginas):
    u = f"{BASE}/cuidagro/agricultura/datos"
    d = client.get(u, params={"anio": 2091, "departamentos": ["Petén"]}, headers=con_acceso).json()
    assert d["genero"] == {"hombres": 2, "mujeres": 3} and d["opciones"]["municipios"] == ["M2"]
    d = client.get(u, params={"anio": 2091, "responsables": ["R1"], "municipios": ["M1"]}, headers=con_acceso).json()
    assert d["genero"] == {"hombres": 10, "mujeres": 5}
    d = client.get(u, params={"anio": 2091, "mes": 7}, headers=con_acceso).json()  # mes sin datos
    assert d["genero"] == {"hombres": 0, "mujeres": 0} and d["tabla"]["filas"] == []


def test_ecosistemas_y_ambiente(client, con_acceso, datos_paginas):
    d = client.get(f"{BASE}/cuidagro/ecosistemas/datos", params={"anio": 2091, "mes": 3}, headers=con_acceso).json()
    assert d["titulo"] == "Resumen de Actividades Ecosistemas y Ambiente al 31 de Marzo de 2091"
    t = {x["titulo"]: x["valor"] for x in d["tarjetas"]}
    assert len(d["tarjetas"]) == 10
    assert (t["Gestión del Agua (Litros)"], t["Gestión del Agua (Cantidad)"], t["Jornada de Recolección"], t["Charlas institucionales"]) == (1000, 2, 300, 10)
    assert (t["Total Litros"], t["Total Kilos"], t["Total Cantidad"], t["Total Personas"]) == (1000, 300, 2, 10)
    assert d["genero"] == {"hombres": 6, "mujeres": 4}
    # participantes: solo departamentos con actividades sin cantidad, litros ni kilos (filtro guardado en el PBIX)
    assert [x["nombre"] for x in d["participantes"]] == ["Escuintla"]
    assert [(x["nombre"], x["valor"]) for x in d["kilos"]] == [("Santa Rosa", 300)]
    assert [(x["nombre"], x["valor"]) for x in d["litros"]] == [("Zacapa", 1000)]
    assert d["tabla"]["totales"]["total"] == 10


def test_resiliencia(client, con_acceso, datos_paginas):
    d = client.get(f"{BASE}/cuidagro/resiliencia/datos", params={"anio": 2091}, headers=con_acceso).json()
    assert d["titulo"] == "Resumen de Actividades Resiliencia al 31 de Diciembre de 2091"
    assert [(x["titulo"], x["valor"]) for x in d["tarjetas"]] == [("Resiliencia (Huertos)", 5), ("Resiliencia (Metros)", 50), ("Resiliencia (Total persona)", 15)]
    assert d["genero"] == {"hombres": 3, "mujeres": 12}
    # «Hombres > 0 y Mujeres > 0»: Huehuetenango (0 hombres) no entra en la gráfica H/M
    assert [x["nombre"] for x in d["participantes"]] == ["Guatemala"]
    assert [(x["nombre"], x["valor"]) for x in d["huertos"]] == [("Guatemala", 4), ("Huehuetenango", 1)]
    assert [(x["nombre"], x["valor"]) for x in d["metros"]] == [("Guatemala", 40), ("Huehuetenango", 10)]
    assert "responsables" not in d["opciones"]


def test_salud(client, con_acceso, datos_paginas):
    d = client.get(f"{BASE}/cuidagro/salud/datos", params={"anio": 2091}, headers=con_acceso).json()
    assert d["titulo"] == "Resumen de Actividades Salud al 31 de Diciembre de 2091"
    assert [(x["titulo"], x["valor"]) for x in d["tarjetas"]] == [("Salud (Total personas)", 20)]
    assert d["genero"] == {"hombres": 14, "mujeres": 6}
    assert d["tabla"]["totales"] == {"hombres": 14, "mujeres": 6, "total": 20} and len(d["tabla"]["filas"]) == 2
    assert [x["nombre"] for x in d["participantes"]] == ["Guatemala", "Petén"]
    # los segmentadores de Salud filtran con campos de Salud
    d = client.get(f"{BASE}/cuidagro/salud/datos", params={"anio": 2091, "departamentos": ["Petén"]}, headers=con_acceso).json()
    assert d["tarjetas"][0]["valor"] == 5


def test_resumen_general_con_el_anio_completo(client, con_acceso, datos_paginas):
    r = client.get(f"{BASE}/resumen-general/tarjetas", params={"anio": 2091}, headers=con_acceso)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["etiqueta_mes"] == "2091" and d["titulo"] == "Resumen General de Viáticos del 01 de Enero al 31 de Diciembre de 2091"
    assert d["tarjetas"][0]["valor"] == 170
