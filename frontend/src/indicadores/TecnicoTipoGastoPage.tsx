import { useState } from "react";
import { obtenerTecnicoTipoGasto } from "./api";
import { colorGasto, COLOR_BARRA } from "./colores";
import { FiltroAnioMes } from "./FiltroAnioMes";
import { FiltroMulti } from "./FiltroMulti";
import { GraficaBarrasH, GraficaColumnas } from "./GraficasBarras";
import { q0, qCorto } from "./formato";
import { CabeceraPagina, EstadoPagina } from "./PaginaBase";
import { TablaGenerica } from "./TablaGenerica";
import { TarjetaDato } from "./TarjetasDato";
import type { TecnicoRespuesta } from "./tipos";
import { useCarga, usePeriodo } from "./usePagina";

/** Indicadores > Viáticos > «Tecnico y tipo de gasto» (título dinámico «Control Detallado de Viáticos del …»). */
export function TecnicoTipoGastoPage() {
  const { meses, periodo, setPeriodo, sinDatos, error: errorPeriodo } = usePeriodo("tecnico");
  const [tipos, setTipos] = useState<string[]>([]);
  const [tecnicos, setTecnicos] = useState<string[]>([]);
  const { datos, error } = useCarga<TecnicoRespuesta>(periodo ? () => obtenerTecnicoTipoGasto(periodo, tipos, tecnicos) : null, [periodo, tipos, tecnicos]);

  const alternarTipo = (t: string) => setTipos((v) => (v.includes(t) ? v.filter((x) => x !== t) : [...v, t]));
  const tiposGrafica = datos?.por_tipo.map((d) => d.nombre) ?? [];

  return (
    <div className="ind-page pg-tec">
      <CabeceraPagina icono="tecnico" titulo="Tecnico y tipo de gasto" subtitulo={datos?.titulo}>
        <FiltroMulti titulo="Técnicos" opciones={datos?.opciones.tecnicos ?? tecnicos} valor={tecnicos} onCambiar={setTecnicos} ancho={210} />
        <FiltroAnioMes meses={meses} valor={periodo} onCambiar={setPeriodo} />
      </CabeceraPagina>

      {error || errorPeriodo || sinDatos ? (
        <EstadoPagina error={error ?? errorPeriodo} sinDatos={sinDatos} textoSinDatos="Todavía no hay datos de viáticos cargados." />
      ) : (
        <>
          <div className="ind-fila-tec">
            <section className="ind-card ind-chips" aria-label="Tipos de Gasto">
              <div className="ind-chips-tit">Tipos de Gasto</div>
              <div className="ind-chips-lista" role="group" aria-label="Tipos de Gasto">
                {(datos?.opciones.tipos ?? []).map((t) => (
                  <button key={t} type="button" className={`ind-chip${tipos.includes(t) ? " sel" : ""}`} aria-pressed={tipos.includes(t)} onClick={() => alternarTipo(t)}>
                    <i style={{ background: colorGasto(t, 0) }} />
                    {t}
                  </button>
                ))}
              </div>
            </section>
            {datos ? (
              <TarjetaDato tarjeta={{ clave: "total_viaticos", titulo: "Total Viáticos", valor: datos.total_viaticos, formato: "moneda" }} icono="dinero" color="#2B8FE0" />
            ) : (
              <div className="ind-card" />
            )}
          </div>
          <div className="ind-graficas dos">
            <GraficaColumnas
              titulo="Total por Tipo de Gasto"
              datos={datos?.por_tipo ?? null}
              formato={q0}
              formatoEje={qCorto}
              color={colorGasto}
              leyenda={tiposGrafica.map((t, i) => ({ nombre: t, color: colorGasto(t, i) }))}
            />
            <GraficaBarrasH titulo="Total por Técnico" datos={datos?.por_tecnico ?? null} formato={q0} color={COLOR_BARRA} leyenda="Viáticos" />
          </div>
          <TablaGenerica datos={datos?.tabla ?? null} etiqueta="Detalle de viáticos por técnico y tipo de gasto" />
        </>
      )}
    </div>
  );
}
