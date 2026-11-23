"""Copia nocturna de Indicadores (deploy_servidor_real/sync_financiero.py, módulo «Indicadores») y script 30.

Pruebas de integración con TRES bases temporales creadas en el SQL Server local, todas con la collation SQL_Latin1_General_CP1_CI_AS
(la de PIQ_IA en el servidor real) y borradas al terminar:
  - PIQ_SyncTest_Contacc   origen de Financiero (8 vistas, se crean a partir de la estructura que declara el propio sync)
  - PIQ_SyncTest_Agrequima origen de Indicadores (6 tablas)
  - PIQ_SyncTest_Destino   destino (las 6 copias se crean con el script 30 real; las 8 de Financiero desde la estructura del sync)
Nada toca Agrequima ni Agrequima_Test."""

import datetime
import decimal
import logging
import sys
from pathlib import Path

import pyodbc
import pytest

from app.core import config as cfg

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deploy_servidor_real"))
import sync_financiero as sync  # noqa: E402

DEPLOY = Path(__file__).resolve().parents[2] / "deploy_servidor_real"
ORIGEN_FIN, ORIGEN_IND, DESTINO = "PIQ_SyncTest_Contacc", "PIQ_SyncTest_Agrequima", "PIQ_SyncTest_Destino"
COLLATION = "SQL_Latin1_General_CP1_CI_AS"
TABLAS_IND = [o for o, _ in sync.OBJETOS_INDICADORES]
TABLAS_FIN = [o for o, _ in sync.OBJETOS]


def _conectar(base):
    return pyodbc.connect(
        sync._cadena_conexion(cfg.DB_SERVER, base, cfg.DB_USER, cfg.DB_PASSWORD), autocommit=True, timeout=15
    )


def _ddl(objeto, columnas):
    cols = ", ".join(f"[{c}] {t} {'NULL' if n else 'NOT NULL'}" for c, t, n in columnas)
    return f"CREATE TABLE dbo.[{objeto}] ({cols})"


def _valor(tipo, nombre, i, anulable):
    """Valor de prueba para una columna; la fila 2 lleva NULL en todo lo que lo acepte."""
    if anulable and i == 2:
        return None
    t = tipo.upper()
    if t in ("BIGINT", "INT", "SMALLINT", "TINYINT"):
        return i
    if t.startswith("DECIMAL") or t == "MONEY":
        return decimal.Decimal(f"{i}.25")
    if t == "DATE":
        return datetime.date(2025, 7, i)
    if t.startswith("DATETIME"):
        return datetime.datetime(2025, 7, i, 10, 30, 0)
    largo = int(t[t.index("(") + 1:-1]) if "(" in t else 10
    return (f"Sacatepéquez {nombre} {i}")[: max(1, largo)]


def _cargar_origen(base, objetos, filas=3, vaciar=True):
    cn = _conectar(base)
    cur = cn.cursor()
    for objeto, columnas in objetos:
        if vaciar:
            cur.execute(f"DELETE FROM dbo.[{objeto}]")
        marcas = ", ".join("?" for _ in columnas)
        lista = ", ".join(f"[{c}]" for c, _, _ in columnas)
        for i in range(1, filas + 1):
            cur.execute(
                f"INSERT INTO dbo.[{objeto}] ({lista}) VALUES ({marcas})",
                [_valor(t, c, i, n) for c, t, n in columnas],
            )
    cn.close()


def _aplicar_sql(cn, ruta):
    """Corre un script .sql separándolo por las líneas «GO»."""
    lote = []
    for linea in Path(ruta).read_text(encoding="utf-8-sig").splitlines():
        if linea.strip().upper() == "GO":
            if lote:
                cn.cursor().execute("\n".join(lote))
            lote = []
        else:
            lote.append(linea)
    if lote:
        cn.cursor().execute("\n".join(lote))


def _contar(base, tabla):
    cn = _conectar(base)
    try:
        return cn.cursor().execute(f"SELECT COUNT(*) FROM dbo.[{tabla}]").fetchone()[0]
    finally:
        cn.close()


def _diferencias(origen, tabla):
    """Filas que están en un lado y no en el otro (0 = copia idéntica)."""
    cn = _conectar(DESTINO)
    try:
        cur = cn.cursor()
        a = cur.execute(
            f"SELECT COUNT(*) FROM (SELECT * FROM [{origen}].dbo.[{tabla}] EXCEPT SELECT * FROM [{DESTINO}].dbo.[{tabla}]) x"
        ).fetchone()[0]
        b = cur.execute(
            f"SELECT COUNT(*) FROM (SELECT * FROM [{DESTINO}].dbo.[{tabla}] EXCEPT SELECT * FROM [{origen}].dbo.[{tabla}]) x"
        ).fetchone()[0]
        return a + b
    finally:
        cn.close()


def _estado(proceso):
    cn = _conectar(DESTINO)
    try:
        fila = cn.cursor().execute(
            "SELECT UltimaEjecucionOk, Filas FROM dbo.SyncEstado WHERE Proceso = ?", proceso
        ).fetchone()
        return None if fila is None else (fila[0], fila[1])
    finally:
        cn.close()


def _borrar_base(cn, base):
    cn.cursor().execute(
        f"IF DB_ID('{base}') IS NOT NULL BEGIN ALTER DATABASE [{base}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
        f"DROP DATABASE [{base}]; END"
    )


@pytest.fixture(scope="module")
def bases():
    master = _conectar("master")
    for b in (ORIGEN_FIN, ORIGEN_IND, DESTINO):
        _borrar_base(master, b)
        master.cursor().execute(f"CREATE DATABASE [{b}] COLLATE {COLLATION}")
    for objeto, columnas in sync.OBJETOS:
        cn = _conectar(ORIGEN_FIN)
        cn.cursor().execute(_ddl(objeto, columnas))
        cn.close()
    for objeto, columnas in sync.OBJETOS_INDICADORES:
        cn = _conectar(ORIGEN_IND)
        cn.cursor().execute(_ddl(objeto, columnas))
        cn.close()
    cn = _conectar(DESTINO)
    for objeto, columnas in sync.OBJETOS:
        cn.cursor().execute(_ddl(objeto, columnas))
    _aplicar_sql(cn, DEPLOY / "30_copias_fieles_indicadores.sql")
    # igual que 24_sync_estado.sql (ese script trae "USE PIQ_IA" y no sirve en una base temporal)
    cn.cursor().execute(
        "CREATE TABLE dbo.SyncEstado (Proceso NVARCHAR(50) NOT NULL, UltimaEjecucionOk DATETIME2(0) NOT NULL, Filas INT NULL, "
        "CONSTRAINT PK_SyncEstado PRIMARY KEY CLUSTERED (Proceso))"
    )
    cn.close()
    yield
    for b in (ORIGEN_FIN, ORIGEN_IND, DESTINO):
        _borrar_base(master, b)
    master.close()


@pytest.fixture(autouse=True)
def entorno(bases, monkeypatch, tmp_path):
    """Variables del .env apuntando a las bases temporales; datos y estado limpios en cada prueba."""
    for nombre, valor in {
        "DB_SERVER": cfg.DB_SERVER, "DB_NAME": DESTINO, "DB_USER": cfg.DB_USER, "DB_PASSWORD": cfg.DB_PASSWORD,
        "ODBC_DRIVER": cfg.ODBC_DRIVER,
        "SYNC_CONTACC_DB_SERVER": cfg.DB_SERVER, "SYNC_CONTACC_DB_NAME": ORIGEN_FIN,
        "SYNC_CONTACC_DB_USER": cfg.DB_USER, "SYNC_CONTACC_DB_PASSWORD": cfg.DB_PASSWORD,
        "SYNC_INDICADORES_DB_NAME": ORIGEN_IND,
        "SYNC_FINANCIERO_LOG_DIR": str(tmp_path), "SYNC_FINANCIERO_REINTENTOS": "1", "SYNC_FINANCIERO_ESPERA_SEG": "0",
    }.items():
        monkeypatch.setenv(nombre, valor or "")
    monkeypatch.delenv("SYNC_INDICADORES_DB_USER", raising=False)
    monkeypatch.delenv("SYNC_INDICADORES_DB_PASSWORD", raising=False)
    monkeypatch.setattr(sync, "_cargar_env", lambda: None)  # no leer ningún .env real
    cn = _conectar(DESTINO)
    for t in TABLAS_IND + TABLAS_FIN:
        cn.cursor().execute(f"DELETE FROM dbo.[{t}]")
    cn.cursor().execute("DELETE FROM dbo.SyncEstado")
    cn.close()
    # origen restaurado: tablas completas y con datos
    for base, objetos in ((ORIGEN_FIN, sync.OBJETOS), (ORIGEN_IND, sync.OBJETOS_INDICADORES)):
        cn = _conectar(base)
        existentes = {r[0] for r in cn.cursor().execute("SELECT name FROM sys.tables")}
        for objeto, columnas in objetos:
            if objeto not in existentes:
                cn.cursor().execute(_ddl(objeto, columnas))
        cn.close()
        _cargar_origen(base, objetos)
    yield
    log = logging.getLogger("sync_financiero")
    for h in list(log.handlers):
        h.close()
        log.removeHandler(h)


# ---------------------------------------------------------------- script 30 y estructura
def test_script_30_en_base_latin1_es_idempotente_y_deja_las_6_copias_ok():
    cn = _conectar(DESTINO)
    _aplicar_sql(cn, DEPLOY / "30_copias_fieles_indicadores.sql")  # segunda corrida: no debe fallar ni tocar datos
    filas = cn.cursor().execute(
        "SELECT name FROM sys.tables WHERE name IN ({})".format(",".join("?" for _ in TABLAS_IND)), *TABLAS_IND
    ).fetchall()
    assert len(filas) == 6
    assert not cn.cursor().execute("SELECT name FROM sys.tables WHERE name LIKE '%[_]previa'").fetchall()
    cn.close()


def test_la_estructura_del_sync_coincide_con_el_script_30():
    cn = _conectar(DESTINO)
    cur = cn.cursor()
    for objeto, columnas in sync.OBJETOS_INDICADORES:
        sync._verificar_estructura_destino(cur, objeto, columnas, sync.GUION_INDICADORES)  # lanza si difiere
    cn.close()


# ---------------------------------------------------------------- copia
def test_copia_completa_de_las_14_tablas_deja_la_copia_identica_y_registra_los_dos_modulos():
    assert sync.main([]) == 0
    for t in TABLAS_IND:
        assert _contar(DESTINO, t) == 3
        assert _diferencias(ORIGEN_IND, t) == 0, t
    for t in TABLAS_FIN:
        assert _contar(DESTINO, t) == 3
        assert _diferencias(ORIGEN_FIN, t) == 0, t
    ind, fin = _estado("Indicadores"), _estado("Financiero")
    assert ind is not None and fin is not None
    assert ind[1] == 18  # 6 tablas x 3 filas
    assert fin[1] == 24  # 8 vistas x 3 filas


def test_reemplaza_no_acumula_ni_duplica():
    assert sync.main(["--modulo", "indicadores"]) == 0
    cn = _conectar(ORIGEN_IND)
    cur = cn.cursor()
    cur.execute("DELETE FROM dbo.vw_piq_viaticos WHERE documento = 1")
    cn.close()
    _cargar_origen(ORIGEN_IND, [o for o in sync.OBJETOS_INDICADORES if o[0] == "Carga_DTE"], filas=5, vaciar=False)  # +5 filas (suma 8)
    assert sync.main(["--modulo", "indicadores"]) == 0
    assert _contar(DESTINO, "vw_piq_viaticos") == 2
    assert _contar(DESTINO, "Carga_DTE") == 8
    for t in TABLAS_IND:
        assert _diferencias(ORIGEN_IND, t) == 0, t


def test_modulo_indicadores_no_toca_financiero_y_viceversa():
    assert sync.main(["--modulo", "indicadores"]) == 0
    assert all(_contar(DESTINO, t) == 0 for t in TABLAS_FIN)
    assert _estado("Financiero") is None and _estado("Indicadores") is not None
    assert sync.main(["--modulo", "financiero"]) == 0
    assert all(_contar(DESTINO, t) == 3 for t in TABLAS_FIN)
    assert _estado("Financiero") is not None


def test_solo_copia_la_tabla_pedida_y_no_marca_la_corrida_como_completa():
    assert sync.main(["--solo", "Carga_DTE"]) == 0
    assert _contar(DESTINO, "Carga_DTE") == 3
    assert _contar(DESTINO, "vw_piq_viaticos") == 0
    assert _estado("Indicadores") is None


# ---------------------------------------------------------------- protecciones
def test_origen_con_0_filas_no_reemplaza_la_copia_y_no_marca_ok_ese_modulo():
    assert sync.main([]) == 0
    anterior = _estado("Indicadores")
    cn = _conectar(ORIGEN_IND)
    cn.cursor().execute("DELETE FROM dbo.vw_piq_salud_cuidagro")
    cn.close()
    assert sync.main([]) == 1
    assert _contar(DESTINO, "vw_piq_salud_cuidagro") == 3  # conserva lo del día anterior
    assert _contar(DESTINO, "Carga_DTE") == 3
    assert _estado("Indicadores") == anterior  # no se actualizó: falló una tabla
    assert _estado("Financiero")[0] >= anterior[0]  # Financiero sí se actualizó en esa corrida


def test_si_falla_una_tabla_de_indicadores_financiero_se_copia_igual_y_las_demas_tambien():
    cn = _conectar(ORIGEN_IND)
    cn.cursor().execute("DROP TABLE dbo.vw_piq_ecosistemas_cuidagro")
    cn.close()
    assert sync.main([]) == 1
    assert all(_contar(DESTINO, t) == 3 for t in TABLAS_FIN)
    assert _estado("Financiero") is not None
    assert _estado("Indicadores") is None
    assert _contar(DESTINO, "vw_piq_ecosistemas_cuidagro") == 0
    for t in TABLAS_IND:
        if t != "vw_piq_ecosistemas_cuidagro":
            assert _contar(DESTINO, t) == 3  # las otras 5 siguieron


def test_si_no_se_puede_entrar_a_la_base_de_indicadores_financiero_no_se_afecta(monkeypatch):
    monkeypatch.setenv("SYNC_INDICADORES_DB_NAME", "PIQ_SyncTest_NoExiste")
    assert sync.main([]) == 1
    assert all(_contar(DESTINO, t) == 3 for t in TABLAS_FIN)
    assert _estado("Financiero") is not None and _estado("Indicadores") is None


def test_estructura_distinta_en_el_destino_falla_sin_tocar_los_datos_y_nombra_el_script():
    assert sync.main(["--modulo", "indicadores"]) == 0
    cn = _conectar(DESTINO)
    cn.cursor().execute("ALTER TABLE dbo.vw_piq_viaticos DROP COLUMN fechafinal")
    cn.close()
    destino = sync._config_destino()
    r = sync.sincronizar_objeto(
        "vw_piq_viaticos", dict(sync.OBJETOS_INDICADORES)["vw_piq_viaticos"], destino, sync._config_origen_indicadores(),
        1, 0, logging.getLogger("sync_financiero"), sync.GUION_INDICADORES,
    )
    assert r["estado"] == "ERROR" and "30_copias_fieles_indicadores.sql" in r["error"]
    assert _contar(DESTINO, "vw_piq_viaticos") == 3
    cn = _conectar(DESTINO)
    cn.cursor().execute("ALTER TABLE dbo.vw_piq_viaticos ADD fechafinal DATE NULL")  # se deja como estaba
    cn.close()


def test_el_staging_no_queda_en_la_base():
    assert sync.main([]) == 0
    cn = _conectar(DESTINO)
    assert not cn.cursor().execute("SELECT name FROM sys.tables WHERE name LIKE 'stg[_]sync[_]%'").fetchall()
    cn.close()


# ---------------------------------------------------------------- configuración
def test_config_indicadores_usa_las_credenciales_de_contacc_si_no_se_dan_las_propias():
    c = sync._config_origen_indicadores()
    assert c["base"] == ORIGEN_IND
    assert (c["server"], c["usuario"], c["password"]) == (cfg.DB_SERVER, cfg.DB_USER, cfg.DB_PASSWORD)


def test_config_indicadores_base_por_defecto_es_agrequima(monkeypatch):
    monkeypatch.delenv("SYNC_INDICADORES_DB_NAME")
    assert sync._config_origen_indicadores()["base"] == "Agrequima"


def test_config_indicadores_con_credenciales_propias(monkeypatch):
    monkeypatch.setenv("SYNC_INDICADORES_DB_USER", "lector_ind")
    monkeypatch.setenv("SYNC_INDICADORES_DB_PASSWORD", "x}y")
    c = sync._config_origen_indicadores()
    assert (c["usuario"], c["password"]) == ("lector_ind", "x}y")


def test_config_indicadores_usuario_sin_contrasena_es_error(monkeypatch):
    monkeypatch.setenv("SYNC_INDICADORES_DB_USER", "lector_ind")
    with pytest.raises(RuntimeError, match="SYNC_INDICADORES_DB_PASSWORD"):
        sync._config_origen_indicadores()


def test_config_incompleta_de_indicadores_no_frena_financiero_y_devuelve_2(monkeypatch):
    monkeypatch.setenv("SYNC_INDICADORES_DB_USER", "lector_ind")  # sin contraseña
    assert sync.main([]) == 2
    assert all(_contar(DESTINO, t) == 3 for t in TABLAS_FIN)
    assert _estado("Financiero") is not None and _estado("Indicadores") is None
    assert all(_contar(DESTINO, t) == 0 for t in TABLAS_IND)


def test_config_incompleta_de_financiero_no_frena_indicadores(monkeypatch):
    monkeypatch.delenv("SYNC_CONTACC_DB_USER")
    monkeypatch.setenv("SYNC_INDICADORES_DB_USER", cfg.DB_USER)
    monkeypatch.setenv("SYNC_INDICADORES_DB_PASSWORD", cfg.DB_PASSWORD)
    assert sync.main([]) == 2
    assert all(_contar(DESTINO, t) == 3 for t in TABLAS_IND)
    assert _estado("Indicadores") is not None and _estado("Financiero") is None


def test_modulo_invalido_devuelve_2():
    assert sync.main(["--modulo", "otro"]) == 2


def test_probar_completo_pasa_con_las_dos_bases_bien():
    assert sync.main(["--probar-completo"]) == 0


def test_probar_avisa_si_falta_una_tabla_en_el_origen_de_indicadores():
    cn = _conectar(ORIGEN_IND)
    cn.cursor().execute("DROP TABLE dbo.Carga_DTE")
    cn.close()
    assert sync.main(["--probar"]) == 1
    assert all(_contar(DESTINO, t) == 0 for t in TABLAS_IND + TABLAS_FIN)  # --probar no copia nada
