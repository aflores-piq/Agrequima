import { colorGasto } from "./colores";
import { q0 } from "./formato";
import { Icono } from "./iconos";
import type { NombreIcono } from "./iconos";
import type { AgrupadoRespuesta, DatoValor } from "./tipos";
import { useMedida } from "./useMedida";

/** Dona con la leyenda a un lado (con el valor de cada porción) y el total en el centro. Sirve para «Distribución de
 * Viáticos por Tipo de Gasto» y para las dos donas «Comparación de … DTE vs Viáticos». */
export function DonaGenerica({
  titulo,
  icono = "dona",
  datos,
  formato,
  color,
  etiquetaCentro = "Total",
}: {
  titulo: string;
  icono?: NombreIcono;
  datos: DatoValor[] | null;
  formato: (n: number) => string;
  color: (nombre: string, indice: number) => string;
  etiquetaCentro?: string;
}) {
  const { ref, w, h } = useMedida<HTMLDivElement>();
  const lista = (datos ?? []).filter((d) => d.valor > 0);
  const total = lista.reduce((s, d) => s + d.valor, 0);

  const diametro = Math.max(Math.min(h - 24, Math.round(w * 0.5), 230), 80);
  const grosor = Math.round(diametro * 0.2);
  const radio = (diametro - grosor) / 2;
  const circ = 2 * Math.PI * radio;
  let acumulado = 0;

  return (
    <section className="ind-card ind-graf" aria-label={titulo}>
      <div className="ind-graf-cab">
        <div className="ind-graf-tit">
          <Icono nombre={icono} tam={22} />
          <span>{titulo}</span>
        </div>
      </div>
      <div className="ind-graf-lienzo" ref={ref}>
        {!datos || w === 0 ? null : lista.length === 0 ? (
          <div className="ind-vacio">Sin datos</div>
        ) : (
          <div className="ind-dona">
            <svg className="ind-dona-svg" width={diametro} height={diametro} role="img" aria-label={titulo}>
              <g transform={`rotate(-90 ${diametro / 2} ${diametro / 2})`}>
                {lista.map((d, i) => {
                  const largo = (d.valor / total) * circ;
                  const desplazamiento = -acumulado;
                  acumulado += largo;
                  return (
                    <circle
                      key={d.nombre}
                      cx={diametro / 2}
                      cy={diametro / 2}
                      r={radio}
                      fill="none"
                      stroke={color(d.nombre, i)}
                      strokeWidth={grosor}
                      strokeDasharray={`${Math.max(largo - 1.5, 0)} ${circ - Math.max(largo - 1.5, 0)}`}
                      strokeDashoffset={desplazamiento}
                    >
                      <title>{`${d.nombre}: ${formato(d.valor)}`}</title>
                    </circle>
                  );
                })}
              </g>
              <text x="50%" y={diametro / 2 - 2} textAnchor="middle" fontSize="12" style={{ fill: "var(--muted)" }}>
                {etiquetaCentro}
              </text>
              <text x="50%" y={diametro / 2 + 18} textAnchor="middle" fontSize={diametro > 170 ? 20 : 16} fontWeight="700" style={{ fill: "var(--text)" }}>
                {formato(total)}
              </text>
            </svg>
            <div className="ind-dona-leyenda">
              {lista.map((d, i) => (
                <div key={d.nombre} title={`${d.nombre}: ${formato(d.valor)}`}>
                  <i style={{ background: color(d.nombre, i) }} />
                  <span className="n">{d.nombre}</span>
                  <span className="q">{formato(d.valor)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

/** «Distribución de Viáticos por Tipo de Gasto» (Resumen General): colores de datos del PBIX. */
export function GraficaDona({ datos }: { datos: AgrupadoRespuesta | null }) {
  return (
    <DonaGenerica
      titulo="Distribución de Viáticos por Tipo de Gasto"
      datos={datos ? datos.datos.map((d) => ({ nombre: d.nombre, valor: d.total_gastos })) : null}
      formato={q0}
      color={colorGasto}
    />
  );
}
