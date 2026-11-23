"""Indicadores: las 6 páginas que siguen a «Resumen General» (copia fiel de las páginas del PBIX
PIQ_AGRAQUIMA_VIATICOS.pbix; medidas DAX en docs/legacy/indicadores/inventario_pbix.md).

  Viáticos:  «Tecnico y tipo de gasto» y «Registros Faltantes de Carga» (vw_piq_viaticos y Carga_DTE)
  CuidAgro:  «Agricultura Sostenible», «Ecosistemas y Ambiente», «Resiliencia» y «Salud»
             (vw_piq_indicadores_cuidagro, vw_piq_ecosistemas_cuidagro, vw_piq_resiliencia_cuidagro, vw_piq_salud_cuidagro)

Solo SELECT. El filtro «Año y Mes» es un mes o el año completo (`mes` = None). Las columnas calculadas del PBIX que no
existen en las copias (Fecha, Departamento_Pais, ClaveNumero) se calculan aquí: Fecha = fecha de ingreso sin hora."""

from __future__ import annotations

import unicodedata
from datetime import date

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.services.dashboard_indicadores import (
    MESES_LETRAS,
    _num,
    _periodo,
    etiqueta_mes,
    titulo_dinamico,
)

# --------------------------------------------------------------------------------------------- utilidades


def _norm(valor: str | None) -> str:
    """Sin tildes, sin espacios sobrantes y en minúsculas (para comparar nombres como lo hace el collation de la base)."""
    if valor is None:
        return ""
    sin = "".join(c for c in unicodedata.normalize("NFD", valor) if unicodedata.category(c) != "Mn")
    return " ".join(sin.lower().split())


def _fecha(valor) -> str | None:
    return valor.isoformat()[:10] if valor is not None else None


def _ejecutar(db: Session, sql: str, params: dict, expandir: list[str] | None = None):
    stmt = text(sql)
    for nombre in expandir or []:
        stmt = stmt.bindparams(bindparam(nombre, expanding=True))
    return db.execute(stmt, params)


def _titulo_al_cierre(anio: int, mes: int | None, prefijo: str) -> str:
    """TituloGeneral_4..7: «<prefijo> al 31 de Diciembre de 2025» (EOMONTH del último mes del período; MiCalendario
    llega hasta el fin del mes actual)."""
    if mes is None:
        hoy = date.today()
        mes_fin = hoy.month if anio == hoy.year else 12
    else:
        mes_fin = mes
    _, hasta = _periodo(anio, mes_fin)
    return f"{prefijo} al {hasta.day:02d} de {MESES_LETRAS[mes_fin - 1]} de {anio}"


def _columnas(*defs: tuple[str, str, str, float]) -> list[dict]:
    """(clave, título exacto del PBIX, tipo, ancho relativo)."""
    return [{"clave": c, "titulo": t, "tipo": tipo, "ancho": a} for c, t, tipo, a in defs]


# --------------------------------------------------------------------------------------------- períodos


def _meses_con_datos(db: Session, sql_fecha: str) -> list[dict]:
    filas = db.execute(
        text(
            f"""
            SELECT YEAR(f) AS anio, MONTH(f) AS mes, COUNT(*) AS filas
            FROM ({sql_fecha}) t WHERE f IS NOT NULL
            GROUP BY YEAR(f), MONTH(f) ORDER BY anio DESC, mes DESC
            """
        )
    ).all()
    return [{"anio": int(f.anio), "mes": int(f.mes), "etiqueta": etiqueta_mes(int(f.anio), int(f.mes)), "filas": int(f.filas)} for f in filas]


FUENTES_FECHA = {
    "tecnico": "SELECT fecha_documento AS f FROM dbo.vw_piq_viaticos",
    "faltantes": "SELECT CAST(fechaemision AS date) AS f FROM dbo.Carga_DTE UNION ALL SELECT fecha_documento FROM dbo.vw_piq_viaticos",
    "agricultura": "SELECT CAST(fechaingreso AS date) AS f FROM dbo.vw_piq_indicadores_cuidagro",
    "ecosistemas": "SELECT CAST(FechaIngreso AS date) AS f FROM dbo.vw_piq_ecosistemas_cuidagro",
    "resiliencia": "SELECT CAST(FechaIngreso AS date) AS f FROM dbo.vw_piq_resiliencia_cuidagro",
    "salud": "SELECT CAST(FechaIngreso AS date) AS f FROM dbo.vw_piq_salud_cuidagro",
}


def periodos(db: Session, pagina: str) -> dict:
    """Meses con datos de la página y el período por defecto: las páginas de Viáticos abren en el último mes con datos
    (en «Registros Faltantes de Carga», el último mes con DTE); las de CuidAgro, en el último año con datos completo."""
    meses = _meses_con_datos(db, FUENTES_FECHA[pagina])
    anios = sorted({m["anio"] for m in meses}, reverse=True)
    por_defecto = None
    if meses:
        if pagina in ("tecnico", "faltantes"):
            if pagina == "faltantes":
                dte = _meses_con_datos(db, "SELECT CAST(fechaemision AS date) AS f FROM dbo.Carga_DTE")
                base = dte[0] if dte else meses[0]
            else:
                base = meses[0]
            por_defecto = {"anio": base["anio"], "mes": base["mes"]}
        else:
            por_defecto = {"anio": anios[0], "mes": None}
    return {"meses": meses, "anios": anios, "por_defecto": por_defecto}


# --------------------------------------------------------------------------------------------- Tecnico y tipo de gasto


def _donde_viaticos(anio: int, mes: int | None, tipos: list[str] | None, tecnicos: list[str] | None, excluir: str | None = None):
    desde, hasta = _periodo(anio, mes)
    sql = ["fecha_documento >= :desde", "fecha_documento <= :hasta"]
    params: dict = {"desde": desde, "hasta": hasta}
    expandir: list[str] = []
    if tipos and excluir != "tipos":
        sql.append("Tipo_gasto IN :tipos")
        params["tipos"] = tipos
        expandir.append("tipos")
    if tecnicos and excluir != "tecnicos":
        sql.append("nombre_completo IN :tecnicos")
        params["tecnicos"] = tecnicos
        expandir.append("tecnicos")
    return " AND ".join(sql), params, expandir


def tecnico_tipo_gasto(db: Session, anio: int, mes: int | None, tipos: list[str] | None, tecnicos: list[str] | None) -> dict:
    """«Tecnico y tipo de gasto»: segmentadores «Tipos de Gasto» y «Técnicos», tarjeta «Total Viáticos», tabla y dos
    gráficas («Total por Tipo de Gasto» y «Total por Técnico»), todo sobre el período y los segmentadores elegidos."""
    donde, params, exp = _donde_viaticos(anio, mes, tipos, tecnicos)

    def agrupar(columna: str) -> list[dict]:
        filas = _ejecutar(
            db,
            f"SELECT {columna} AS nombre, SUM(monto) AS total FROM dbo.vw_piq_viaticos WHERE {donde} "
            f"GROUP BY {columna} ORDER BY SUM(monto) DESC, {columna}",
            params,
            exp,
        ).all()
        return [{"nombre": f.nombre if f.nombre is not None else "(En blanco)", "valor": _num(f.total)} for f in filas]

    total = _ejecutar(db, f"SELECT SUM(monto) FROM dbo.vw_piq_viaticos WHERE {donde}", params, exp).scalar()
    filas = _ejecutar(
        db,
        f"""SELECT fecha_documento, nombre_completo, Tipo_gasto, motivo, proveedor, SUM(monto) AS total_factura
            FROM dbo.vw_piq_viaticos WHERE {donde}
            GROUP BY fecha_documento, nombre_completo, Tipo_gasto, motivo, proveedor
            ORDER BY fecha_documento, nombre_completo, Tipo_gasto, motivo, proveedor""",
        params,
        exp,
    ).all()

    def opciones(columna: str, excluir: str) -> list[str]:
        d, p, e = _donde_viaticos(anio, mes, tipos, tecnicos, excluir)
        r = _ejecutar(db, f"SELECT DISTINCT {columna} AS v FROM dbo.vw_piq_viaticos WHERE {d} AND {columna} IS NOT NULL ORDER BY {columna}", p, e).all()
        return [x.v for x in r]

    return {
        "anio": anio,
        "mes": mes,
        "titulo": titulo_dinamico(anio, mes, "Control Detallado de Viáticos"),
        "total_viaticos": _num(total),
        "opciones": {"tipos": opciones("Tipo_gasto", "tipos"), "tecnicos": opciones("nombre_completo", "tecnicos")},
        "por_tipo": agrupar("Tipo_gasto"),
        "por_tecnico": agrupar("nombre_completo"),
        "tabla": {
            "columnas": _columnas(
                ("fecha_documento", "Fecha Documento", "fecha", 12),
                ("tecnico", "Técnico", "texto", 20),
                ("tipo_gasto", "Tipo de Gasto", "texto", 14),
                ("motivo", "Motivo", "texto", 12),
                ("total_factura", "Total Factura", "decimal", 12),
                ("proveedor", "Proveedor", "texto", 30),
            ),
            "filas": [
                {
                    "fecha_documento": _fecha(f.fecha_documento),
                    "tecnico": f.nombre_completo,
                    "tipo_gasto": f.Tipo_gasto,
                    "motivo": f.motivo,
                    "total_factura": _num(f.total_factura),
                    "proveedor": f.proveedor,
                }
                for f in filas
            ],
            "totales": {"total_factura": _num(total)},
        },
    }


# --------------------------------------------------------------------------------------------- Registros Faltantes de Carga


def registros_faltantes(db: Session, anio: int, mes: int | None) -> dict:
    """«Registros Faltantes de Carga»: DTE (Carga_DTE) contra viáticos.

    Calculos_DTE[TotalCargado] = SUM(monto_total) y [TotalDocumentosCargados] = COUNTROWS de los DTE emitidos en el
    período (la relación Carga_DTE → MiCalendario está inactiva y la DAX filtra por las fechas del período);
    Calculos_Viaticos[TotalGastos] y [TotalDocumentos] son los del período en vw_piq_viaticos.
    Tabla: los DTE emitidos en el período; «Cargada» = Sí si existe un viático con ese número de documento
    (Calculos_DTE[TieneViatico]) y «Viatico número» = Calculos_DTE[NumeroViatico]; las filas «No» van resaltadas
    (Calculos_DTE[ColorFilaDTE] = #FFFF99)."""
    desde, hasta = _periodo(anio, mes)
    p = {"desde": desde, "hasta": hasta}
    v = db.execute(
        text(
            """
            SELECT SUM(monto) AS total,
                   COUNT(DISTINCT documento) + MAX(CASE WHEN documento IS NULL THEN 1 ELSE 0 END) AS documentos
            FROM dbo.vw_piq_viaticos WHERE fecha_documento >= :desde AND fecha_documento <= :hasta
            """
        ),
        p,
    ).first()
    d = db.execute(
        text(
            """
            SELECT SUM(monto_total) AS total, COUNT(*) AS documentos
            FROM dbo.Carga_DTE WHERE fechaemision >= :desde AND fechaemision < DATEADD(day, 1, :hasta)
            """
        ),
        p,
    ).first()
    filas = db.execute(
        text(
            """
            SELECT CAST(d.fechaemision AS date) AS fecha, d.tipodte, d.serie, d.numero, MAX(v.documento) AS numero_viatico,
                   d.nombre_establecimiento, d.moneda, d.estado, SUM(d.monto_total) AS monto
            FROM dbo.Carga_DTE d
            LEFT JOIN (SELECT DISTINCT documento FROM dbo.vw_piq_viaticos WHERE documento IS NOT NULL) v ON v.documento = d.numero
            WHERE d.fechaemision >= :desde AND d.fechaemision < DATEADD(day, 1, :hasta)
            GROUP BY CAST(d.fechaemision AS date), d.tipodte, d.serie, d.numero, d.nombre_establecimiento, d.moneda, d.estado
            ORDER BY CAST(d.fechaemision AS date), d.numero
            """
        ),
        p,
    ).all()
    total_dte = _num(d.total)
    return {
        "anio": anio,
        "mes": mes,
        "titulo": titulo_dinamico(anio, mes, "Comparativo DTE vs Viáticos"),
        "tarjetas": [
            {"clave": "total_viaticos", "titulo": "Total Viáticos", "valor": _num(v.total), "formato": "moneda"},
            {"clave": "total_dte", "titulo": "Total DTE", "valor": total_dte, "formato": "moneda"},
            {"clave": "total_documentos", "titulo": "Total Documentos", "valor": _num(v.documentos), "formato": "entero"},
            {"clave": "documentos_dte", "titulo": "Documentos DTE", "valor": _num(d.documentos), "formato": "entero"},
        ],
        "dona_montos": [
            {"nombre": "Total DTE", "valor": total_dte},
            {"nombre": "Total Viáticos", "valor": _num(v.total)},
        ],
        "dona_documentos": [
            {"nombre": "Documentos DTE", "valor": _num(d.documentos)},
            {"nombre": "Total Documentos", "valor": _num(v.documentos)},
        ],
        "tabla": {
            "columnas": _columnas(
                ("fecha", "Fecha", "fecha", 9),
                ("tipo", "Tipo", "centro", 6),
                ("serie", "Serie", "centro", 11),
                ("numero", "Número ", "numero", 11),
                ("numero_viatico", "Viatico número", "numero", 9),
                ("establecimiento", "Establecimiento", "texto", 27),
                ("moneda", "Moneda", "centro", 6),
                ("estado", "Estado", "centro", 8),
                ("monto", "Monto", "decimal", 8),
                ("cargada", "Cargada", "centro", 7),
            ),
            "filas": [
                {
                    "fecha": _fecha(f.fecha),
                    "tipo": f.tipodte,
                    "serie": f.serie,
                    "numero": f.numero,
                    "numero_viatico": f.numero_viatico,
                    "establecimiento": f.nombre_establecimiento,
                    "moneda": f.moneda,
                    "estado": f.estado,
                    "monto": _num(f.monto),
                    "cargada": "Sí" if f.numero_viatico is not None else "No",
                    "resaltada": f.numero_viatico is None,
                }
                for f in filas
            ],
            "totales": {"monto": round(sum(_num(f.monto) for f in filas), 2)},
        },
    }


# --------------------------------------------------------------------------------------------- CuidAgro

CUID = {
    "agricultura": dict(tabla="vw_piq_indicadores_cuidagro", fecha="fechaingreso", dept="Departamento", muni="Municipio", resp="responsable", h="cantidadhombres", m="cantidadmujeres"),
    "ecosistemas": dict(tabla="vw_piq_ecosistemas_cuidagro", fecha="FechaIngreso", dept="Departamento", muni="Municipio", resp="Responsable", h="Hombres", m="Mujeres"),
    "resiliencia": dict(tabla="vw_piq_resiliencia_cuidagro", fecha="FechaIngreso", dept="Departamento", muni="Municipio", resp=None, h="Hombres", m="Mujeres"),
    "salud": dict(tabla="vw_piq_salud_cuidagro", fecha="FechaIngreso", dept="Departamento", muni="Municipio", resp=None, h="Hombres", m="Mujeres"),
}

# Centros aproximados de los departamentos (lat, lon) para el mapa de burbujas de «Agricultura Sostenible».
CENTROS_DEPARTAMENTO = {
    "alta verapaz": (15.47, -90.15), "baja verapaz": (15.12, -90.30), "chimaltenango": (14.66, -90.82),
    "chiquimula": (14.80, -89.54), "el progreso": (14.93, -89.90), "escuintla": (14.30, -90.78),
    "guatemala": (14.63, -90.51), "huehuetenango": (15.55, -91.50), "izabal": (15.50, -88.90),
    "jalapa": (14.63, -89.99), "jutiapa": (14.28, -89.90), "peten": (16.90, -89.90),
    "quetzaltenango": (14.83, -91.52), "quiche": (15.35, -91.10), "retalhuleu": (14.55, -91.70),
    "sacatepequez": (14.55, -90.73), "san marcos": (15.00, -91.80), "santa rosa": (14.15, -90.30),
    "solola": (14.77, -91.18), "suchitepequez": (14.40, -91.40), "totonicapan": (14.91, -91.36),
    "zacapa": (14.97, -89.53),
}


def _donde_cuid(cfg: dict, anio: int, mes: int | None, filtros: dict, excluir: str | None = None):
    desde, hasta = _periodo(anio, mes)
    sql = [f"CAST({cfg['fecha']} AS date) >= :desde", f"CAST({cfg['fecha']} AS date) <= :hasta"]
    params: dict = {"desde": desde, "hasta": hasta}
    expandir: list[str] = []
    for clave in ("dept", "muni", "resp"):
        col, vals = cfg.get(clave), filtros.get(clave)
        if col and vals and clave != excluir:
            sql.append(f"{col} IN :f_{clave}")
            params[f"f_{clave}"] = vals
            expandir.append(f"f_{clave}")
    return " AND ".join(sql), params, expandir


def _opciones_cuid(db: Session, cfg: dict, anio: int, mes: int | None, filtros: dict) -> dict:
    salida: dict[str, list[str]] = {}
    for clave in ("dept", "muni", "resp"):
        col = cfg.get(clave)
        if not col:
            continue
        d, p, e = _donde_cuid(cfg, anio, mes, filtros, excluir=clave)
        filas = _ejecutar(db, f"SELECT DISTINCT {col} AS v FROM dbo.{cfg['tabla']} WHERE {d} AND {col} IS NOT NULL ORDER BY {col}", p, e).all()
        salida[{"dept": "departamentos", "muni": "municipios", "resp": "responsables"}[clave]] = [x.v for x in filas]
    return salida


def _por_departamento(db: Session, cfg: dict, donde: str, params: dict, exp: list[str], expresiones: dict[str, str], having: str = "") -> list[dict]:
    """Una fila por departamento (sin los vacíos) con las sumas pedidas, de mayor a menor por la primera."""
    cols = ", ".join(f"SUM({e}) AS {n}" for n, e in expresiones.items())
    primera = next(iter(expresiones.values()))
    filas = _ejecutar(
        db,
        f"SELECT {cfg['dept']} AS nombre, {cols} FROM dbo.{cfg['tabla']} WHERE {donde} AND {cfg['dept']} IS NOT NULL "
        f"GROUP BY {cfg['dept']} {having} ORDER BY SUM({primera}) DESC, {cfg['dept']}",
        params,
        exp,
    ).all()
    return [{"nombre": f.nombre, **{n: _num(getattr(f, n)) for n in expresiones}} for f in filas]


def _tabla_cuid(db: Session, cfg: dict, donde: str, params: dict, exp: list[str], dims: list[tuple[str, str]], sumas: list[tuple[str, str]], columnas: list[dict], derivadas: dict | None = None) -> dict:
    """dims = [(clave, expresión SQL agrupada)], sumas = [(clave, expresión dentro de SUM)]; una fila por combinación."""
    sel = ", ".join(f"{e} AS {c}" for c, e in dims) + ", " + ", ".join(f"SUM({e}) AS {c}" for c, e in sumas)
    grp = ", ".join(e for _, e in dims)
    filas = _ejecutar(db, f"SELECT {sel} FROM dbo.{cfg['tabla']} WHERE {donde} GROUP BY {grp} ORDER BY {grp}", params, exp).all()
    salida = []
    for f in filas:
        fila = {}
        for c, _ in dims:
            v = getattr(f, c)
            fila[c] = _fecha(v) if hasattr(v, "isoformat") else v
        for c, _ in sumas:
            fila[c] = _num(getattr(f, c))
        salida.append(fila)
    claves_suma = [c for c, _ in sumas]
    return {
        "columnas": columnas,
        "filas": salida,
        "totales": {c: round(sum(r[c] for r in salida), 2) for c in claves_suma},
    }


def _tarjeta(titulo: str, valor: float, formato: str = "entero") -> dict:
    return {"titulo": titulo, "valor": _num(valor), "formato": formato}


def cuidagro(db: Session, pagina: str, anio: int, mes: int | None, departamentos: list[str] | None, municipios: list[str] | None, responsables: list[str] | None) -> dict:
    cfg = CUID[pagina]
    filtros = {"dept": departamentos, "muni": municipios, "resp": responsables}
    donde, params, exp = _donde_cuid(cfg, anio, mes, filtros)
    h, m = cfg["h"], cfg["m"]
    fecha = f"CAST({cfg['fecha']} AS date)"
    generos = _ejecutar(db, f"SELECT COALESCE(SUM({h}),0) AS h, COALESCE(SUM({m}),0) AS m FROM dbo.{cfg['tabla']} WHERE {donde}", params, exp).first()
    base = {
        "anio": anio,
        "mes": mes,
        "opciones": _opciones_cuid(db, cfg, anio, mes, filtros),
        "genero": {"hombres": _num(generos.h), "mujeres": _num(generos.m)},
    }
    return {"agricultura": _agricultura, "ecosistemas": _ecosistemas, "resiliencia": _resiliencia, "salud": _salud}[pagina](
        db, cfg, base, donde, params, exp, anio, mes, h, m, fecha
    )


def _agricultura(db, cfg, base, donde, params, exp, anio, mes, h, m, fecha):
    # Calculos_Indicadores[CantidadGlobal] = SUM(hombres) + SUM(mujeres), filtrada por tipo_indicador en cada tarjeta.
    filas = _ejecutar(db, f"SELECT tipo_indicador AS tipo, COALESCE(SUM({h}),0) + COALESCE(SUM({m}),0) AS v FROM dbo.{cfg['tabla']} WHERE {donde} GROUP BY tipo_indicador", params, exp).all()
    por_tipo = {_norm(f.tipo): _num(f.v) for f in filas}
    total = sum(por_tipo.values())
    # (título de la tarjeta en el PBIX, valor del filtro tipo_indicador; None = el visual no filtra: total global)
    definicion = [
        ("Alianzas nuevas y vigentes", "Alianzas nuevas y vigentes"),
        ("Capacitaciones BPA (mercado local)", "Capacitaciones BPA"),
        ("Formar personal con competencias laborales", "Formar personal con competencias laborales"),
        ("Academia", "Academia"),
        ("GLOBALG.A.P", "GLOBAL G.A.P."),
        ("Mantenimiento y Calibración de Equipos", "Mantenimiento y calibración de equipos"),
        ("Manejo, Toxicidad y Riesgo", "Manejo, Toxicidad y Riesgo"),
        ("Capacitar sobre UMSPF", "Capacitar sobre UMSPF"),
        ("Promover posicionamiento de CuidAgro y CampoLimpio a nivel Regional", "Promover posicionamiento de CuidAgro y Campo Limpio a nivel Regional"),
        ("Parcela Tecnológica demostrativa", None),
        ("Todas", None),
    ]
    tarjetas = [_tarjeta(t, total if f is None else por_tipo.get(_norm(f), 0.0)) for t, f in definicion]
    tabla = _tabla_cuid(
        db, cfg, donde, params, exp,
        dims=[("fecha", fecha), ("indicador", "tipo_indicador"), ("responsable", "responsable"), ("organizacion", "Organizacion"),
              ("departamento", "Departamento"), ("municipio", "Municipio"), ("rango_edad", "Rango_edad")],
        sumas=[("hombres", h), ("mujeres", m), ("total", "cantidad")],
        columnas=_columnas(
            ("fecha", "Fecha", "fecha", 8), ("indicador", "Indicador", "texto", 17), ("responsable", "Responsable", "texto", 12),
            ("organizacion", "Organizacion", "texto", 17), ("departamento", "Departamento", "texto", 11), ("municipio", "Municipio", "texto", 11),
            ("hombres", "Hombres", "entero", 6), ("mujeres", "Mujeres", "entero", 6), ("total", "Total", "entero", 5), ("rango_edad", "Rango de edad", "texto", 9),
        ),
    )
    hm = _por_departamento(db, cfg, donde, params, exp, {"hombres": h, "mujeres": m})
    mapa = []
    for d in _por_departamento(db, cfg, donde, params, exp, {"valor": f"COALESCE({h},0) + COALESCE({m},0)"}):
        centro = CENTROS_DEPARTAMENTO.get(_norm(d["nombre"]))
        if centro:
            mapa.append({"nombre": d["nombre"], "valor": d["valor"], "lat": centro[0], "lon": centro[1]})
    return {
        **base,
        "titulo": _titulo_al_cierre(anio, mes, "Resumen de Indicadores Agricultura Sostenible"),
        "tarjetas": tarjetas,
        "tabla": tabla,
        "participantes": hm,
        "mapa": mapa,
    }


def _ecosistemas(db, cfg, base, donde, params, exp, anio, mes, h, m, fecha):
    filas = _ejecutar(
        db,
        f"""SELECT Actividad AS a, COALESCE(SUM(Cantidad),0) AS cantidad, COALESCE(SUM(LitrosAgua),0) AS litros,
                   COALESCE(SUM(Kilos),0) AS kilos, COALESCE(SUM(Hombres),0) + COALESCE(SUM(Mujeres),0) AS personas
            FROM dbo.{cfg['tabla']} WHERE {donde} GROUP BY Actividad""",
        params,
        exp,
    ).all()
    por = {_norm(f.a): f for f in filas}
    tot = lambda col: sum(_num(getattr(f, col)) for f in filas)  # noqa: E731

    def valor(actividad: str, col: str) -> float:
        f = por.get(_norm(actividad))
        return _num(getattr(f, col)) if f else 0.0

    tarjetas = [
        _tarjeta("Gestión del Agua (Litros)", valor("Gestión del Agua", "litros")),
        _tarjeta("Gestión del Agua (Cantidad)", valor("Gestión del Agua", "cantidad")),
        _tarjeta("Jornada de Recolección", valor("Jornada de recolección", "kilos")),
        _tarjeta("Incremento Infraestructura de Recolección", valor("Incremento infraestructura de recolección", "cantidad")),
        _tarjeta("Charlas institucionales", valor("Charlas institucionales", "personas")),
        _tarjeta("Gestión de la Huella de Carbono", valor("Gestión huella de carbono", "cantidad")),
        _tarjeta("Total Litros", tot("litros")),
        _tarjeta("Total Kilos", tot("kilos")),
        _tarjeta("Total Cantidad", tot("cantidad")),
        _tarjeta("Total Personas", tot("personas")),
    ]
    tabla = _tabla_cuid(
        db, cfg, donde, params, exp,
        dims=[("fecha", fecha), ("fecha_inicial", "CAST(FechaInicio AS date)"), ("fecha_final", "CAST(FechaFin AS date)"), ("actividad", "Actividad"),
              ("responsable", "Responsable"), ("departamento", "Departamento"), ("municipio", "Municipio"), ("rango_edad", "Rango_edad")],
        sumas=[("hombres", "Hombres"), ("mujeres", "Mujeres"), ("cantidad", "Cantidad"), ("litros", "LitrosAgua"), ("kilos", "Kilos")],
        columnas=_columnas(
            ("fecha", "Fecha", "fecha", 8), ("fecha_inicial", "Fecha inicial", "fecha", 8.5), ("fecha_final", "Fecha final", "fecha", 8),
            ("actividad", "Actividad", "texto", 12), ("responsable", "Responsable", "texto", 7.5), ("departamento", "Departamento", "texto", 9),
            ("municipio", "Municipio", "texto", 7.5), ("hombres", "Hombres", "entero", 6.5), ("mujeres", "Mujeres", "entero", 6.5),
            ("total", "Total", "entero", 4.5), ("cantidad", "Cantidad", "decimal", 6.5), ("litros", "Litros", "decimal", 6.5),
            ("kilos", "Kilos", "decimal", 5), ("rango_edad", "Rango de edad", "texto", 10.5),
        ),
    )
    # «Total» = Calculos_actividades[TotalPersonas] = hombres + mujeres
    for f in tabla["filas"]:
        f["total"] = f["hombres"] + f["mujeres"]
    tabla["totales"]["total"] = tabla["totales"]["hombres"] + tabla["totales"]["mujeres"]
    return {
        **base,
        "titulo": _titulo_al_cierre(anio, mes, "Resumen de Actividades Ecosistemas y Ambiente"),
        "tarjetas": tarjetas,
        "tabla": tabla,
        # filtros guardados en el PBIX: Cantidad <= 0, Litros <= 0 y Kilos <= 0 / Kilos > 0 / Litros > 0
        "participantes": _por_departamento(
            db, cfg, donde, params, exp, {"hombres": "Hombres", "mujeres": "Mujeres"},
            having="HAVING COALESCE(SUM(Cantidad),0) <= 0 AND COALESCE(SUM(LitrosAgua),0) <= 0 AND COALESCE(SUM(Kilos),0) <= 0",
        ),
        "kilos": _por_departamento(db, cfg, donde, params, exp, {"valor": "Kilos"}, having="HAVING SUM(Kilos) > 0"),
        "litros": _por_departamento(db, cfg, donde, params, exp, {"valor": "LitrosAgua"}, having="HAVING SUM(LitrosAgua) > 0"),
    }


def _resiliencia(db, cfg, base, donde, params, exp, anio, mes, h, m, fecha):
    t = _ejecutar(
        db,
        f"""SELECT COALESCE(SUM(CantidadHuertos),0) AS huertos, COALESCE(SUM(Metros),0) AS metros, COALESCE(SUM(TotalPersonas),0) AS personas
            FROM dbo.{cfg['tabla']} WHERE {donde}""",
        params,
        exp,
    ).first()
    tabla = _tabla_cuid(
        db, cfg, donde, params, exp,
        dims=[("fecha", fecha), ("programa", "Programa"), ("organizacion", "Organizacion"), ("departamento", "Departamento"),
              ("municipio", "Municipio"), ("rango_edad", "Rango_edad")],
        sumas=[("hombres", "Hombres"), ("mujeres", "Mujeres"), ("total", "TotalPersonas"), ("huertos", "CantidadHuertos"), ("metros", "Metros")],
        columnas=_columnas(
            ("fecha", "Fecha", "fecha", 9), ("programa", "Programa", "texto", 11), ("organizacion", "Organizacion", "texto", 14),
            ("departamento", "Departamento", "texto", 13), ("municipio", "Municipio", "texto", 13), ("hombres", "Hombres", "entero", 7),
            ("mujeres", "Mujeres", "entero", 7), ("total", "Total", "entero", 6), ("huertos", "Huertos", "entero", 7),
            ("metros", "Metros", "decimal", 7), ("rango_edad", "Rango edad", "texto", 9),
        ),
    )
    return {
        **base,
        "titulo": _titulo_al_cierre(anio, mes, "Resumen de Actividades Resiliencia"),
        "tarjetas": [
            _tarjeta("Resiliencia (Huertos)", t.huertos),
            _tarjeta("Resiliencia (Metros)", t.metros),
            _tarjeta("Resiliencia (Total persona)", t.personas),
        ],
        "tabla": tabla,
        # filtros guardados: Hombres > 0 y Mujeres > 0 / Huertos > 0; «Metros» trae un filtro de otra tabla que no filtra nada
        "participantes": _por_departamento(db, cfg, donde, params, exp, {"hombres": "Hombres", "mujeres": "Mujeres"}, having="HAVING SUM(Hombres) > 0 AND SUM(Mujeres) > 0"),
        "huertos": _por_departamento(db, cfg, donde, params, exp, {"valor": "CantidadHuertos"}, having="HAVING SUM(CantidadHuertos) > 0"),
        "metros": _por_departamento(db, cfg, donde, params, exp, {"valor": "Metros"}),
    }


def _salud(db, cfg, base, donde, params, exp, anio, mes, h, m, fecha):
    total = _ejecutar(db, f"SELECT COALESCE(SUM(Total),0) FROM dbo.{cfg['tabla']} WHERE {donde}", params, exp).scalar()
    tabla = _tabla_cuid(
        db, cfg, donde, params, exp,
        dims=[("actividad", "Actividad"), ("programa", "Programa"), ("departamento", "Departamento"), ("municipio", "Municipio"), ("rango_edad", "RangoEdad")],
        sumas=[("hombres", "Hombres"), ("mujeres", "Mujeres"), ("total", "Total")],
        columnas=_columnas(
            ("actividad", "Actividad", "texto", 30), ("programa", "Programa", "texto", 9), ("departamento", "Departamento", "texto", 14),
            ("municipio", "Municipio", "texto", 16), ("hombres", "Hombres", "entero", 7), ("mujeres", "Mujeres", "entero", 7),
            ("total", "Total", "entero", 6), ("rango_edad", "Rango de edad", "texto", 11),
        ),
    )
    return {
        **base,
        "titulo": _titulo_al_cierre(anio, mes, "Resumen de Actividades Salud"),
        "tarjetas": [_tarjeta("Salud (Total personas)", total)],
        "tabla": tabla,
        "participantes": _por_departamento(db, cfg, donde, params, exp, {"hombres": "Hombres", "mujeres": "Mujeres"}),
    }
