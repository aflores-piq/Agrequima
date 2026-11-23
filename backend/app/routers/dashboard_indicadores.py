"""Indicadores > Viáticos > «Resumen General».

Todas las rutas exigen AccesoIndicadores (require_acceso_indicadores): un usuario sin ese acceso recibe 403 sin
que el mensaje nombre el módulo. Ver services/dashboard_indicadores.py para las consultas."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import UsuarioToken, require_acceso_indicadores
from app.services import dashboard_indicadores as svc

router = APIRouter(prefix="/dashboard/indicadores", tags=["indicadores"])


class MesDisponible(BaseModel):
    anio: int
    mes: int
    etiqueta: str
    filas: int


class MesPorDefecto(BaseModel):
    anio: int
    mes: int


class MesesOut(BaseModel):
    meses: list[MesDisponible]
    por_defecto: MesPorDefecto | None


class PuntoMes(BaseModel):
    anio: int
    mes: int
    valor: float


class TarjetaOut(BaseModel):
    clave: str
    etiqueta: str
    formato: str
    valor: float
    valor_anio_anterior: float | None
    variacion_pct: float | None
    ultimos_12_meses: list[PuntoMes]


class TarjetasOut(BaseModel):
    anio: int
    mes: int | None
    etiqueta_mes: str
    titulo: str
    periodo_parcial: bool
    dia_corte: int | None
    texto_comparacion: str
    tarjetas: list[TarjetaOut]


class PuntoAcumulado(BaseModel):
    mes: int | None
    etiqueta: str
    acumulado: float | None


class AcumuladoOut(BaseModel):
    anio: int
    anio_anterior: int
    mes: int | None
    serie_actual: list[PuntoAcumulado]
    serie_anterior: list[PuntoAcumulado]


class DatoAgrupado(BaseModel):
    nombre: str
    total_gastos: float


class AgrupadoOut(BaseModel):
    anio: int
    mes: int | None
    total: float
    datos: list[DatoAgrupado]


class FilaDetalle(BaseModel):
    fecha_documento: str | None
    fecha_inicial: str | None
    fecha_final: str | None
    tecnico: str | None
    tipo_gasto: str | None
    motivo: str | None
    total_factura: float
    proveedor: str | None


class DetalleOut(BaseModel):
    anio: int
    mes: int | None
    total_factura: float
    filas: list[FilaDetalle]


def _periodo(
    anio: int = Query(..., ge=2000, le=2100, description="Año del filtro «Año y Mes»"),
    mes: int | None = Query(None, ge=1, le=12, description="Mes (1-12) del filtro «Año y Mes»; sin mes = año completo"),
) -> tuple[int, int | None]:
    return anio, mes


@router.get("/resumen-general/meses", response_model=MesesOut)
def meses(db: Session = Depends(get_db), _: UsuarioToken = Depends(require_acceso_indicadores)) -> dict:
    """Meses con datos para el filtro «Año y Mes»; por defecto, el último mes con datos."""
    return svc.meses_disponibles(db)


@router.get("/resumen-general/tarjetas", response_model=TarjetasOut)
def tarjetas(
    periodo: tuple[int, int | None] = Depends(_periodo),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return svc.tarjetas(db, *periodo)


@router.get("/resumen-general/acumulado", response_model=AcumuladoOut)
def acumulado(
    periodo: tuple[int, int | None] = Depends(_periodo),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return svc.acumulado(db, *periodo)


@router.get("/resumen-general/tipos-gasto", response_model=AgrupadoOut)
def tipos_gasto(
    periodo: tuple[int, int | None] = Depends(_periodo),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return svc.tipos_gasto(db, *periodo)


@router.get("/resumen-general/colaboradores", response_model=AgrupadoOut)
def colaboradores(
    periodo: tuple[int, int | None] = Depends(_periodo),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return svc.colaboradores(db, *periodo)


@router.get("/resumen-general/detalle", response_model=DetalleOut)
def detalle(
    periodo: tuple[int, int | None] = Depends(_periodo),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return svc.detalle(db, *periodo)


# ---------------------------------------------------------------------------------------------- las otras 6 páginas
# (services/dashboard_indicadores_paginas.py). Mismo permiso: require_acceso_indicadores.

from typing import Literal  # noqa: E402

from app.services import dashboard_indicadores_paginas as paginas  # noqa: E402


class PeriodoOut(BaseModel):
    anio: int
    mes: int | None


class PeriodosOut(BaseModel):
    meses: list[MesDisponible]
    anios: list[int]
    por_defecto: PeriodoOut | None


def _lista(valores: list[str] | None) -> list[str] | None:
    limpios = [v for v in (valores or []) if v.strip()]
    return limpios or None


@router.get("/periodos", response_model=PeriodosOut)
def periodos(
    pagina: Literal["tecnico", "faltantes", "agricultura", "ecosistemas", "resiliencia", "salud"] = Query(...),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    """Años y meses con datos de la página para el filtro «Año y Mes» y el período con el que abre."""
    return paginas.periodos(db, pagina)


@router.get("/tecnico-tipo-gasto/datos")
def tecnico_tipo_gasto(
    periodo: tuple[int, int | None] = Depends(_periodo),
    tipos: list[str] | None = Query(None, description="Segmentador «Tipos de Gasto» (varios); sin valores = todos"),
    tecnicos: list[str] | None = Query(None, description="Segmentador «Técnicos» (varios); sin valores = todos"),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return paginas.tecnico_tipo_gasto(db, *periodo, _lista(tipos), _lista(tecnicos))


@router.get("/registros-faltantes/datos")
def registros_faltantes(
    periodo: tuple[int, int | None] = Depends(_periodo),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return paginas.registros_faltantes(db, *periodo)


@router.get("/cuidagro/{pagina}/datos")
def cuidagro(
    pagina: Literal["agricultura", "ecosistemas", "resiliencia", "salud"],
    periodo: tuple[int, int | None] = Depends(_periodo),
    departamentos: list[str] | None = Query(None, description="Segmentador «Departamentos» (varios)"),
    municipios: list[str] | None = Query(None, description="Segmentador «Municipios» (varios)"),
    responsables: list[str] | None = Query(None, description="Segmentador «Responsable» (varios; no existe en Resiliencia ni en Salud)"),
    db: Session = Depends(get_db),
    _: UsuarioToken = Depends(require_acceso_indicadores),
) -> dict:
    return paginas.cuidagro(db, pagina, *periodo, _lista(departamentos), _lista(municipios), _lista(responsables))
