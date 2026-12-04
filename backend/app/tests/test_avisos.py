"""Avisos (campanita): solo el rol Administrador los ve (los demás roles reciben 403), leído por administrador independiente, sin duplicados y
generación al terminar una carga (los avisos se siguen generando y conservando para todos los destinos)."""

import pytest
from sqlalchemy import text

from app.core.db import engine
from app.services import etl_plaguicidas
from app.services.avisos import crear_aviso
from app.tests.helpers import limpiar_importacion_anio, limpiar_nutrientes_anio
from app.tests.test_homologacion_empresas import (
    _cargar_nutrientes,
    _cargar_plaguicidas,
    _fila_nutrientes,
    _fila_plaguicidas,
)

TIPO = "TestAviso"


def _borrar_avisos(tipo_o_referencia: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM dbo.Avisos WHERE Tipo = :x OR Referencia LIKE :r"), {"x": tipo_o_referencia, "r": tipo_o_referencia + "%"})


def _crear(destino: str, mensaje: str, referencia: str) -> bool:
    with engine.begin() as conn:
        return crear_aviso(conn, TIPO, mensaje, destino, referencia)


def _lista(client, headers, **params) -> dict:
    r = client.get("/api/avisos", headers=headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _mios(lista: dict, referencia: str | None = None) -> list[dict]:
    return [a for a in lista["avisos"] if a["tipo"] == TIPO and (referencia is None or a["referencia"] == referencia)]


@pytest.fixture()
def limpio():
    _borrar_avisos(TIPO)
    yield
    _borrar_avisos(TIPO)


# ---------------------------------------------------------------------------------------------

def _estado_403(client, headers) -> list[int]:
    """Códigos de los tres endpoints de /avisos para estas credenciales."""
    return [
        client.get("/api/avisos", headers=headers).status_code,
        client.post("/api/avisos/leer-todos", headers=headers).status_code,
        client.post("/api/avisos/1/leido", headers=headers).status_code,
    ]


def _lecturas_de_roles_no_administradores() -> int:
    with engine.connect() as conn:
        return conn.execute(text(
            "SELECT COUNT(*) FROM dbo.AvisosLeidos l JOIN dbo.Usuarios u ON u.UsuarioId = l.UsuarioId "
            "WHERE u.NombreUsuario IN ('test_usuario', 'test_admin_usuarios', 'test_usuario_sin_importaciones')"
        )).scalar()


def test_solo_usuarios_autenticados(client):
    assert client.get("/api/avisos").status_code == 401
    assert client.post("/api/avisos/leer-todos").status_code == 401
    assert client.post("/api/avisos/1/leido").status_code == 401


def test_solo_el_administrador_ve_los_avisos(client, limpio, admin_headers, usuario_headers, admin_usuarios_headers, usuario_sin_importaciones_headers):
    """Listar, leer y leer-todos quedan restringidos al rol Administrador: Usuario y Administrador de Usuarios reciben 403."""
    assert _crear("Todos", "Para todos", "t1") and _crear("Administrador", "Solo administrador", "a1")
    assert {a["referencia"] for a in _mios(_lista(client, admin_headers))} == {"t1", "a1"}
    antes = _lecturas_de_roles_no_administradores()
    for headers in (usuario_headers, admin_usuarios_headers, usuario_sin_importaciones_headers):
        assert _estado_403(client, headers) == [403, 403, 403]
    assert _lecturas_de_roles_no_administradores() == antes       # lo que no puede ver tampoco lo puede marcar: no se registra ninguna lectura
    d = _lista(client, admin_headers)
    assert d["no_leidos"] == len(d["avisos"]) or d["no_leidos"] > len(d["avisos"])      # la lista tiene tope de 100


def test_las_cargas_siguen_generando_avisos_aunque_el_usuario_no_los_vea(client, limpio, usuario_headers):
    """Los avisos se siguen creando y conservando en dbo.Avisos (solo cambia quién los ve)."""
    assert _crear("Todos", "Se sigue generando", "g1")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM dbo.Avisos WHERE Tipo = :t AND Referencia = 'g1'"), {"t": TIPO}).scalar() == 1
    assert client.get("/api/avisos", headers=usuario_headers).status_code == 403


def test_avisos_de_importaciones_siguen_filtrados_por_acceso_a_importaciones():
    """Defensa en profundidad del servicio (aunque hoy solo el Administrador llegue a él): sin AccesoImportaciones no se ven los avisos de ese módulo."""
    from app.core.db import SessionLocal
    from app.services import avisos as svc
    with engine.begin() as conn:
        crear_aviso(conn, "Importaciones.TestAviso", "Elemento nuevo de importaciones", "Todos", "TestAviso:imp")
    try:
        with SessionLocal() as db:
            uid = db.execute(text("SELECT UsuarioId FROM dbo.Usuarios WHERE NombreUsuario = 'test_usuario_sin_importaciones'")).scalar()
            assert not any(a["referencia"] == "TestAviso:imp" for a in svc.listar_avisos(db, uid, "Usuario")["avisos"])
            assert svc.marcar_leido(db, uid, "Usuario", db.execute(text("SELECT AvisoId FROM dbo.Avisos WHERE Referencia = 'TestAviso:imp'")).scalar()) is False
            db.rollback()
    finally:
        _borrar_avisos("Importaciones.TestAviso")
        _borrar_avisos("TestAviso:imp")


def test_leido_es_independiente_por_administrador(client, limpio, admin_headers, admin_sin_exportar_headers):
    """Cada Administrador marca LEÍDO por su cuenta."""
    _crear("Todos", "Aviso común", "c1")
    aid = _mios(_lista(client, admin_headers), "c1")[0]["aviso_id"]
    antes_a = _lista(client, admin_headers)["no_leidos"]
    antes_b = _lista(client, admin_sin_exportar_headers)["no_leidos"]

    r = client.post(f"/api/avisos/{aid}/leido", headers=admin_headers)
    assert r.status_code == 200 and r.json()["no_leidos"] == antes_a - 1
    assert not _mios(_lista(client, admin_headers), "c1")
    leido = _mios(_lista(client, admin_headers, incluir_leidos=True), "c1")
    assert len(leido) == 1 and leido[0]["leido"] is True
    assert _lista(client, admin_sin_exportar_headers)["no_leidos"] == antes_b           # el otro administrador sigue con el suyo sin leer
    assert _mios(_lista(client, admin_sin_exportar_headers), "c1")[0]["leido"] is False
    # Marcarlo otra vez no falla ni cuenta doble
    assert client.post(f"/api/avisos/{aid}/leido", headers=admin_headers).status_code == 200
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM dbo.AvisosLeidos WHERE AvisoId = :a"), {"a": aid}).scalar() == 1


def test_marcar_inexistente_da_404_y_el_resto_de_roles_403(client, limpio, admin_headers, usuario_headers, admin_usuarios_headers):
    _crear("Administrador", "Solo admin", "a2")
    aid = _mios(_lista(client, admin_headers), "a2")[0]["aviso_id"]
    assert client.post(f"/api/avisos/{aid}/leido", headers=usuario_headers).status_code == 403
    assert client.post(f"/api/avisos/{aid}/leido", headers=admin_usuarios_headers).status_code == 403
    assert not _mios(_lista(client, admin_headers, incluir_leidos=True), "a2")[0]["leido"]
    assert client.post("/api/avisos/999999999/leido", headers=admin_headers).status_code == 404
    assert client.post(f"/api/avisos/{aid}/leido", headers=admin_headers).status_code == 200


def test_leer_todos_solo_afecta_a_ese_administrador(client, limpio, admin_headers, admin_sin_exportar_headers):
    _crear("Todos", "Uno", "x1")
    _crear("Todos", "Dos", "x2")
    _crear("Administrador", "Tres", "x3")
    r = client.post("/api/avisos/leer-todos", headers=admin_sin_exportar_headers)
    assert r.status_code == 200 and r.json()["marcados"] >= 3 and r.json()["no_leidos"] == 0
    assert _lista(client, admin_sin_exportar_headers)["avisos"] == []
    admin = _lista(client, admin_headers)                                  # el otro administrador sigue con los suyos sin leer
    assert {a["referencia"] for a in _mios(admin)} == {"x1", "x2", "x3"}
    assert client.post("/api/avisos/leer-todos", headers=admin_headers).json()["no_leidos"] == 0
    assert _lista(client, admin_headers)["avisos"] == []
    # leer todos otra vez no marca nada
    assert client.post("/api/avisos/leer-todos", headers=admin_headers).json()["marcados"] == 0


def test_no_se_duplica_el_mismo_aviso(limpio):
    assert _crear("Todos", "Mensaje", "dup") is True
    assert _crear("Todos", "Mensaje (otra vez)", "dup") is False
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM dbo.Avisos WHERE Tipo = :t AND Referencia = 'dup'"), {"t": TIPO}).scalar() == 1


# ---------------------------------------------------------------------------------------------
# Generación al terminar una carga
# ---------------------------------------------------------------------------------------------

def _avisos_con(referencia_like: str) -> list[tuple]:
    with engine.connect() as conn:
        return [tuple(r) for r in conn.execute(
            text("SELECT Tipo, Mensaje, Destino, Referencia FROM dbo.Avisos WHERE Referencia LIKE :r ORDER BY AvisoId"), {"r": referencia_like})]


def test_carga_de_plaguicidas_crea_avisos_y_no_los_duplica(client, admin_headers):
    anio = 2064
    limpiar_importacion_anio(anio)
    ingrediente, producto = "ZZ INGREDIENTE NUEVO AV", "ZZPROD AVISO NUEVO"
    _borrar_avisos("Plaguicidas:ZZ INGREDIENTE NUEVO AV")
    _borrar_avisos("Plaguicidas:nombres:")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZPROD AVISO NUEVO%'"))
    try:
        fila = _fila_plaguicidas(640001, "EMP AV", anio, 10.0, producto=producto)
        fila["INGREDIENTEACT"] = ingrediente
        _cargar_plaguicidas(client, admin_headers, [fila])

        elemento = _avisos_con("Plaguicidas:ZZ INGREDIENTE NUEVO AV")
        assert len(elemento) == 1
        tipo, mensaje, destino, _ = elemento[0]
        assert tipo == "Importaciones.ElementoNuevo" and destino == "Todos"
        assert "Hay un elemento nuevo: ZZ INGREDIENTE NUEVO AV" in mensaje
        with engine.connect() as conn:
            nombres = conn.execute(text("SELECT Mensaje, Destino FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZPROD AVISO NUEVO%'")).all()
        assert len(nombres) == 1 and nombres[0][1] == "Administrador" and "sin homologar" in nombres[0][0]

        # Recargar lo mismo no duplica
        _cargar_plaguicidas(client, admin_headers, [fila])
        assert len(_avisos_con("Plaguicidas:ZZ INGREDIENTE NUEVO AV")) == 1
        # Aunque se borre el año y se vuelva a cargar (vuelve a ser "nuevo" para la carga), el aviso no se repite
        limpiar_importacion_anio(anio)
        _cargar_plaguicidas(client, admin_headers, [fila])
        assert len(_avisos_con("Plaguicidas:ZZ INGREDIENTE NUEVO AV")) == 1
        with engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZPROD AVISO NUEVO%'")).scalar() == 1
    finally:
        limpiar_importacion_anio(anio)
        _borrar_avisos("Plaguicidas:ZZ INGREDIENTE NUEVO AV")
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZPROD AVISO NUEVO%'"))
            conn.execute(text("DELETE FROM dbo.log_ExcepcionesNombresComerciales WHERE Nombre = :n"), {"n": producto})


def test_una_carga_con_ingrediente_conocido_no_crea_aviso_de_elemento(client, admin_headers):
    anio = 2063
    limpiar_importacion_anio(anio)
    producto = "ZZPROD AVISO SIN ELEM"
    try:
        fila = _fila_plaguicidas(630001, "EMP AV", anio, 10.0, producto=producto)     # GLIFOSATO ya existe en la base de pruebas
        with engine.connect() as conn:
            existia = conn.execute(text("SELECT COUNT(*) FROM dbo.Importacion WHERE UPPER(ingrediente_act) = 'GLIFOSATO'")).scalar()
        if not existia:
            pytest.skip("la base de pruebas no tiene GLIFOSATO cargado todavía")
        _cargar_plaguicidas(client, admin_headers, [fila])
        assert _avisos_con("Plaguicidas:GLIFOSATO") == []
    finally:
        limpiar_importacion_anio(anio)
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZPROD AVISO SIN ELEM%'"))
            conn.execute(text("DELETE FROM dbo.log_ExcepcionesNombresComerciales WHERE Nombre = :n"), {"n": producto})


def test_carga_de_nutrientes_crea_aviso_de_elemento_y_de_nombre_nuevo(client, admin_headers):
    anio = 2062
    limpiar_nutrientes_anio(anio)
    componente, nombre = "ZZ COMPONENTE NUEVO AV", "ZZNUT AVISO NUEVO"
    _borrar_avisos("Nutrientes:ZZ COMPONENTE NUEVO AV")
    try:
        fila = _fila_nutrientes("1-62", "EMP AV", anio, "$10.00", nombre=nombre)
        fila["Componentes"] = componente
        _cargar_nutrientes(client, admin_headers, [fila])
        elemento = _avisos_con("Nutrientes:ZZ COMPONENTE NUEVO AV")
        assert len(elemento) == 1 and elemento[0][2] == "Todos" and "Hay un elemento nuevo: ZZ COMPONENTE NUEVO AV" in elemento[0][1]
        with engine.connect() as conn:
            nombres = conn.execute(text("SELECT Destino FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZNUT AVISO NUEVO%'")).all()
        assert [n[0] for n in nombres] == ["Administrador"]
    finally:
        limpiar_nutrientes_anio(anio)
        _borrar_avisos("Nutrientes:ZZ COMPONENTE NUEVO AV")
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM dbo.Avisos WHERE Tipo = 'Importaciones.NombresSinHomologar' AND Mensaje LIKE '%ZZNUT AVISO NUEVO%'"))


def test_si_falla_la_creacion_del_aviso_la_carga_no_falla(client, admin_headers, monkeypatch):
    anio = 2061
    limpiar_importacion_anio(anio)

    def explotar(*args, **kwargs):
        raise RuntimeError("falla simulada al crear avisos")

    monkeypatch.setattr(etl_plaguicidas, "generar_avisos_carga", explotar)
    try:
        resumen = _cargar_plaguicidas(client, admin_headers, [_fila_plaguicidas(610001, "EMP AV", anio, 10.0, producto="ZZPROD AVISO FALLA")])
        assert resumen["filas_cargadas"] == 1
        with engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM dbo.Importacion WHERE anio = :a"), {"a": anio}).scalar() == 1
    finally:
        limpiar_importacion_anio(anio)
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM dbo.log_ExcepcionesNombresComerciales WHERE Nombre = 'ZZPROD AVISO FALLA'"))
