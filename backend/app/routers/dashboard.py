from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import (
    UsuarioToken,
    get_current_user,
    require_acceso_financiero,
    require_acceso_importaciones,
    require_export_permission,
)
from app.schemas.dashboard import (
    DashboardNutrientesResponse,
    DashboardPlaguicidasResponse,
    OpcionesFiltroNutrientes,
    OpcionesFiltroPlaguicidas,
)
from app.schemas.dashboard_financiero import DashboardFinancieroResponse
from app.schemas.dashboard_importaciones_financiero import (
    ContribucionMillarResponse,
    ImportacionComparativoResponse,
    IngresosImportacionResponse,
    KilolitrosResponse,
)
from app.schemas.dashboard_otro_ingreso import OtroIngresoResponse
from app.schemas.dashboard_otros_informes import (
    ComparativoEjecutadoResponse,
    ConciliacionBancariaResponse,
    CuotasAsociadosResponse,
    EjecucionGastosResponse,
    EjecucionVsPresupuestoResponse,
    FlujoCajaResponse,
)
from app.services import export as export_service
from app.services.dashboard_financiero import obtener_dashboard_financiero
from app.services.dashboard_importaciones_financiero import (
    obtener_contribucion_millar,
    obtener_ingresos_importacion,
    obtener_ingresos_importacion_comparativo,
    obtener_kilolitros,
)
from app.services.dashboard_otro_ingreso import obtener_otro_ingreso
from app.services.dashboard_otros_informes import (
    obtener_comparativo_ejecutado,
    obtener_conciliacion_bancaria,
    obtener_cuotas_asociados,
    obtener_ejecucion_gastos_acumulado,
    obtener_ejecucion_gastos_mensual,
    obtener_ejecucion_vs_presupuesto_acumulado,
    obtener_ejecucion_vs_presupuesto_mensual,
    obtener_flujo_caja,
)
from app.services.dashboard_nutrientes import (
    construir_contexto_nutrientes,
    obtener_dashboard_nutrientes,
    obtener_opciones_filtro_nutrientes,
)
from app.services.dashboard_plaguicidas import (
    construir_contexto_plaguicidas,
    obtener_dashboard_plaguicidas,
    obtener_opciones_filtro_plaguicidas,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/plaguicidas", response_model=DashboardPlaguicidasResponse)
def dashboard_plaguicidas(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12, description="'Hasta el mes'; por defecto el último con datos"),
    mes_desde: int | None = Query(None, ge=1, le=12, description="'Desde el mes'; por defecto 1 (enero)"),
    origen: list[str] | None = Query(None),
    ingrediente_act: list[str] | None = Query(None),
    aplicacion: list[str] | None = Query(None),
    producto: list[str] | None = Query(None),
    pagina: int = Query(1, ge=1),
    tamano_pagina: int = Query(50, ge=1, le=200),
    mes_detalle: int | None = Query(None, ge=1, le=12, description="Mes elegido en el selector de la tabla de detalle; sin él, todos los meses del rango"),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> DashboardPlaguicidasResponse:
    return obtener_dashboard_plaguicidas(
        db, anio, mes, origen, ingrediente_act, aplicacion, producto, pagina, tamano_pagina, mes_desde, mes_detalle
    )


@router.get("/plaguicidas/opciones", response_model=OpcionesFiltroPlaguicidas)
def opciones_dashboard_plaguicidas(
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> OpcionesFiltroPlaguicidas:
    return obtener_opciones_filtro_plaguicidas(db)


@router.get("/nutrientes", response_model=DashboardNutrientesResponse)
def dashboard_nutrientes(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12, description="'Hasta el mes'; por defecto el último con datos"),
    mes_desde: int | None = Query(None, ge=1, le=12, description="'Desde el mes'; por defecto 1 (enero)"),
    nombre_comercial: list[str] | None = Query(None),
    origen: list[str] | None = Query(None),
    componente: list[str] | None = Query(None),
    nombre_comercial_raw: list[str] | None = Query(None),
    pagina: int = Query(1, ge=1),
    tamano_pagina: int = Query(50, ge=1, le=200),
    mes_detalle: int | None = Query(None, ge=1, le=12, description="Mes elegido en el selector de la tabla de detalle; sin él, todos los meses del rango"),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> DashboardNutrientesResponse:
    return obtener_dashboard_nutrientes(
        db, anio, mes, nombre_comercial, origen, componente, pagina, tamano_pagina, nombre_comercial_raw, mes_desde, mes_detalle
    )


@router.get("/nutrientes/opciones", response_model=OpcionesFiltroNutrientes)
def opciones_dashboard_nutrientes(
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> OpcionesFiltroNutrientes:
    return obtener_opciones_filtro_nutrientes(db)


@router.get("/financiero/estados-financieros", response_model=DashboardFinancieroResponse)
def dashboard_financiero_estados_financieros(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> DashboardFinancieroResponse:
    return obtener_dashboard_financiero(db, anio, mes)


@router.get("/financiero/cuotas-asociados", response_model=CuotasAsociadosResponse)
def dashboard_financiero_cuotas_asociados(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> CuotasAsociadosResponse:
    return obtener_cuotas_asociados(db, anio, mes)


@router.get("/financiero/ejecucion-gastos-mes", response_model=EjecucionGastosResponse)
def dashboard_financiero_ejecucion_gastos_mes(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> EjecucionGastosResponse:
    return obtener_ejecucion_gastos_mensual(db, anio, mes)


@router.get("/financiero/ejecucion-gastos-acumulado", response_model=EjecucionGastosResponse)
def dashboard_financiero_ejecucion_gastos_acumulado(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> EjecucionGastosResponse:
    return obtener_ejecucion_gastos_acumulado(db, anio, mes)


@router.get("/financiero/conciliacion-bancaria", response_model=ConciliacionBancariaResponse)
def dashboard_financiero_conciliacion_bancaria(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> ConciliacionBancariaResponse:
    return obtener_conciliacion_bancaria(db, anio, mes)


@router.get("/financiero/flujo-caja", response_model=FlujoCajaResponse)
def dashboard_financiero_flujo_caja(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> FlujoCajaResponse:
    return obtener_flujo_caja(db, anio, mes)


@router.get("/financiero/ejecucion-vs-presupuesto", response_model=EjecucionVsPresupuestoResponse)
def dashboard_financiero_ejecucion_vs_presupuesto(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> EjecucionVsPresupuestoResponse:
    return obtener_ejecucion_vs_presupuesto_mensual(db, anio, mes)


@router.get("/financiero/ejecucion-vs-presupuesto-acumulado", response_model=EjecucionVsPresupuestoResponse)
def dashboard_financiero_ejecucion_vs_presupuesto_acumulado(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> EjecucionVsPresupuestoResponse:
    return obtener_ejecucion_vs_presupuesto_acumulado(db, anio, mes)


@router.get("/financiero/comparativo-ejecutado", response_model=ComparativoEjecutadoResponse)
def dashboard_financiero_comparativo_ejecutado(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> ComparativoEjecutadoResponse:
    return obtener_comparativo_ejecutado(db, anio, mes)


@router.get("/financiero/importaciones/ingresos", response_model=IngresosImportacionResponse)
def dashboard_financiero_importaciones_ingresos(
    anio: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> IngresosImportacionResponse:
    return obtener_ingresos_importacion(db, anio)


@router.get("/financiero/importaciones/comparativo", response_model=ImportacionComparativoResponse)
def dashboard_financiero_importaciones_comparativo(
    anio: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> ImportacionComparativoResponse:
    return obtener_ingresos_importacion_comparativo(db, anio)


@router.get("/financiero/importaciones/kilolitros", response_model=KilolitrosResponse)
def dashboard_financiero_importaciones_kilolitros(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> KilolitrosResponse:
    return obtener_kilolitros(db, anio, mes)


@router.get("/financiero/importaciones/contribucion-millar", response_model=ContribucionMillarResponse)
def dashboard_financiero_importaciones_contribucion_millar(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> ContribucionMillarResponse:
    return obtener_contribucion_millar(db, anio, mes)


@router.get("/financiero/otros-ingresos", response_model=OtroIngresoResponse)
def dashboard_financiero_otros_ingresos(
    anio: int | None = None,
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(get_current_user),
    _acceso: UsuarioToken = Depends(require_acceso_financiero),
) -> OtroIngresoResponse:
    return obtener_otro_ingreso(db, anio)


def _respuesta_xlsx(contenido: bytes, nombre_archivo: str) -> Response:
    return Response(
        content=contenido,
        media_type=export_service.MEDIA_TYPE_XLSX,
        headers={"Content-Disposition": f'attachment; filename="{nombre_archivo}"'},
    )


@router.get("/plaguicidas/export/{elemento}")
def exportar_plaguicidas_elemento(
    elemento: str,
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    mes_desde: int | None = Query(None, ge=1, le=12, description="'Desde el mes'; por defecto 1 (enero)"),
    origen: list[str] | None = Query(None),
    ingrediente_act: list[str] | None = Query(None),
    aplicacion: list[str] | None = Query(None),
    producto: list[str] | None = Query(None),
    mes_detalle: int | None = Query(None, ge=1, le=12, description="Mes elegido en el selector de la tabla de detalle; sin él, todos los meses del rango"),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(require_export_permission),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> Response:
    registro = export_service.PLAGUICIDAS_ELEMENTOS.get(elemento) or export_service.PLAGUICIDAS_ELEMENTOS_ALTERNOS.get(elemento)
    if registro is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Elemento de exportación desconocido: {elemento}")
    # mes_detalle solo lo usa el elemento "detalle" (el Excel de la tabla); los demás elementos ignoran el campo.
    ctx = construir_contexto_plaguicidas(db, anio, mes, origen, ingrediente_act, aplicacion, producto, mes_desde, mes_detalle)
    contenido = export_service.generar_excel_elemento(ctx, registro)
    # El Excel del detalle de un solo mes lo dice en el nombre (…_mes03.xlsx); sin mes elegido queda como siempre.
    sufijo_mes = f"_mes{ctx.mes_detalle:02d}" if elemento == "detalle" and ctx.mes_detalle else ""
    nombre_archivo = f"plaguicidas_{elemento.replace('-', '_')}_{ctx.anio_actual}{sufijo_mes}.xlsx"
    return _respuesta_xlsx(contenido, nombre_archivo)


@router.get("/plaguicidas/export-todo")
def exportar_plaguicidas_todo(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    mes_desde: int | None = Query(None, ge=1, le=12, description="'Desde el mes'; por defecto 1 (enero)"),
    origen: list[str] | None = Query(None),
    ingrediente_act: list[str] | None = Query(None),
    aplicacion: list[str] | None = Query(None),
    producto: list[str] | None = Query(None),
    metrica_importadores: str = Query("cif_usd", pattern="^(cif_usd|kilolitros)$", description="Métrica del Top importadores elegida en pantalla"),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(require_export_permission),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> Response:
    ctx = construir_contexto_plaguicidas(db, anio, mes, origen, ingrediente_act, aplicacion, producto, mes_desde)
    contenido = export_service.generar_excel_todo(ctx, export_service.plaguicidas_elementos_para_exportar_todo(metrica_importadores))
    nombre_archivo = f"plaguicidas_completo_{ctx.anio_actual}.xlsx"
    return _respuesta_xlsx(contenido, nombre_archivo)


@router.get("/nutrientes/export/{elemento}")
def exportar_nutrientes_elemento(
    elemento: str,
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    mes_desde: int | None = Query(None, ge=1, le=12, description="'Desde el mes'; por defecto 1 (enero)"),
    nombre_comercial: list[str] | None = Query(None),
    origen: list[str] | None = Query(None),
    componente: list[str] | None = Query(None),
    nombre_comercial_raw: list[str] | None = Query(None),
    mes_detalle: int | None = Query(None, ge=1, le=12, description="Mes elegido en el selector de la tabla de detalle; sin él, todos los meses del rango"),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(require_export_permission),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> Response:
    registro = export_service.NUTRIENTES_ELEMENTOS.get(elemento)
    if registro is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Elemento de exportación desconocido: {elemento}")
    # mes_detalle solo lo usa el elemento "detalle" (el Excel de la tabla); los demás elementos ignoran el campo.
    ctx = construir_contexto_nutrientes(
        db, anio, mes, nombre_comercial, origen, componente, nombre_comercial_raw, mes_desde, mes_detalle
    )
    contenido = export_service.generar_excel_elemento(ctx, registro)
    # El Excel del detalle de un solo mes lo dice en el nombre (…_mes03.xlsx); sin mes elegido queda como siempre.
    sufijo_mes = f"_mes{ctx.mes_detalle:02d}" if elemento == "detalle" and ctx.mes_detalle else ""
    nombre_archivo = f"nutrientes_{elemento.replace('-', '_')}_{ctx.anio_actual}{sufijo_mes}.xlsx"
    return _respuesta_xlsx(contenido, nombre_archivo)


@router.get("/nutrientes/export-todo")
def exportar_nutrientes_todo(
    anio: int | None = None,
    mes: int | None = Query(None, ge=1, le=12),
    mes_desde: int | None = Query(None, ge=1, le=12, description="'Desde el mes'; por defecto 1 (enero)"),
    nombre_comercial: list[str] | None = Query(None),
    origen: list[str] | None = Query(None),
    componente: list[str] | None = Query(None),
    nombre_comercial_raw: list[str] | None = Query(None),
    db: Session = Depends(get_db),
    _usuario: UsuarioToken = Depends(require_export_permission),
    _acceso: UsuarioToken = Depends(require_acceso_importaciones),
) -> Response:
    ctx = construir_contexto_nutrientes(
        db, anio, mes, nombre_comercial, origen, componente, nombre_comercial_raw, mes_desde
    )
    contenido = export_service.generar_excel_todo(ctx, export_service.NUTRIENTES_ELEMENTOS)
    nombre_archivo = f"nutrientes_completo_{ctx.anio_actual}.xlsx"
    return _respuesta_xlsx(contenido, nombre_archivo)
