import { useState } from "react";
import { obtenerCuidAgro } from "./api";
import { FiltroAnioMes } from "./FiltroAnioMes";
import { FiltroMulti } from "./FiltroMulti";
import { GraficaApilada, GraficaColumnas } from "./GraficasBarras";
import { entero } from "./formato";
import { MapaGuatemala } from "./MapaGuatemala";
import { CabeceraPagina, EstadoPagina } from "./PaginaBase";
import { TablaGenerica } from "./TablaGenerica";
import { TarjetaGenero, TarjetaIndicador } from "./TarjetasDato";
import type { NombreIcono } from "./iconos";
import type { CuidAgroRespuesta, FiltrosCuidAgro, PaginaCuidAgro } from "./tipos";
import { useCarga, usePeriodo } from "./usePagina";

const VERDE = "#43A849";
const AZUL = "#1565C0";

const PAGINAS: Record<PaginaCuidAgro, { titulo: string; icono: NombreIcono; clase: string; responsable: boolean }> = {
  agricultura: { titulo: "Agricultura Sostenible", icono: "agricultura", clase: "pg-agri", responsable: true },
  ecosistemas: { titulo: "Ecosistemas y Ambiente", icono: "ecosistemas", clase: "pg-eco", responsable: true },
  resiliencia: { titulo: "Resiliencia", icono: "resiliencia", clase: "pg-res", responsable: false },
  salud: { titulo: "Salud", icono: "salud", clase: "pg-salud", responsable: false },
};

/** Las 4 páginas de CuidAgro comparten el molde: encabezado con filtros (Año y Mes, Departamentos, Municipios y, donde el
 * PBIX lo tiene, Responsable), tarjetas, gráficas y tabla con desplazamiento interno. Cada una trae sus propias tarjetas y gráficas. */
function PaginaCuidAgro({ pagina }: { pagina: PaginaCuidAgro }) {
  const cfg = PAGINAS[pagina];
  const { meses, periodo, setPeriodo, sinDatos, error: errorPeriodo } = usePeriodo(pagina);
  const [filtros, setFiltros] = useState<FiltrosCuidAgro>({ departamentos: [], municipios: [], responsables: [] });
  const { datos, error } = useCarga<CuidAgroRespuesta>(periodo ? () => obtenerCuidAgro(pagina, periodo, filtros) : null, [pagina, periodo, filtros]);
  const poner = (campo: keyof FiltrosCuidAgro) => (v: string[]) => setFiltros((f) => ({ ...f, [campo]: v }));

  return (
    <div className={`ind-page ${cfg.clase}`}>
      <CabeceraPagina icono={cfg.icono} titulo={cfg.titulo} subtitulo={datos?.titulo}>
        <FiltroMulti titulo="Departamentos" opciones={datos?.opciones.departamentos ?? filtros.departamentos} valor={filtros.departamentos} onCambiar={poner("departamentos")} ancho={176} />
        <FiltroMulti titulo="Municipios" opciones={datos?.opciones.municipios ?? filtros.municipios} valor={filtros.municipios} onCambiar={poner("municipios")} ancho={176} />
        {cfg.responsable && (
          <FiltroMulti titulo="Responsable" opciones={datos?.opciones.responsables ?? filtros.responsables} valor={filtros.responsables} onCambiar={poner("responsables")} ancho={176} />
        )}
        <FiltroAnioMes meses={meses} valor={periodo} onCambiar={setPeriodo} />
      </CabeceraPagina>

      {error || errorPeriodo || sinDatos ? (
        <EstadoPagina error={error ?? errorPeriodo} sinDatos={sinDatos} textoSinDatos="Todavía no hay datos cargados para esta página." />
      ) : (
        <Cuerpo pagina={pagina} datos={datos} />
      )}
    </div>
  );
}

function Cuerpo({ pagina, datos }: { pagina: PaginaCuidAgro; datos: CuidAgroRespuesta | null }) {
  const tarjetas = datos?.tarjetas ?? [];
  const genero = datos?.genero ?? { hombres: 0, mujeres: 0 };
  const tabla = <TablaGenerica datos={datos?.tabla ?? null} etiqueta={`Detalle de ${PAGINAS[pagina].titulo}`} />;

  if (pagina === "agricultura" || pagina === "ecosistemas") {
    // 11 (o 10) tarjetas de indicador en rejilla compacta y, a la derecha, Hombres y Mujeres apiladas
    const columnas = pagina === "agricultura" ? 6 : 5;
    return (
      <>
        <div className="ind-ci-fila">
          <div className="ind-ci-rejilla" style={{ gridTemplateColumns: `repeat(${columnas}, minmax(0, 1fr))` }}>
            {tarjetas.map((t) => (
              <TarjetaIndicador key={t.titulo} tarjeta={t} ancha={pagina === "agricultura" && t.titulo.startsWith("Promover posicionamiento")} />
            ))}
          </div>
          <div className="ind-gen-col">
            <TarjetaGenero tipo="hombres" valor={genero.hombres} />
            <TarjetaGenero tipo="mujeres" valor={genero.mujeres} />
          </div>
        </div>
        {pagina === "agricultura" ? (
          <div className="ind-graficas dos-asimetrica">
            <GraficaApilada datos={datos?.participantes ?? null} />
            <MapaGuatemala datos={datos?.mapa ?? null} />
          </div>
        ) : (
          <div className="ind-graficas">
            <GraficaApilada datos={datos?.participantes ?? null} />
            <GraficaColumnas titulo="Kilos recolectados por departamento" datos={datos?.kilos ?? null} formato={entero} color={() => VERDE} />
            <GraficaColumnas titulo="Litros gestionados por departamento" datos={datos?.litros ?? null} formato={entero} color={() => AZUL} />
          </div>
        )}
        {tabla}
      </>
    );
  }

  if (pagina === "resiliencia") {
    return (
      <>
        <div className="ind-cinco">
          {tarjetas.map((t) => (
            <TarjetaIndicador key={t.titulo} tarjeta={t} />
          ))}
          <TarjetaGenero tipo="hombres" valor={genero.hombres} />
          <TarjetaGenero tipo="mujeres" valor={genero.mujeres} />
        </div>
        <div className="ind-graficas">
          <GraficaApilada datos={datos?.participantes ?? null} />
          <GraficaColumnas titulo="Cantidad de huertos por departamento" datos={datos?.huertos ?? null} formato={entero} color={() => VERDE} />
          <GraficaColumnas titulo="Metros intervenidos por departamento" datos={datos?.metros ?? null} formato={entero} color={() => AZUL} />
        </div>
        {tabla}
      </>
    );
  }

  // salud: Total personas, Mujeres y Hombres (en ese orden, como el PBIX) y una sola gráfica ancha
  return (
    <>
      <div className="ind-tres">
        {tarjetas.map((t) => (
          <TarjetaIndicador key={t.titulo} tarjeta={t} />
        ))}
        <TarjetaGenero tipo="mujeres" valor={genero.mujeres} />
        <TarjetaGenero tipo="hombres" valor={genero.hombres} />
      </div>
      <div className="ind-graficas uno">
        <GraficaApilada datos={datos?.participantes ?? null} />
      </div>
      {tabla}
    </>
  );
}

export const AgriculturaSosteniblePage = () => <PaginaCuidAgro pagina="agricultura" />;
export const EcosistemasAmbientePage = () => <PaginaCuidAgro pagina="ecosistemas" />;
export const ResilienciaPage = () => <PaginaCuidAgro pagina="resiliencia" />;
export const SaludPage = () => <PaginaCuidAgro pagina="salud" />;
