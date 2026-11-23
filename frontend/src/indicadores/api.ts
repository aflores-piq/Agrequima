import { apiClient } from "../api/client";
import type {
  AcumuladoRespuesta,
  AgrupadoRespuesta,
  CuidAgroRespuesta,
  DetalleRespuesta,
  FaltantesRespuesta,
  FiltrosCuidAgro,
  MesesRespuesta,
  PaginaCuidAgro,
  PaginaPeriodos,
  Periodo,
  PeriodosRespuesta,
  TarjetasRespuesta,
  TecnicoRespuesta,
} from "./tipos";

const BASE = "/dashboard/indicadores/resumen-general";
const RAIZ = "/dashboard/indicadores";

/** Parámetros de consulta del filtro «Año y Mes»: sin `mes` = año completo. */
function parametros(p: Periodo): Record<string, number> {
  return p.mes === null ? { anio: p.anio } : { anio: p.anio, mes: p.mes };
}

/** Los segmentadores de varios valores viajan como parámetros repetidos (?tipos=A&tipos=B). */
function serializar(params: Record<string, unknown>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (Array.isArray(v)) v.forEach((x) => q.append(k, String(x)));
    else if (v !== null && v !== undefined) q.append(k, String(v));
  }
  return q.toString();
}

export async function obtenerMeses(): Promise<MesesRespuesta> {
  return (await apiClient.get<MesesRespuesta>(`${BASE}/meses`)).data;
}

async function pedir<T>(ruta: string, p: Periodo): Promise<T> {
  return (await apiClient.get<T>(`${BASE}/${ruta}`, { params: parametros(p) })).data;
}

export const obtenerTarjetas = (p: Periodo) => pedir<TarjetasRespuesta>("tarjetas", p);
export const obtenerAcumulado = (p: Periodo) => pedir<AcumuladoRespuesta>("acumulado", p);
export const obtenerTiposGasto = (p: Periodo) => pedir<AgrupadoRespuesta>("tipos-gasto", p);
export const obtenerColaboradores = (p: Periodo) => pedir<AgrupadoRespuesta>("colaboradores", p);
export const obtenerDetalle = (p: Periodo) => pedir<DetalleRespuesta>("detalle", p);

export async function obtenerPeriodos(pagina: PaginaPeriodos): Promise<PeriodosRespuesta> {
  return (await apiClient.get<PeriodosRespuesta>(`${RAIZ}/periodos`, { params: { pagina } })).data;
}

export async function obtenerTecnicoTipoGasto(p: Periodo, tipos: string[], tecnicos: string[]): Promise<TecnicoRespuesta> {
  return (
    await apiClient.get<TecnicoRespuesta>(`${RAIZ}/tecnico-tipo-gasto/datos`, { params: { ...parametros(p), tipos, tecnicos }, paramsSerializer: serializar })
  ).data;
}

export async function obtenerRegistrosFaltantes(p: Periodo): Promise<FaltantesRespuesta> {
  return (await apiClient.get<FaltantesRespuesta>(`${RAIZ}/registros-faltantes/datos`, { params: parametros(p) })).data;
}

export async function obtenerCuidAgro(pagina: PaginaCuidAgro, p: Periodo, f: FiltrosCuidAgro): Promise<CuidAgroRespuesta> {
  return (
    await apiClient.get<CuidAgroRespuesta>(`${RAIZ}/cuidagro/${pagina}/datos`, { params: { ...parametros(p), ...f }, paramsSerializer: serializar })
  ).data;
}
