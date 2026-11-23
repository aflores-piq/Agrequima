import { obtenerRegistrosFaltantes } from "./api";
import { FiltroAnioMes } from "./FiltroAnioMes";
import { DonaGenerica } from "./GraficaDona";
import { entero, q0 } from "./formato";
import { CabeceraPagina, EstadoPagina } from "./PaginaBase";
import { TablaGenerica } from "./TablaGenerica";
import { TarjetaDato } from "./TarjetasDato";
import type { NombreIcono } from "./iconos";
import type { FaltantesRespuesta } from "./tipos";
import { useCarga, usePeriodo } from "./usePagina";

// Colores de datos del PBIX: donas «Comparación de Montos / Documentos DTE vs Viáticos».
const COLORES: Record<string, string> = {
  "Total DTE": "#00838F",
  "Total Viáticos": "#424242",
  "Documentos DTE": "#00695C",
  "Total Documentos": "#6A1B9A",
};
const TARJETAS: Record<string, { icono: NombreIcono; color: string }> = {
  total_viaticos: { icono: "dinero", color: "#2B8FE0" },
  total_dte: { icono: "registros", color: "#00838F" },
  total_documentos: { icono: "documentos", color: "#6A1B9A" },
  documentos_dte: { icono: "documentos", color: "#05AA68" },
};

/** Indicadores > Viáticos > «Registros Faltantes de Carga» (título dinámico «Comparativo DTE vs Viáticos del …»). */
export function RegistrosFaltantesPage() {
  const { meses, periodo, setPeriodo, sinDatos, error: errorPeriodo } = usePeriodo("faltantes");
  const { datos, error } = useCarga<FaltantesRespuesta>(periodo ? () => obtenerRegistrosFaltantes(periodo) : null, [periodo]);

  return (
    <div className="ind-page pg-falt">
      <CabeceraPagina icono="registros" titulo="Registros Faltantes de Carga" subtitulo={datos?.titulo}>
        <FiltroAnioMes meses={meses} valor={periodo} onCambiar={setPeriodo} />
      </CabeceraPagina>

      {error || errorPeriodo || sinDatos ? (
        <EstadoPagina error={error ?? errorPeriodo} sinDatos={sinDatos} textoSinDatos="Todavía no hay datos de DTE ni de viáticos cargados." />
      ) : (
        <>
          <div className="ind-kpis">
            {datos
              ? datos.tarjetas.map((t) => <TarjetaDato key={t.clave} tarjeta={t} icono={TARJETAS[t.clave ?? ""].icono} color={TARJETAS[t.clave ?? ""].color} />)
              : [0, 1, 2, 3].map((i) => <div key={i} className="ind-card" />)}
          </div>
          <div className="ind-graficas dos">
            <DonaGenerica titulo="Comparación de Montos DTE vs Viáticos" datos={datos?.dona_montos ?? null} formato={q0} color={(n) => COLORES[n] ?? "#607D8B"} />
            <DonaGenerica titulo="Comparación de Documentos DTE vs Viáticos" datos={datos?.dona_documentos ?? null} formato={entero} color={(n) => COLORES[n] ?? "#607D8B"} />
          </div>
          <TablaGenerica datos={datos?.tabla ?? null} etiqueta="Registros DTE y su viático" vacio="Sin DTE emitidos en el período elegido" />
        </>
      )}
    </div>
  );
}
