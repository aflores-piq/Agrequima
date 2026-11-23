import { entero } from "./formato";
import { Icono } from "./iconos";
import type { DatoMapa } from "./tipos";
import { useMedida } from "./useMedida";

// Contorno esquemático de Guatemala (lon, lat). Es una silueta aproximada, no un mapa oficial: solo ubica las burbujas.
const CONTORNO: [number, number][] = [
  [-92.23, 14.53], [-92.14, 14.97], [-92.24, 15.24], [-91.73, 16.07], [-90.45, 16.08], [-90.4, 16.41], [-91.17, 16.92],
  [-91.43, 17.25], [-90.99, 17.25], [-90.99, 17.81], [-89.15, 17.81], [-89.15, 15.9], [-88.93, 15.88], [-88.75, 15.83],
  [-88.6, 15.74], [-88.23, 15.73], [-88.4, 15.4], [-88.9, 15.28], [-89.15, 15.07], [-89.35, 14.43], [-89.55, 14.4],
  [-89.82, 14.04], [-90.1, 13.74], [-90.6, 13.85], [-91.2, 13.92], [-91.7, 14.15],
];
const LON0 = -92.5;
const LON1 = -88.0;
const LAT0 = 13.6;
const LAT1 = 18.0;
const COLOR_BURBUJA = "#66BB6A";

/** Mapa de burbujas de «Agricultura Sostenible» (tamaño = Calculos_Indicadores[CantidadGlobal] por departamento, color
 * #66BB6A del PBIX). Silueta esquemática de Guatemala con las burbujas en el centro aproximado de cada departamento. */
export function MapaGuatemala({ datos }: { datos: DatoMapa[] | null }) {
  const { ref, w, h } = useMedida<HTMLDivElement>();
  const lista = (datos ?? []).filter((d) => d.valor > 0);
  const maximo = Math.max(1, ...lista.map((d) => d.valor));

  // se mantiene la proporción real (un grado de longitud mide ~0,96 de uno de latitud)
  const relacion = ((LON1 - LON0) * 0.96) / (LAT1 - LAT0);
  const alto = Math.max(h - 4, 80);
  const ancho = Math.min(w - 8, alto * relacion);
  const escalaX = ancho / (LON1 - LON0);
  const escalaY = alto / (LAT1 - LAT0);
  const px = (lon: number) => (w - ancho) / 2 + (lon - LON0) * escalaX;
  const py = (lat: number) => 2 + (LAT1 - lat) * escalaY;
  const maxR = Math.max(Math.min(alto / 11, 24), 10);
  const puntos = CONTORNO.map(([lon, lat]) => `${px(lon).toFixed(1)},${py(lat).toFixed(1)}`).join(" ");
  const etiquetados = [...lista].sort((a, b) => b.valor - a.valor).slice(0, 5);

  return (
    <section className="ind-card ind-graf" aria-label="Mapa de participantes por departamento">
      <div className="ind-graf-cab">
        <div className="ind-graf-tit">
          <Icono nombre="mapa" tam={22} />
          <span>Mapa por departamento</span>
        </div>
        <div className="ind-leyenda">
          <span>
            <i style={{ background: COLOR_BURBUJA }} />
            Participantes
          </span>
        </div>
      </div>
      <div className="ind-graf-lienzo" ref={ref}>
        {!datos || w === 0 ? null : lista.length === 0 ? (
          <div className="ind-vacio">Sin datos</div>
        ) : (
          <svg width={w} height={h} role="img" aria-label="Burbujas por departamento">
            <polygon points={puntos} fill="var(--row-alt)" stroke="var(--line)" strokeWidth="1.5" strokeLinejoin="round" />
            {[...lista]
              .sort((a, b) => b.valor - a.valor)
              .map((d) => (
                <circle key={d.nombre} cx={px(d.lon)} cy={py(d.lat)} r={Math.max(Math.sqrt(d.valor / maximo) * maxR, 3)} fill={COLOR_BURBUJA} fillOpacity="0.72" stroke="#2E7D32" strokeWidth="1">
                  <title>{`${d.nombre}: ${entero(d.valor)}`}</title>
                </circle>
              ))}
            {etiquetados.map((d) => (
              <text key={d.nombre} x={px(d.lon)} y={py(d.lat) + Math.sqrt(d.valor / maximo) * maxR + 11} textAnchor="middle" fontSize="10.5" className="valor" stroke="var(--card)" strokeWidth="3" paintOrder="stroke">
                {d.nombre}
              </text>
            ))}
          </svg>
        )}
      </div>
    </section>
  );
}
