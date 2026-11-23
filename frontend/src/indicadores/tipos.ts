/** Tipos de las respuestas de /api/dashboard/indicadores/resumen-general/* (ver backend/app/routers/dashboard_indicadores.py). */

export interface MesDisponible {
  anio: number;
  mes: number;
  etiqueta: string;
  filas: number;
}

export interface MesesRespuesta {
  meses: MesDisponible[];
  por_defecto: { anio: number; mes: number } | null;
}

export interface PuntoMes {
  anio: number;
  mes: number;
  valor: number;
}

export interface Tarjeta {
  clave: "total_viaticos" | "tecnicos_conductores" | "total_documentos" | "total_proveedores";
  etiqueta: string;
  formato: "moneda" | "entero";
  valor: number;
  valor_anio_anterior: number | null;
  variacion_pct: number | null;
  ultimos_12_meses: PuntoMes[];
}

export interface TarjetasRespuesta {
  anio: number;
  mes: number | null;
  etiqueta_mes: string;
  titulo: string;
  /** true si el mes elegido está incompleto: el % se compara contra el mismo período del año anterior. */
  periodo_parcial: boolean;
  dia_corte: number | null;
  texto_comparacion: string;
  tarjetas: Tarjeta[];
}

export interface PuntoAcumulado {
  mes: number;
  etiqueta: string;
  acumulado: number | null;
}

export interface AcumuladoRespuesta {
  anio: number;
  anio_anterior: number;
  mes: number | null;
  serie_actual: PuntoAcumulado[];
  serie_anterior: PuntoAcumulado[];
}

export interface DatoAgrupado {
  nombre: string;
  total_gastos: number;
}

export interface AgrupadoRespuesta {
  anio: number;
  mes: number | null;
  total: number;
  datos: DatoAgrupado[];
}

export interface FilaDetalle {
  fecha_documento: string | null;
  fecha_inicial: string | null;
  fecha_final: string | null;
  tecnico: string | null;
  tipo_gasto: string | null;
  motivo: string | null;
  total_factura: number;
  proveedor: string | null;
}

export interface DetalleRespuesta {
  anio: number;
  mes: number | null;
  total_factura: number;
  filas: FilaDetalle[];
}

/** Filtro «Año y Mes»: un mes, o el año completo si `mes` es null. */
export interface Periodo {
  anio: number;
  mes: number | null;
}

// ----------------------------------------------------------------------------- las otras 6 páginas

export interface PeriodosRespuesta {
  meses: MesDisponible[];
  anios: number[];
  por_defecto: Periodo | null;
}

export type TipoColumna = "fecha" | "texto" | "centro" | "numero" | "entero" | "decimal";

export interface ColumnaTabla {
  clave: string;
  titulo: string;
  tipo: TipoColumna;
  /** Ancho relativo (las columnas se reparten el ancho de la tabla en esa proporción). */
  ancho: number;
}

export interface TablaGenerica {
  columnas: ColumnaTabla[];
  filas: Record<string, string | number | boolean | null>[];
  totales: Record<string, number>;
}

export interface TarjetaGenerica {
  clave?: string;
  titulo: string;
  valor: number;
  formato: "entero" | "moneda";
}

export interface DatoValor {
  nombre: string;
  valor: number;
}

export interface DatoHM {
  nombre: string;
  hombres: number;
  mujeres: number;
}

export interface DatoMapa extends DatoValor {
  lat: number;
  lon: number;
}

export interface TecnicoRespuesta {
  anio: number;
  mes: number | null;
  titulo: string;
  total_viaticos: number;
  opciones: { tipos: string[]; tecnicos: string[] };
  por_tipo: DatoValor[];
  por_tecnico: DatoValor[];
  tabla: TablaGenerica;
}

export interface FaltantesRespuesta {
  anio: number;
  mes: number | null;
  titulo: string;
  tarjetas: TarjetaGenerica[];
  dona_montos: DatoValor[];
  dona_documentos: DatoValor[];
  tabla: TablaGenerica;
}

export interface CuidAgroRespuesta {
  anio: number;
  mes: number | null;
  titulo: string;
  opciones: { departamentos?: string[]; municipios?: string[]; responsables?: string[] };
  genero: { hombres: number; mujeres: number };
  tarjetas: TarjetaGenerica[];
  tabla: TablaGenerica;
  participantes: DatoHM[];
  mapa?: DatoMapa[];
  kilos?: DatoValor[];
  litros?: DatoValor[];
  huertos?: DatoValor[];
  metros?: DatoValor[];
}

export interface FiltrosCuidAgro {
  departamentos: string[];
  municipios: string[];
  responsables: string[];
}

export type PaginaCuidAgro = "agricultura" | "ecosistemas" | "resiliencia" | "salud";
export type PaginaPeriodos = "tecnico" | "faltantes" | PaginaCuidAgro;
