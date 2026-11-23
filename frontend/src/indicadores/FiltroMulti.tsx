import { useEffect, useRef, useState } from "react";
import { Icono } from "./iconos";

/** Segmentador desplegable de varios valores («Departamentos», «Municipios», «Responsable», «Técnicos»). Sin selección =
 * todos (como un segmentador de Power BI sin nada marcado). */
export function FiltroMulti({
  titulo,
  opciones,
  valor,
  onCambiar,
  ancho = 190,
}: {
  titulo: string;
  opciones: string[];
  valor: string[];
  onCambiar: (v: string[]) => void;
  ancho?: number;
}) {
  const [abierto, setAbierto] = useState(false);
  const [buscar, setBuscar] = useState("");
  const contenedor = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!abierto) return;
    function fuera(e: MouseEvent) {
      if (contenedor.current && !contenedor.current.contains(e.target as Node)) setAbierto(false);
    }
    function tecla(e: KeyboardEvent) {
      if (e.key === "Escape") setAbierto(false);
    }
    document.addEventListener("mousedown", fuera);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("mousedown", fuera);
      document.removeEventListener("keydown", tecla);
    };
  }, [abierto]);

  const resumen = valor.length === 0 ? "Todos" : valor.length === 1 ? valor[0] : `${valor.length} seleccionados`;
  const visibles = opciones.filter((o) => o.toLowerCase().includes(buscar.trim().toLowerCase()));
  const alternar = (o: string) => onCambiar(valor.includes(o) ? valor.filter((x) => x !== o) : [...valor, o]);

  return (
    <div className="ind-filtro" ref={contenedor}>
      <button
        type="button"
        className="ind-pill ind-pill-multi"
        style={{ width: ancho }}
        aria-haspopup="listbox"
        aria-expanded={abierto}
        aria-label={`${titulo}: ${resumen}`}
        title={titulo}
        onClick={() => setAbierto((v) => !v)}
      >
        <span className="ind-pill-txt">
          <small>{titulo}</small>
          <b>{resumen}</b>
        </span>
        <Icono nombre="chevron" tam={16} />
      </button>
      {abierto && (
        <div className="ind-menu ind-menu-multi" role="listbox" aria-multiselectable="true" aria-label={titulo}>
          <h4>{titulo}</h4>
          {opciones.length > 8 && (
            <input className="ind-buscar" placeholder="Buscar" value={buscar} onChange={(e) => setBuscar(e.target.value)} aria-label={`Buscar en ${titulo}`} />
          )}
          <button type="button" className="ind-limpiar" onClick={() => onCambiar([])} disabled={valor.length === 0}>
            Quitar selección (todos)
          </button>
          {visibles.map((o) => (
            <label key={o} className="ind-opcion">
              <input type="checkbox" checked={valor.includes(o)} onChange={() => alternar(o)} />
              <span>{o}</span>
            </label>
          ))}
          {visibles.length === 0 && <div className="ind-opcion-vacia">Sin opciones</div>}
        </div>
      )}
    </div>
  );
}
