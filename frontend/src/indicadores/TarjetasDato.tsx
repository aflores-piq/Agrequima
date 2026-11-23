import { entero, q0 } from "./formato";
import { Icono } from "./iconos";
import type { NombreIcono } from "./iconos";
import type { TarjetaGenerica } from "./tipos";
import { COLOR_HOMBRES, COLOR_MUJERES } from "./GraficasBarras";

export function formatoTarjeta(t: TarjetaGenerica): string {
  return t.formato === "moneda" ? q0(t.valor) : entero(t.valor);
}

/** Tarjeta KPI con ícono de color (como las de «Resumen General», sin mini gráfica ni comparación): Viáticos y DTE. */
export function TarjetaDato({ tarjeta, icono, color }: { tarjeta: TarjetaGenerica; icono: NombreIcono; color: string }) {
  return (
    <div className="ind-card ind-kpi" data-kpi={tarjeta.clave}>
      <div className="ico" style={{ background: `${color}24`, color }}>
        <Icono nombre={icono} tam={30} grosor={1.9} />
      </div>
      <div className="txt">
        <div className="t">{tarjeta.titulo}</div>
        <div className="v">{formatoTarjeta(tarjeta)}</div>
      </div>
    </div>
  );
}

/** Tarjeta compacta de indicador (CuidAgro): título de hasta 3 líneas y el valor grande. */
export function TarjetaIndicador({ tarjeta, ancha = false }: { tarjeta: TarjetaGenerica; ancha?: boolean }) {
  return (
    <div className={`ind-card ind-ci${ancha ? " ancha" : ""}`} data-ci={tarjeta.titulo}>
      <div className="t" title={tarjeta.titulo}>
        {tarjeta.titulo}
      </div>
      <div className="v">{formatoTarjeta(tarjeta)}</div>
    </div>
  );
}

/** Tarjetas Hombres / Mujeres de las páginas de CuidAgro (en el PBIX llevan una imagen al lado del número). */
export function TarjetaGenero({ tipo, valor }: { tipo: "hombres" | "mujeres"; valor: number }) {
  const color = tipo === "hombres" ? COLOR_HOMBRES : COLOR_MUJERES;
  return (
    <div className="ind-card ind-gen" data-genero={tipo}>
      <div className="ico" style={{ background: `${color}26`, color }}>
        <Icono nombre={tipo === "hombres" ? "hombre" : "mujer"} tam={34} grosor={1.7} />
      </div>
      <div className="txt">
        <div className="t">{tipo === "hombres" ? "Hombres" : "Mujeres"}</div>
        <div className="v">{entero(valor)}</div>
      </div>
    </div>
  );
}
