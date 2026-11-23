import { escalaNice } from "./formato";
import { Icono } from "./iconos";
import type { NombreIcono } from "./iconos";
import type { DatoHM, DatoValor } from "./tipos";
import { useMedida } from "./useMedida";

export const COLOR_HOMBRES = "#5C6BC0";
export const COLOR_MUJERES = "#9575CD";

function Cabecera({ icono, titulo, leyenda }: { icono: NombreIcono; titulo: string; leyenda?: { nombre: string; color: string }[] }) {
  return (
    <div className="ind-graf-cab">
      <div className="ind-graf-tit">
        <Icono nombre={icono} tam={22} />
        <span>{titulo}</span>
      </div>
      {leyenda && (
        <div className="ind-leyenda">
          {leyenda.map((l) => (
            <span key={l.nombre}>
              <i style={{ background: l.color }} />
              {l.nombre}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/** Barras horizontales (una por categoría, de mayor a menor): «Total por Técnico», etc. Con muchas categorías la lista
 * se desplaza dentro de la tarjeta. */
export function GraficaBarrasH({
  titulo,
  icono = "barras",
  datos,
  formato,
  color,
  leyenda,
}: {
  titulo: string;
  icono?: NombreIcono;
  datos: DatoValor[] | null;
  formato: (n: number) => string;
  color: string;
  leyenda?: string;
}) {
  const lista = datos ?? [];
  const maximo = Math.max(0, ...lista.map((d) => d.valor));
  return (
    <section className="ind-card ind-graf" aria-label={titulo}>
      <Cabecera icono={icono} titulo={titulo} leyenda={leyenda ? [{ nombre: leyenda, color }] : undefined} />
      <div className="ind-graf-lienzo">
        {!datos ? null : lista.length === 0 ? (
          <div className="ind-vacio">Sin datos</div>
        ) : (
          <div className="ind-barras">
            {lista.map((d) => (
              <div className="ind-barra" key={d.nombre} title={`${d.nombre}: ${formato(d.valor)}`}>
                <span className="n">{d.nombre}</span>
                <span className="pista">
                  <span className="b" style={{ width: `calc((100% - 78px) * ${maximo > 0 ? d.valor / maximo : 0})`, background: color }} />
                  <span className="q">{formato(d.valor)}</span>
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

/** Columnas verticales (una por categoría): «Total por Tipo de Gasto», «Kilos recolectados por departamento», etc. */
export function GraficaColumnas({
  titulo,
  icono = "columnas",
  datos,
  formato,
  formatoEje,
  color,
  leyenda,
}: {
  titulo: string;
  icono?: NombreIcono;
  datos: DatoValor[] | null;
  formato: (n: number) => string;
  /** Formato corto de las marcas del eje vertical (por defecto, el mismo de las etiquetas). */
  formatoEje?: (n: number) => string;
  color: (nombre: string, indice: number) => string;
  leyenda?: { nombre: string; color: string }[];
}) {
  const { ref, w, h } = useMedida<HTMLDivElement>();
  const lista = datos ?? [];
  const { tope, ticks } = escalaNice(Math.max(0, ...lista.map((d) => d.valor)), 4);
  const izq = 54;
  const der = 12;
  const arriba = 22;
  const girar = lista.length > 0 && (w - izq - der) / lista.length < 92;
  const abajo = girar ? 74 : 34;
  const ancho = Math.max(w - izq - der, 10);
  const alto = Math.max(h - arriba - abajo, 10);
  const paso = lista.length ? ancho / lista.length : ancho;
  const grosor = Math.min(Math.max(paso * 0.56, 8), 64);
  const y = (v: number) => arriba + alto - (v / tope) * alto;
  const recorte = (t: string, max: number) => (t.length > max ? t.slice(0, Math.max(max - 1, 1)) + "…" : t);

  return (
    <section className="ind-card ind-graf" aria-label={titulo}>
      <Cabecera icono={icono} titulo={titulo} leyenda={leyenda} />
      <div className="ind-graf-lienzo" ref={ref}>
        {!datos || w === 0 ? null : lista.length === 0 ? (
          <div className="ind-vacio">Sin datos</div>
        ) : (
          <svg width={w} height={h} role="img" aria-label={titulo}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={izq} x2={izq + ancho} y1={y(t)} y2={y(t)} stroke="var(--line)" strokeWidth="1" />
                <text x={izq - 8} y={y(t) + 4} textAnchor="end" fontSize="11">
                  {(formatoEje ?? formato)(t)}
                </text>
              </g>
            ))}
            {lista.map((d, i) => {
              const cx = izq + paso * i + paso / 2;
              const yy = y(d.valor);
              return (
                <g key={d.nombre}>
                  <rect x={cx - grosor / 2} y={yy} width={grosor} height={Math.max(arriba + alto - yy, 0)} rx="3" fill={color(d.nombre, i)}>
                    <title>{`${d.nombre}: ${formato(d.valor)}`}</title>
                  </rect>
                  <text x={cx} y={yy - 5} textAnchor="middle" fontSize="12" className="valor">
                    {formato(d.valor)}
                  </text>
                  <text
                    x={cx}
                    y={arriba + alto + 16}
                    textAnchor={girar ? "end" : "middle"}
                    fontSize="11.5"
                    transform={girar ? `rotate(-35 ${cx} ${arriba + alto + 16})` : undefined}
                  >
                    {recorte(d.nombre, girar ? 16 : Math.max(Math.floor(paso / 6.3), 6))}
                    <title>{d.nombre}</title>
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>
    </section>
  );
}

/** «Participantes por departamento (H/M)»: barras apiladas al 100 % (hombres #5C6BC0, mujeres #9575CD, colores del PBIX) con
 * la cantidad dentro de cada tramo. La altura de cada barra se ajusta a la tarjeta; con muchos departamentos se desplaza. */
export function GraficaApilada({ datos, titulo = "Participantes por departamento (H/M)" }: { datos: DatoHM[] | null; titulo?: string }) {
  const { ref, h } = useMedida<HTMLDivElement>();
  const lista = datos ?? [];
  const alturaFila = lista.length ? Math.min(Math.max(Math.floor((h - 12) / lista.length), 15), 32) : 24;
  return (
    <section className="ind-card ind-graf" aria-label={titulo}>
      <Cabecera
        icono="barras"
        titulo={titulo}
        leyenda={[
          { nombre: "Hombres", color: COLOR_HOMBRES },
          { nombre: "Mujeres", color: COLOR_MUJERES },
        ]}
      />
      <div className="ind-graf-lienzo" ref={ref}>
        {!datos ? null : lista.length === 0 ? (
          <div className="ind-vacio">Sin datos</div>
        ) : (
          <div className="ind-apilada">
            {lista.map((d) => {
              const total = d.hombres + d.mujeres;
              const ph = total > 0 ? (d.hombres / total) * 100 : 0;
              return (
                <div className="fila" key={d.nombre} style={{ height: alturaFila }} title={`${d.nombre}: ${d.hombres} hombres, ${d.mujeres} mujeres`}>
                  <span className="n">{d.nombre}</span>
                  <span className="pista">
                    {d.hombres > 0 && (
                      <span className="seg" style={{ width: `${ph}%`, background: COLOR_HOMBRES }}>
                        {ph >= 7 ? d.hombres : ""}
                      </span>
                    )}
                    {d.mujeres > 0 && (
                      <span className="seg" style={{ width: `${100 - ph}%`, background: COLOR_MUJERES }}>
                        {100 - ph >= 7 ? d.mujeres : ""}
                      </span>
                    )}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
