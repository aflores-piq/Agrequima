export interface RankingItem {
  etiqueta: string;
  cif_usd: number;
}

export interface RankingItemKilolitros {
  etiqueta: string;
  kilolitros: number;
}

export interface ResumenItem {
  etiqueta: string;
  transacciones: number;
  cif_usd: number;
  porcentaje_del_total: number;
}

export interface ComparacionMensual {
  mes: number;
  cif_usd_actual: number;
  cif_usd_anterior: number;
}

export interface ComparacionAcumuladaMensual {
  mes: number;
  cif_usd_actual_acumulado: number;
  cif_usd_anterior_acumulado: number;
}

export interface PuntoAcumuladoAnual {
  mes: number;
  cif_usd_acumulado: number;
}

export interface SerieAcumuladoAnual {
  anio: number;
  puntos: PuntoAcumuladoAnual[];
}

export interface KpisPlaguicidas {
  cif_total_usd: number;
  cif_total_q: number;
  registros: number;
  ingredientes_activos: number;
}

export interface DetalleTransaccionPlaguicida {
  mes: number | null;
  anio: number | null;
  fecha: string | null;
  recibointerno: string | null;
  serie_sat: string | null;
  numero_recibo_sat: string | null;
  aplicacion: string | null;
  importador: string | null;
  producto: string | null;
  ingrediente_act: string | null;
  exportador: string | null;
  origen: string | null;
  porcentaje: number | null;
  cantidad: number | null;
  unidad_medida: string | null;
  cif_usd: number | null;
  cif_q: number | null;
  tipo_cambio: string | null;
  institucion: string | null;
  umsp: number | null;
  grupo: string | null;
  codigo_agrupador: string | null;
}

/** Filas del detalle de un mes (1-12) dentro del rango y los filtros vigentes: opciones del selector «Mes» de la tabla. */
export interface MesDetalle {
  mes: number;
  filas: number;
}

export interface PaginaDetallePlaguicidas {
  total: number;
  pagina: number;
  tamano_pagina: number;
  filas: DetalleTransaccionPlaguicida[];
  mes_detalle: number | null;
  meses: MesDetalle[];
}

export interface NombreComercialItem {
  producto: string;
  grupo: string | null;
  aplicacion: string | null;
  importador: string | null;
  origen: string | null;
  cantidad: number;
  unidad_medida: string | null;
  cif_usd: number;
  cif_q: number;
  categoria_aplicacion: string;
}

export interface GrupoItem {
  grupo: string;
  porcentaje_del_total: number;
  aplicacion_principal: string | null;
  cantidad: number;
  unidad_medida: string | null;
  cif_usd: number;
  cif_q: number;
  categoria_aplicacion: string;
}

export interface DashboardPlaguicidasResponse {
  anio_actual: number;
  anio_anterior: number;
  mes_seleccionado: number;
  mes_maximo: number;
  mes_desde: number;
  kpis: KpisPlaguicidas;
  comparacion_acumulada_mensual: ComparacionAcumuladaMensual[];
  comparacion_mensual: ComparacionMensual[];
  comparativo_acumulado_multianual: SerieAcumuladoAnual[];
  diversificacion_aplicacion: RankingItem[];
  top_ingredientes: RankingItem[];
  top_ingredientes_kilolitros: RankingItemKilolitros[];
  top_importadores: RankingItem[];
  top_importadores_kilolitros: RankingItemKilolitros[];
  top_origenes: ResumenItem[];
  tabla_nombres_comerciales: NombreComercialItem[];
  tabla_grupos: GrupoItem[];
  detalle: PaginaDetallePlaguicidas;
}

export interface KpisNutrientes {
  cif_total_usd: number;
  cif_total_q: number;
  registros: number;
  empresas: number;
}

export interface DetalleLicenciaNutriente {
  mes: number | null;
  aduana: string | null;
  no_licencia: string | null;
  no_registro: string | null;
  nombre_comercial: string | null;
  empresa_importadora: string | null;
  fecha_emision: string | null;
  unidad: string | null;
}

export interface PaginaDetalleNutrientes {
  total: number;
  pagina: number;
  tamano_pagina: number;
  filas: DetalleLicenciaNutriente[];
  mes_detalle: number | null;
  meses: MesDetalle[];
}

export interface FormulaComponenteItem {
  componente: string;
  porcentaje_del_total: number;
  concentracion_principal: string | null;
  cantidad: number;
  unidad: string | null;
  cif_usd: number;
  cif_q: number;
}

export interface DashboardNutrientesResponse {
  anio_actual: number;
  anio_anterior: number;
  mes_seleccionado: number;
  mes_maximo: number;
  mes_desde: number;
  kpis: KpisNutrientes;
  comparacion_acumulada_mensual: ComparacionAcumuladaMensual[];
  comparacion_mensual: ComparacionMensual[];
  comparativo_acumulado_multianual: SerieAcumuladoAnual[];
  top_formulas: RankingItem[];
  top_empresas_importadoras: RankingItem[];
  top_paises_origen: ResumenItem[];
  top_aduanas: RankingItem[];
  tabla_formulas_componentes: FormulaComponenteItem[];
  detalle: PaginaDetalleNutrientes;
}

export interface DashboardFiltrosPlaguicidas {
  anio?: number;
  mes?: number;
  mesDesde?: number;
  origen?: string[];
  ingredienteAct?: string[];
  aplicacion?: string[];
  producto?: string[];
  pagina?: number;
  tamanoPagina?: number;
  /** Mes (1-12) elegido en el selector de la tabla de detalle; sin él, todos los del rango. Solo afecta al detalle. */
  mesDetalle?: number;
}

export interface DashboardFiltrosNutrientes {
  anio?: number;
  mes?: number;
  mesDesde?: number;
  nombreComercial?: string[];
  nombreComercialRaw?: string[];
  origen?: string[];
  componente?: string[];
  pagina?: number;
  tamanoPagina?: number;
  /** Mes (1-12) elegido en el selector de la tabla de detalle; sin él, todos los del rango. Solo afecta al detalle. */
  mesDetalle?: number;
}

export interface OpcionesFiltroPlaguicidas {
  anios: number[];
  origenes: string[];
  aplicaciones: string[];
  ingredientes_activos: string[];
  productos: string[];
}

export interface OpcionesFiltroNutrientes {
  anios: number[];
  paises_origen: string[];
  componentes: string[];
  nombres_comerciales: string[];
  nombres_comerciales_raw: string[];
}
