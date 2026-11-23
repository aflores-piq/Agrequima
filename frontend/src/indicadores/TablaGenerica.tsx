import { entero, fechaDMA, num2 } from "./formato";
import type { ColumnaTabla, TablaGenerica as Tabla } from "./tipos";

function formatear(col: ColumnaTabla, v: string | number | boolean | null): string {
  if (v === null || v === undefined || v === "") return "";
  switch (col.tipo) {
    case "fecha":
      return fechaDMA(String(v));
    case "entero":
      return entero(Number(v));
    case "decimal":
      return num2(Number(v));
    default:
      return String(v);
  }
}

const CLASE: Record<ColumnaTabla["tipo"], string> = {
  fecha: "fecha",
  texto: "",
  centro: "centro",
  numero: "centro",
  entero: "num",
  decimal: "num",
};

/** Tabla de detalle con las columnas exactas del PBIX (las define el servidor). Encabezado y fila «Total» fijos; las
 * filas se desplazan dentro de la tarjeta. Una fila con `resaltada` va en amarillo (#FFFF99), como Calculos_DTE[ColorFilaDTE]. */
export function TablaGenerica({ datos, etiqueta, vacio = "Sin registros para el período elegido" }: { datos: Tabla | null; etiqueta: string; vacio?: string }) {
  const columnas = datos?.columnas ?? [];
  const filas = datos?.filas ?? [];
  const suma = columnas.reduce((s, c) => s + c.ancho, 0) || 1;
  const primerTotal = datos ? columnas.findIndex((c) => c.clave in datos.totales) : -1;

  return (
    <section className="ind-card ind-tabla" aria-label={etiqueta}>
      <div className="ind-tabla-scroll">
        <table>
          <colgroup>
            {columnas.map((c) => (
              <col key={c.clave} style={{ width: `${(c.ancho / suma) * 100}%` }} />
            ))}
          </colgroup>
          <thead>
            <tr>
              {columnas.map((c) => (
                <th key={c.clave} title={c.titulo}>
                  {c.titulo}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((f, i) => (
              <tr key={i} className={f.resaltada ? "resaltada" : undefined}>
                {columnas.map((c) => {
                  const t = formatear(c, f[c.clave] ?? null);
                  return (
                    <td key={c.clave} className={CLASE[c.tipo]} title={c.tipo === "texto" ? t : undefined}>
                      {t}
                    </td>
                  );
                })}
              </tr>
            ))}
            {datos && filas.length === 0 && (
              <tr>
                <td colSpan={Math.max(columnas.length, 1)} className="centro" style={{ height: 64 }}>
                  {vacio}
                </td>
              </tr>
            )}
          </tbody>
          {datos && primerTotal >= 0 && (
            <tfoot>
              <tr>
                <td colSpan={Math.max(primerTotal, 1)}>Total</td>
                {columnas.slice(Math.max(primerTotal, 1)).map((c) => (
                  <td key={c.clave} className={CLASE[c.tipo] === "num" ? "num" : undefined}>
                    {c.clave in datos.totales ? (c.tipo === "entero" ? entero(datos.totales[c.clave]) : num2(datos.totales[c.clave])) : ""}
                  </td>
                ))}
              </tr>
            </tfoot>
          )}
        </table>
      </div>
    </section>
  );
}
