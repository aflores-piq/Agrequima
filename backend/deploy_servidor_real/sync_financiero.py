"""Sincronización nocturna de PIQ_IA: módulos FINANCIERO (8 vistas de CONTACC) e INDICADORES (6 tablas
de la base Agrequima del mismo servidor del cliente). Una sola corrida, una sola tarea programada
(2:00 a. m.), un solo log, pero cada módulo es INDEPENDIENTE: si una tabla de Indicadores falla (o su
configuración está incompleta), Financiero se copia igual y viceversa; cada objeto además es
independiente de los demás de su módulo.

  Base Agrequima (6): vw_piq_viaticos, Carga_DTE, vw_piq_indicadores_cuidagro,
                      vw_piq_ecosistemas_cuidagro, vw_piq_resiliencia_cuidagro,
                      vw_piq_salud_cuidagro
  Copias fieles en PIQ_IA: 30_copias_fieles_indicadores.sql (mismo nombre, campos, orden y tipos).
  Misma mecánica que Financiero (staging, reemplazo en UNA transacción, no reemplaza si el origen trae
  0 filas, reintentos). Al terminar bien las 6 deja dbo.SyncEstado Proceso='Indicadores'.

FINANCIERO: copia COMPLETA de las 8
vistas de CONTACC del servidor del cliente (10.10.0.6,65280) a sus copias
fieles en PIQ_IA (mismo nombre, mismos campos, mismo orden -- ver
17_copias_fieles_financiero.sql). Las pantallas del Financiero leen esas
copias a través de las vistas de 18_vistas_financiero.sql.

  Base CONTACC (8): vw_piq_balance_saldos, vw_piq_balance_general,
                    vw_catalogo_cuentas, vw_piq_centrosdecosto,
                    vw_piq_presupuestos, vw_piq_asociados_cuota,
                    vw_piq_cheques_circulacion, vw_piq_saldos_bancos

SaldoBancario y OtroIngreso NO forman parte de esta sincronización: el
cliente manda esos datos por Excel y se cargan SOLO desde la pantalla de
cargas del sistema. Este script no las conoce ni las toca (ni se conecta
a la base Agrequima del cliente).

POR QUÉ UN SCRIPT APARTE de sync_piq_ia.py: ese script espeja
Importacion/Nutrientes/catálogos con un mecanismo distinto (refleja el
esquema con SQLAlchemy y lo crea si falta). Acá la estructura es FIJA y
conocida (copias fieles del CSV del cliente), hace falta cargar sin dejar
nunca una tabla vacía o a medias, registrar un log diario con filas por
tabla y devolver un código de salida útil para el Programador de tareas.
Mezclarlo con el otro habría complicado ambos.

CÓMO NUNCA DEJA UNA TABLA A MEDIAS: para cada objeto lee TODO el origen a
una tabla de staging (dbo.stg_sync_<objeto>) de la base de destino; recién
cuando la lectura terminó completa y sin errores, y la cantidad de filas
coincide, hace DELETE + INSERT desde el staging sobre la copia real y COMMIT
-- el reemplazo va en UNA sola transacción. Si algo falla en cualquier punto
(conexión caída, error de estructura, error de inserción), la transacción
se revierte y la tabla conserva los datos del día anterior. Si un objeto falla, los demás siguen.
Si el origen devuelve 0 filas y la copia tenía datos, NO la reemplaza
(casi seguro es un problema del origen, no que realmente no haya datos).

NO TOCA: Importacion, Nutrientes, catálogos de nomenclatura/agrupadores,
CatalogoAgrupadorCuentas, Usuarios, Roles, SaldoBancario, OtroIngreso ni
nada que se cargue por Excel o por la pantalla de cargas.

Configuración (todo por variables de entorno / archivo .env, nunca en el
código). Busca el .env en: SYNC_ENV_FILE (si está definida), la carpeta
de este script, su carpeta padre y la anterior (en el servidor real, el
.env de la raíz C:\\Pronostiq\\Agrequima-pronostiq\\.env).

  Destino (las MISMAS que ya usa el backend):
    DB_SERVER, DB_NAME, DB_USER, DB_PASSWORD, ODBC_DRIVER
  Origen CONTACC:
    SYNC_CONTACC_DB_SERVER   ej. 10.10.0.6,65280
    SYNC_CONTACC_DB_NAME     (opcional, default CONTACC)
    SYNC_CONTACC_DB_USER
    SYNC_CONTACC_DB_PASSWORD
  Origen INDICADORES (mismo servidor que CONTACC: SYNC_CONTACC_DB_SERVER):
    SYNC_INDICADORES_DB_NAME      (opcional, default Agrequima)
    SYNC_INDICADORES_DB_USER      (opcional; si no se da, se usa SYNC_CONTACC_DB_USER)
    SYNC_INDICADORES_DB_PASSWORD  (con USER; si no se da USER, se usa la de CONTACC)
  Opcionales (valen para los dos módulos):
    SYNC_FINANCIERO_LOG_DIR       carpeta del log (default: ..\\logs)
    SYNC_FINANCIERO_REINTENTOS    intentos por objeto (default 2)
    SYNC_FINANCIERO_ESPERA_SEG    espera entre intentos (default 60)

Uso:
    python sync_financiero.py                  (las 8 vistas de Financiero y las 6 tablas de Indicadores)
    python sync_financiero.py --modulo indicadores   (solo las 6 de Indicadores; también: financiero)
    python sync_financiero.py --solo vw_piq_presupuestos,vw_piq_saldos_bancos
    python sync_financiero.py --probar         (solo prueba la conexión a CONTACC y que se
                                                puedan leer las 8 vistas; no copia nada)
    python sync_financiero.py --probar-completo  (lo anterior + conexión a PIQ_IA y estructura de las copias)

Código de salida: 0 = todo OK; 1 = falló al menos un objeto;
2 = error de configuración (falta alguna variable).
"""

import datetime
import logging
import os
import sys
import time
import traceback
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

CARPETA_SCRIPT = Path(__file__).resolve().parent

# Script SQL que crea las copias de cada módulo (para el mensaje cuando falta una tabla en PIQ_IA).
GUION_FINANCIERO = "17_copias_fieles_financiero.sql"
GUION_INDICADORES = "30_copias_fieles_indicadores.sql"

# --- Estructura esperada de las 8 vistas de CONTACC (generada desde ---
# --- docs/legacy/financiero/estructura_vistas_cliente.csv)  ---
# (objeto, [(campo, tipo SQL, acepta_nulos), ...]). El destino tiene el mismo
# nombre que la vista de origen, en el esquema dbo.
OBJETOS = [
    ("vw_piq_balance_saldos", [
        ("emp_nit", "VARCHAR(20)", False),
        ("Cta_Codigo", "VARCHAR(20)", False),
        ("Cta_Descripcion", "VARCHAR(100)", False),
        ("Sal_Ano", "SMALLINT", False),
        ("Sal_Mes", "SMALLINT", False),
        ("Debitos", "MONEY", True),
        ("Creditos", "MONEY", True),
        ("Saldo", "MONEY", True),
        ("Cod_Centro", "VARCHAR(20)", False),
    ]),
    ("vw_piq_balance_general", [
        ("emp_nit", "VARCHAR(20)", True),
        ("Cod_n1", "VARCHAR(20)", True),
        ("Nom_n1", "VARCHAR(100)", True),
        ("cod_n5", "VARCHAR(20)", True),
        ("nom_n5", "VARCHAR(100)", True),
        ("Sal_Ano", "SMALLINT", False),
        ("Sal_Mes", "SMALLINT", True),
        ("Debitos", "MONEY", True),
        ("Creditos", "MONEY", True),
        ("Saldo", "MONEY", True),
        ("Inicial", "INT", False),
    ]),
    ("vw_catalogo_cuentas", [
        ("cta_nivel", "TINYINT", True),
        ("Codigo_N1", "VARCHAR(20)", False),
        ("Nombre_n1", "VARCHAR(100)", False),
        ("Codigo_N5", "VARCHAR(20)", True),
        ("Nombre_N5", "VARCHAR(100)", True),
    ]),
    ("vw_piq_centrosdecosto", [
        ("emp_nit", "VARCHAR(20)", False),
        ("Cod_centro", "VARCHAR(20)", False),
        ("Des_centro", "VARCHAR(40)", True),
        ("nivel", "TINYINT", True),
        ("CC_Grupo1", "VARCHAR(20)", True),
    ]),
    ("vw_piq_presupuestos", [
        ("emp_nit", "VARCHAR(20)", False),
        ("par_ano", "SMALLINT", False),
        ("par_mes", "SMALLINT", False),
        ("cta_codigo", "NVARCHAR(20)", False),
        ("pre_presupuesto", "MONEY", True),
        ("cod_centro", "VARCHAR(20)", False),
    ]),
    ("vw_piq_asociados_cuota", [
        ("emp_nit", "VARCHAR(20)", True),
        ("Sal_Ano", "SMALLINT", False),
        ("cod_n5", "VARCHAR(20)", True),
        ("nom_n5", "VARCHAR(100)", True),
        ("grupo", "VARCHAR(1)", True),
        ("nombre_mostrar", "VARCHAR(25)", True),
        ("cuota", "MONEY", True),
    ]),
    ("vw_piq_cheques_circulacion", [
        ("ban_codigo", "VARCHAR(10)", False),
        ("cta_numero", "VARCHAR(30)", True),
        ("cta_nombre", "VARCHAR(50)", True),
        ("Cta_Codigo", "VARCHAR(20)", True),
        ("par_ano", "SMALLINT", False),
        ("par_mes", "SMALLINT", False),
        ("doc_numero", "VARCHAR(20)", False),
        ("doc_fecha", "DATETIME", True),
        ("doc_fchcobro", "DATETIME", True),
        ("doc_nombre", "VARCHAR(100)", True),
        ("doc_motivo", "VARCHAR(250)", False),
        ("doc_monto", "MONEY", True),
    ]),
    ("vw_piq_saldos_bancos", [
        ("ban_codigo", "VARCHAR(10)", False),
        ("Sal_Mes", "INT", False),
        ("Sal_Ano", "INT", False),
        ("InicialL", "MONEY", True),
        ("EntradasL", "MONEY", True),
        ("SalidasL", "MONEY", True),
        ("FinalL", "MONEY", True),
    ]),
]


# --- Estructura esperada de las 6 tablas/vistas de Indicadores en la base Agrequima del cliente ---
# --- (la MISMA de 30_copias_fieles_indicadores.sql; en el origen las 5 vw_piq_* son vistas y  ---
# --- Carga_DTE es una tabla; el destino tiene en PIQ_IA el mismo nombre, en el esquema dbo).  ---
OBJETOS_INDICADORES = [
    ("vw_piq_viaticos", [
        ("gastodetalleid", "BIGINT", True),
        ("gastoid", "INT", True),
        ("Tipo_gasto", "VARCHAR(500)", True),
        ("nitproveedor", "VARCHAR(30)", True),
        ("proveedor", "VARCHAR(200)", True),
        ("observacion", "VARCHAR(600)", True),
        ("tipomotivoid", "INT", True),
        ("motivo", "VARCHAR(500)", True),
        ("serie", "VARCHAR(80)", True),
        ("documento", "BIGINT", True),
        ("monto", "DECIMAL(18,2)", True),
        ("url_foto", "VARCHAR(200)", True),
        ("fecha_documento", "DATE", True),
        ("fecha_ingreso", "DATETIME", True),
        ("userid", "INT", True),
        ("nombre_completo", "VARCHAR(150)", True),
        ("fechainicial", "DATE", True),
        ("fechafinal", "DATE", True),
    ]),
    ("Carga_DTE", [
        ("dteid", "BIGINT", False),
        ("fechaemision", "DATETIME", True),
        ("numeroautorizacion", "VARCHAR(100)", True),
        ("tipodte", "VARCHAR(30)", True),
        ("serie", "VARCHAR(100)", True),
        ("numero", "BIGINT", True),
        ("nit_emisor", "VARCHAR(30)", True),
        ("nombrecompleto_emisor", "VARCHAR(350)", True),
        ("codigo_establecimiento", "VARCHAR(20)", True),
        ("nombre_establecimiento", "VARCHAR(350)", True),
        ("id_receptor", "VARCHAR(50)", True),
        ("nombre_receptor", "VARCHAR(350)", True),
        ("nit_certificador", "VARCHAR(30)", True),
        ("nombre_certificador", "VARCHAR(350)", True),
        ("moneda", "VARCHAR(10)", True),
        ("monto_total", "DECIMAL(18,4)", True),
        ("estado", "VARCHAR(20)", True),
        ("marca_anulado", "VARCHAR(20)", True),
        ("fecha_anulacion", "DATETIME", True),
        ("iva", "DECIMAL(18,2)", True),
        ("petroleo_impuesto", "DECIMAL(18,2)", True),
        ("turismo_hopedaje_impuesto", "DECIMAL(18,2)", True),
        ("turismo_pasaje_impuesto", "DECIMAL(18,2)", True),
        ("timbre_prensa", "DECIMAL(18,2)", True),
        ("nomberos_impuesto", "DECIMAL(18,2)", True),
        ("tasa_municipal", "DECIMAL(18,2)", True),
        ("bebidas_alcoholicos_impuesto", "DECIMAL(18,2)", True),
        ("tabaco_impuesto", "DECIMAL(18,2)", True),
        ("cemento_impuesto", "DECIMAL(18,2)", True),
        ("bebidas_noalcoholicos_impuesto", "DECIMAL(18,2)", True),
        ("tarifa_portuaria", "DECIMAL(18,2)", True),
        ("fecha_carga", "DATETIME", True),
        ("userid", "INT", True),
    ]),
    ("vw_piq_indicadores_cuidagro", [
        ("agriculturaSostenibleid", "BIGINT", False),
        ("tipo_indicador", "VARCHAR(68)", True),
        ("tipo_alianza", "VARCHAR(12)", False),
        ("cantidad", "INT", True),
        ("aliado", "VARCHAR(300)", True),
        ("Departamento", "VARCHAR(250)", True),
        ("Municipio", "VARCHAR(250)", True),
        ("Organizacion", "VARCHAR(250)", True),
        ("cantidadhombres", "INT", True),
        ("cantidadmujeres", "INT", True),
        ("Rango_edad", "VARCHAR(250)", True),
        ("observaciones", "VARCHAR(500)", True),
        ("responsable", "VARCHAR(300)", True),
        ("telefono", "VARCHAR(30)", True),
        ("Dirigido_a", "VARCHAR(250)", True),
        ("tema", "VARCHAR(250)", True),
        ("Disciplina", "VARCHAR(250)", True),
        ("Tipo_equipo", "VARCHAR(250)", True),
        ("fotoagenda_url", "VARCHAR(300)", True),
        ("fotoevento_url", "VARCHAR(300)", True),
        ("Region", "VARCHAR(250)", True),
        ("parcela", "VARCHAR(300)", True),
        ("beneficiario", "VARCHAR(300)", True),
        ("hectarea", "DECIMAL(15,2)", True),
        ("fotoparcela_url", "VARCHAR(300)", True),
        ("longitud", "VARCHAR(30)", True),
        ("latitud", "VARCHAR(30)", True),
        ("Estado_ind", "INT", True),
        ("Usuario", "VARCHAR(150)", True),
        ("fechaingreso", "DATETIME", True),
        ("Cultivo", "VARCHAR(250)", True),
        ("Estado_cultivo", "INT", True),
    ]),
    ("vw_piq_ecosistemas_cuidagro", [
        ("IdActividad", "BIGINT", False),
        ("Programa", "NVARCHAR(22)", False),
        ("Actividad", "NVARCHAR(41)", False),
        ("Cantidad", "DECIMAL(15,2)", True),
        ("Hombres", "INT", True),
        ("Mujeres", "INT", True),
        ("LitrosAgua", "DECIMAL(15,2)", True),
        ("Kilos", "DECIMAL(15,2)", True),
        ("Departamento", "VARCHAR(250)", True),
        ("Municipio", "VARCHAR(250)", True),
        ("Rango_edad", "VARCHAR(250)", True),
        ("Tema", "VARCHAR(250)", True),
        ("Responsable", "VARCHAR(200)", True),
        ("Organizacion", "VARCHAR(400)", True),
        ("FechaInicio", "DATE", True),
        ("FechaFin", "DATE", True),
        ("longitud", "VARCHAR(40)", True),
        ("latitud", "VARCHAR(40)", True),
        ("Usuario", "VARCHAR(150)", True),
        ("FechaIngreso", "DATETIME", True),
        ("FechaMod", "DATETIME", True),
    ]),
    ("vw_piq_resiliencia_cuidagro", [
        ("IdActividad", "BIGINT", False),
        ("Programa", "NVARCHAR(11)", False),
        ("Hombres", "INT", True),
        ("Mujeres", "INT", True),
        ("TotalPersonas", "INT", True),
        ("CantidadHuertos", "INT", True),
        ("Metros", "DECIMAL(15,2)", True),
        ("Departamento", "VARCHAR(250)", True),
        ("Municipio", "VARCHAR(250)", True),
        ("Rango_edad", "VARCHAR(250)", True),
        ("Organizacion", "VARCHAR(250)", True),
        ("longitud", "VARCHAR(40)", True),
        ("latitud", "VARCHAR(40)", True),
        ("Usuario", "VARCHAR(150)", True),
        ("FechaIngreso", "DATETIME", True),
        ("FechaMod", "DATETIME", True),
    ]),
    ("vw_piq_salud_cuidagro", [
        ("IdActividad", "BIGINT", False),
        ("Programa", "NVARCHAR(5)", False),
        ("Actividad", "VARCHAR(250)", True),
        ("Hombres", "INT", False),
        ("Mujeres", "INT", False),
        ("Total", "INT", True),
        ("Departamento", "VARCHAR(250)", True),
        ("Municipio", "VARCHAR(250)", True),
        ("Lugar", "VARCHAR(300)", True),
        ("contacto", "VARCHAR(300)", True),
        ("telefono", "VARCHAR(300)", True),
        ("RangoEdad", "VARCHAR(250)", True),
        ("longitud", "VARCHAR(40)", True),
        ("latitud", "VARCHAR(40)", True),
        ("Usuario", "VARCHAR(150)", True),
        ("FechaIngreso", "DATETIME", True),
    ]),
]


class ErrorNoReintentable(Exception):
    """Error que repetir no arregla (estructura distinta, origen vacío...)."""


def _cargar_env() -> None:
    candidatos = []
    explicito = os.environ.get("SYNC_ENV_FILE")
    if explicito:
        candidatos.append(Path(explicito))
    for carpeta in (CARPETA_SCRIPT, CARPETA_SCRIPT.parent, CARPETA_SCRIPT.parent.parent):
        candidatos.append(carpeta / ".env")
    for ruta in candidatos:
        if ruta.exists():
            load_dotenv(ruta)  # no pisa variables ya definidas: el primero que la define gana


def _env(nombre: str, defecto: str | None = None) -> str | None:
    valor = os.environ.get(nombre)
    return valor.strip() if valor and valor.strip() else defecto


def _odbc_valor(valor: str) -> str:
    return "{" + valor.replace("}", "}}") + "}"


def _cadena_conexion(server: str, base: str, usuario: str | None, password: str | None) -> str:
    driver = _env("ODBC_DRIVER", "ODBC Driver 17 for SQL Server")
    partes = [f"DRIVER={{{driver}}}", f"SERVER={server}", f"DATABASE={base}", "TrustServerCertificate=yes"]
    if usuario:
        partes += [f"UID={_odbc_valor(usuario)}", f"PWD={_odbc_valor(password or '')}"]
    else:
        partes.append("Trusted_Connection=yes")
    return ";".join(partes)


def _config_destino() -> dict:
    faltan = [v for v in ("DB_SERVER", "DB_NAME") if not _env(v)]
    if faltan:
        raise RuntimeError(f"Faltan variables del destino en el .env: {', '.join(faltan)}")
    return dict(server=_env("DB_SERVER"), base=_env("DB_NAME"), usuario=_env("DB_USER"), password=_env("DB_PASSWORD"))


def _config_origen() -> dict:
    faltan = [v for v in ("SYNC_CONTACC_DB_SERVER", "SYNC_CONTACC_DB_USER", "SYNC_CONTACC_DB_PASSWORD") if not _env(v)]
    if faltan:
        raise RuntimeError(f"Faltan variables del origen en el .env: {', '.join(faltan)}")
    return dict(
        server=_env("SYNC_CONTACC_DB_SERVER"), base=_env("SYNC_CONTACC_DB_NAME", "CONTACC"),
        usuario=_env("SYNC_CONTACC_DB_USER"), password=_env("SYNC_CONTACC_DB_PASSWORD"),
    )


def _config_origen_indicadores() -> dict:
    """Origen de Indicadores: la base Agrequima del MISMO servidor que CONTACC. Usuario y contraseña propios
    (SYNC_INDICADORES_DB_USER / _PASSWORD) o, si no se dan, los de CONTACC."""
    servidor = _env("SYNC_CONTACC_DB_SERVER")
    usuario = _env("SYNC_INDICADORES_DB_USER")
    password = _env("SYNC_INDICADORES_DB_PASSWORD")
    if usuario and not password:
        raise RuntimeError("Falta SYNC_INDICADORES_DB_PASSWORD (se dio SYNC_INDICADORES_DB_USER sin contraseña).")
    if password and not usuario:
        raise RuntimeError("Falta SYNC_INDICADORES_DB_USER (se dio SYNC_INDICADORES_DB_PASSWORD sin usuario).")
    if not usuario:
        usuario, password = _env("SYNC_CONTACC_DB_USER"), _env("SYNC_CONTACC_DB_PASSWORD")
    faltan = []
    if not servidor:
        faltan.append("SYNC_CONTACC_DB_SERVER")
    if not usuario:
        faltan.append("SYNC_INDICADORES_DB_USER (o SYNC_CONTACC_DB_USER)")
    if not password:
        faltan.append("SYNC_INDICADORES_DB_PASSWORD (o SYNC_CONTACC_DB_PASSWORD)")
    if faltan:
        raise RuntimeError(f"Faltan variables del origen en el .env: {', '.join(faltan)}")
    return dict(server=servidor, base=_env("SYNC_INDICADORES_DB_NAME", "Agrequima"), usuario=usuario, password=password)


# Módulos que sincroniza este script. Son independientes entre sí (configuración, errores y SyncEstado propios).
MODULOS = [
    dict(nombre="Financiero", objetos=OBJETOS, config=_config_origen, guion=GUION_FINANCIERO, etiqueta="ORIGEN CONTACC"),
    dict(nombre="Indicadores", objetos=OBJETOS_INDICADORES, config=_config_origen_indicadores, guion=GUION_INDICADORES,
         etiqueta="ORIGEN AGREQUIMA"),
]


class _ConsolaSegura(logging.StreamHandler):
    """La consola puede no existir o estar cerrada (tarea programada sin sesión, tubería cortada):
    un error al escribir ahí NO debe afectar la sincronización ni el log a archivo."""

    def handleError(self, record):
        pass


def _configurar_log() -> logging.Logger:
    carpeta = Path(_env("SYNC_FINANCIERO_LOG_DIR") or (CARPETA_SCRIPT.parent / "logs"))
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"sync_financiero_{datetime.date.today():%Y%m%d}.log"
    logger = logging.getLogger("sync_financiero")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formato = logging.Formatter("%(asctime)s %(levelname)-5s %(message)s", "%Y-%m-%d %H:%M:%S")
    archivo = logging.FileHandler(ruta, encoding="utf-8")
    archivo.setFormatter(formato)
    logger.addHandler(archivo)
    consola = _ConsolaSegura(sys.stdout)
    consola.setFormatter(formato)
    logger.addHandler(consola)
    logger.info("Log: %s", ruta)
    return logger


def _tipo_canonico(data_type, largo, precision, escala) -> str:
    t = data_type.lower()
    if t in ("varchar", "nvarchar", "char", "nchar"):
        return f"{t.upper()}({'MAX' if largo == -1 else largo})"
    if t in ("decimal", "numeric"):
        return f"{t.upper()}({precision},{escala})"
    return t.upper()


def _verificar_estructura_destino(cur, objeto: str, columnas: list, guion: str = GUION_FINANCIERO) -> None:
    cur.execute(
        "SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION, NUMERIC_SCALE, IS_NULLABLE "
        "FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
        objeto,
    )
    reales = [(r[0], _tipo_canonico(r[1], r[2], r[3], r[4]), r[5] == "YES") for r in cur.fetchall()]
    if not reales:
        raise ErrorNoReintentable(
            f"No existe dbo.{objeto} en PIQ_IA. Falta correr {guion}."
        )
    esperadas = [(c, t, n) for c, t, n in columnas]
    if reales != esperadas:
        detalle = []
        for i in range(max(len(reales), len(esperadas))):
            r = reales[i] if i < len(reales) else None
            e = esperadas[i] if i < len(esperadas) else None
            if r != e:
                detalle.append(f"  posición {i + 1}: en PIQ_IA={r} / esperado={e}")
        raise ErrorNoReintentable(
            f"La estructura de dbo.{objeto} en PIQ_IA no es la esperada (¿se corrió {guion}?):\n"
            + "\n".join(detalle[:10])
        )


def _lista_columnas(columnas: list) -> str:
    return ", ".join(f"[{c}]" for c, _, _ in columnas)


def _intento(objeto: str, columnas: list, destino: dict, origen: dict, log: logging.Logger, guion: str = GUION_FINANCIERO):
    """Un intento completo de sincronizar UN objeto. Devuelve (leidas, cargadas).

    Fase 1 (autocommit): lee TODO el origen a una tabla de staging real
    (dbo.stg_sync_<objeto>) en la base de destino. Nadie lee esa tabla; si
    falla acá, la copia real ni se tocó.
    Fase 2 (UNA transacción): DELETE + INSERT desde el staging sobre la copia
    real, verifica la cantidad de filas y recién ahí COMMIT.
    (Se usa una tabla real y no una #temporal porque pyodbc necesita
    "describir" la tabla destino de los INSERT masivos y no ve las #temporales.)"""
    lista = _lista_columnas(columnas)
    stg = f"stg_sync_{objeto}"
    conn_origen = conn_destino = None
    try:
        conn_destino = pyodbc.connect(_cadena_conexion(**destino), timeout=15, autocommit=True)
        conn_destino.timeout = 900
        cur_d = conn_destino.cursor()
        _verificar_estructura_destino(cur_d, objeto, columnas, guion)
        filas_antes = cur_d.execute(f"SELECT COUNT(*) FROM dbo.[{objeto}]").fetchone()[0]

        conn_origen = pyodbc.connect(_cadena_conexion(**origen), timeout=15, autocommit=True)
        conn_origen.timeout = 900
        cur_o = conn_origen.cursor()

        # --- Fase 1: leer TODO el origen al staging ---
        cur_d.execute(f"IF OBJECT_ID('dbo.{stg}', 'U') IS NOT NULL DROP TABLE dbo.[{stg}]")
        cur_d.execute(f"SELECT TOP 0 {lista} INTO dbo.[{stg}] FROM dbo.[{objeto}]")
        insertar = f"INSERT INTO dbo.[{stg}] ({lista}) VALUES ({', '.join('?' for _ in columnas)})"
        cur_d.fast_executemany = True

        cur_o.execute(f"SELECT {lista} FROM dbo.[{objeto}]")
        leidas = 0
        while True:
            bloque = cur_o.fetchmany(5000)
            if not bloque:
                break
            cur_d.executemany(insertar, [tuple(fila) for fila in bloque])
            leidas += len(bloque)
        cur_d.fast_executemany = False

        # La lectura terminó completa: recién ahora se valida.
        en_stg = cur_d.execute(f"SELECT COUNT(*) FROM dbo.[{stg}]").fetchone()[0]
        if en_stg != leidas:
            raise RuntimeError(f"Se leyeron {leidas} filas del origen pero quedaron {en_stg} en el staging.")
        total_origen = cur_o.execute(f"SELECT COUNT(*) FROM dbo.[{objeto}]").fetchone()[0]
        if total_origen != leidas:
            log.warning(
                "[%s] el origen tiene %d filas ahora pero se leyeron %d (el origen cambió durante la lectura).",
                objeto, total_origen, leidas,
            )
        if leidas == 0 and filas_antes > 0:
            raise ErrorNoReintentable(
                f"El origen devolvió 0 filas pero la copia tenía {filas_antes}. No se reemplazó "
                f"(se conservan los datos anteriores); revisar el origen."
            )

        # --- Fase 2: reemplazo en UNA transacción ---
        conn_destino.autocommit = False
        try:
            cur_d.execute("SET XACT_ABORT ON")
            cur_d.execute(f"DELETE FROM dbo.[{objeto}]")
            cur_d.execute(f"INSERT INTO dbo.[{objeto}] ({lista}) SELECT {lista} FROM dbo.[{stg}]")
            cargadas = cur_d.execute(f"SELECT COUNT(*) FROM dbo.[{objeto}]").fetchone()[0]
            if cargadas != leidas:
                raise RuntimeError(f"Tras reemplazar, dbo.{objeto} tiene {cargadas} filas y se esperaban {leidas}.")
            conn_destino.commit()
        except BaseException:
            conn_destino.rollback()
            raise
        return leidas, cargadas
    finally:
        if conn_destino is not None:
            try:
                conn_destino.autocommit = True
                conn_destino.cursor().execute(f"IF OBJECT_ID('dbo.{stg}', 'U') IS NOT NULL DROP TABLE dbo.[{stg}]")
            except Exception:
                pass
        for c in (conn_origen, conn_destino):
            if c is not None:
                try:
                    c.close()
                except Exception:
                    pass


def sincronizar_objeto(objeto, columnas, destino, origen, intentos, espera, log, guion=GUION_FINANCIERO):
    """Devuelve dict con el resultado. Nunca lanza: un objeto que falla no frena a los demás."""
    inicio = time.time()
    ultimo_error = ""
    for n in range(1, intentos + 1):
        try:
            leidas, cargadas = _intento(objeto, columnas, destino, origen, log, guion)
            seg = time.time() - inicio
            log.info("[%s] OK  filas leidas=%d  cargadas=%d  (%.1f s)", objeto, leidas, cargadas, seg)
            return dict(objeto=objeto, estado="OK", leidas=leidas, cargadas=cargadas, error="")
        except ErrorNoReintentable as exc:
            ultimo_error = str(exc)
            log.error("[%s] ERROR (no se reintenta): %s", objeto, ultimo_error)
            break
        except Exception as exc:
            ultimo_error = f"{type(exc).__name__}: {exc}"
            log.error("[%s] ERROR en el intento %d de %d: %s", objeto, n, intentos, ultimo_error)
            log.error("[%s] detalle técnico:\n%s", objeto, traceback.format_exc().rstrip())
            if n < intentos:
                log.info("[%s] se reintenta en %d s ...", objeto, espera)
                time.sleep(espera)
    log.error("[%s] FALLÓ: la copia en PIQ_IA conserva los datos anteriores (no se modificó).", objeto)
    return dict(objeto=objeto, estado="ERROR", leidas=None, cargadas=None, error=ultimo_error)


def probar(destino: dict, origenes: list, log: logging.Logger, completo: bool = False) -> int:
    """Modo --probar: NO copia nada. Verifica que se pueda entrar al origen de cada módulo con las
    credenciales del .env y que cada vista/tabla exista y se pueda leer. Con completo=True
    (--probar-completo) además prueba la conexión a PIQ_IA y la estructura de las copias.
    `origenes` es una lista de (módulo, configuración del origen)."""
    fallos = 0
    for modulo, origen in origenes:
        etiqueta = modulo["etiqueta"]
        try:
            conn = pyodbc.connect(_cadena_conexion(**origen), timeout=15)
        except Exception as exc:
            fallos += 1
            log.error("[%s] ERROR  no se pudo conectar a %s (base %s): %s", etiqueta, origen["server"], origen["base"], exc)
            continue
        log.info("[%s] OK  conexión a %s, base %s", etiqueta, origen["server"], origen["base"])
        cur = conn.cursor()
        for objeto, columnas in modulo["objetos"]:
            try:
                cur.execute(f"SELECT TOP 0 {_lista_columnas(columnas)} FROM dbo.[{objeto}]")
                log.info("      OK     dbo.%s (%d campos)", objeto, len(columnas))
            except Exception as exc:
                fallos += 1
                log.error("      ERROR  dbo.%s: %s", objeto, exc)
        conn.close()
    if not completo:
        log.info("=== Prueba finalizada (resultado=%s) ===", "CON ERRORES" if fallos else "OK")
        return 1 if fallos else 0
    try:
        conn = pyodbc.connect(_cadena_conexion(**destino), timeout=15)
    except Exception as exc:
        log.error("[DESTINO] ERROR  no se pudo conectar a %s (base %s): %s", destino["server"], destino["base"], exc)
        return 1
    log.info("[DESTINO] OK  conexión a %s, base %s", destino["server"], destino["base"])
    cur = conn.cursor()
    for modulo, _ in origenes:
        for objeto, columnas in modulo["objetos"]:
            try:
                _verificar_estructura_destino(cur, objeto, columnas, modulo["guion"])
                log.info("      OK     dbo.%s tiene la estructura esperada", objeto)
            except Exception as exc:
                fallos += 1
                log.error("      ERROR  dbo.%s: %s", objeto, exc)
    conn.close()
    log.info("=== Prueba finalizada (resultado=%s) ===", "CON ERRORES" if fallos else "OK")
    return 1 if fallos else 0


def _registrar_ultima_ejecucion_ok(destino: dict, filas: int, log: logging.Logger, proceso: str = "Financiero") -> None:
    """Deja en dbo.SyncEstado (Proceso='Financiero' o 'Indicadores') la fecha y hora de Guatemala de la última
    corrida EXITOSA de ese módulo (la pantalla de inicio muestra la de Financiero como "Datos actualizados").
    Solo se llama cuando todos los objetos de ese módulo salieron bien. Si no se puede escribir (por ejemplo, falta 24_sync_estado.sql) lo deja
    en el log y NO cambia el resultado de la sincronización."""
    ahora = (
        datetime.datetime.now(datetime.timezone.utc)
        .astimezone(datetime.timezone(datetime.timedelta(hours=-6)))
        .replace(tzinfo=None, microsecond=0)
    )
    try:
        conn = pyodbc.connect(_cadena_conexion(**destino), timeout=15, autocommit=True)
        try:
            conn.cursor().execute(
                "MERGE dbo.SyncEstado AS t "
                "USING (SELECT CAST(? AS NVARCHAR(50)) AS Proceso, CAST(? AS DATETIME2(0)) AS Fecha, CAST(? AS INT) AS Filas) AS s "
                "ON t.Proceso = s.Proceso "
                "WHEN MATCHED THEN UPDATE SET UltimaEjecucionOk = s.Fecha, Filas = s.Filas "
                "WHEN NOT MATCHED THEN INSERT (Proceso, UltimaEjecucionOk, Filas) VALUES (s.Proceso, s.Fecha, s.Filas);",
                proceso, ahora, filas,
            )
        finally:
            conn.close()
        log.info("dbo.SyncEstado actualizado: %s, ultima ejecucion OK %s (%d filas).", proceso, ahora, filas)
    except Exception as exc:
        log.warning("No se pudo actualizar dbo.SyncEstado (la sincronizacion en si termino bien): %s", exc)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _cargar_env()
    log = _configurar_log()
    log.info("=== INICIO sincronización (Financiero e Indicadores) ===")

    try:
        destino = _config_destino()
    except RuntimeError as exc:
        log.error("Configuración incompleta: %s", exc)
        log.info("=== FIN sincronización (resultado=ERROR DE CONFIGURACIÓN) ===")
        return 2

    modulo_pedido = None
    if "--modulo" in argv:
        pos = argv.index("--modulo") + 1
        modulo_pedido = argv[pos].strip().lower() if pos < len(argv) else ""
        if modulo_pedido not in ("financiero", "indicadores", "todos"):
            log.error("--modulo debe ser financiero, indicadores o todos (se recibió %r).", modulo_pedido)
            return 2
    solo = None
    if "--solo" in argv:
        solo = {x.strip().lower() for x in argv[argv.index("--solo") + 1].split(",") if x.strip()}
        conocidos = {o.lower() for m in MODULOS for o, _ in m["objetos"]}
        for x in sorted(solo - conocidos):
            log.warning("--solo: %r no es ningún objeto de Financiero ni de Indicadores; se ignora.", x)

    # Cada módulo valida su propia configuración: si la de uno está incompleta, el otro se sincroniza igual.
    elegidos, errores_config, origenes = [], [], []
    for m in MODULOS:
        if modulo_pedido not in (None, "todos", m["nombre"].lower()):
            continue
        if solo is not None and not any(o.lower() in solo for o, _ in m["objetos"]):
            continue
        elegidos.append(m)
        try:
            origenes.append((m, m["config"]()))
        except RuntimeError as exc:
            errores_config.append(m["nombre"])
            log.error("[%s] Configuración incompleta: %s", m["nombre"], exc)

    if "--probar" in argv or "--probar-completo" in argv:
        resultado = probar(destino, origenes, log, completo="--probar-completo" in argv)
        return 2 if errores_config and not resultado else resultado

    intentos = max(1, int(_env("SYNC_FINANCIERO_REINTENTOS", "2")))
    espera = max(0, int(_env("SYNC_FINANCIERO_ESPERA_SEG", "60")))

    resultados = []  # (módulo, resultado del objeto)
    for m, origen in origenes:
        for objeto, columnas in m["objetos"]:
            if solo is not None and objeto.lower() not in solo:
                log.info("[%s] omitido (--solo).", objeto)
                continue
            resultados.append((m["nombre"], sincronizar_objeto(objeto, columnas, destino, origen, intentos, espera, log, m["guion"])))

    log.info("--- Resumen ---")
    log.info("%-12s %-30s %-7s %10s %10s", "modulo", "objeto", "estado", "leidas", "cargadas")
    for nombre, r in resultados:
        log.info(
            "%-12s %-30s %-7s %10s %10s", nombre, r["objeto"], r["estado"],
            r["leidas"] if r["leidas"] is not None else "-", r["cargadas"] if r["cargadas"] is not None else "-",
        )
    fallidos = [r["objeto"] for _, r in resultados if r["estado"] != "OK"]
    if fallidos:
        log.error("Fallaron %d objeto(s): %s", len(fallidos), ", ".join(fallidos))
    for nombre in errores_config:
        log.error("[%s] NO se sincronizó: configuración incompleta (ver arriba).", nombre)
    # SyncEstado: solo cuando TODOS los objetos del módulo salieron bien y se corrió el módulo completo (sin --solo).
    # Lo de un módulo no depende de lo del otro.
    if solo is None:
        for m, _ in origenes:
            propios = [r for nombre, r in resultados if nombre == m["nombre"]]
            if propios and all(r["estado"] == "OK" for r in propios):
                _registrar_ultima_ejecucion_ok(destino, sum(r["cargadas"] or 0 for r in propios), log, m["nombre"])
    if fallidos:
        codigo, texto = 1, "CON ERRORES"
    elif errores_config:
        codigo, texto = 2, "ERROR DE CONFIGURACIÓN"
    else:
        codigo, texto = 0, "OK"
    log.info("=== FIN sincronización (resultado=%s) ===", texto)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
