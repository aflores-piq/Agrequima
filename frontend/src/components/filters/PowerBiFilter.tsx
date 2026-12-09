import { useEffect, useRef, useState, type ChangeEvent } from "react";

/** Estilo de filtro calcado del reporte original de Power BI (ver
 * docs/legacy/referencia-dashboards/): cabecera de color sólido con el
 * nombre del filtro, y debajo un control oscuro con borde gris.
 * Plaguicidas usa el teal original; Nutrientes usa naranja para combinar
 * con el acento propio de sus gráficos (antes ambos dashboards
 * compartían el mismo teal en la fila de filtros). */
export type FilterTheme = "teal" | "orange" | "gris";

// En modo claro, el chip de cabecera usa un tono más suave (500 en vez
// de 900): el 900 original se veía demasiado fuerte/oscuro sobre el
// fondo claro de la página. A 500 el fondo ya es demasiado claro para
// texto blanco (contraste ~2.5:1, insuficiente para texto pequeño), así
// que el texto en modo claro pasa a un tono oscuro del mismo hue en vez
// de blanco. En modo oscuro se deja exactamente igual que antes
// (900/300), porque ahí sí combina bien con el resto de la interfaz
// oscura.
const TEMAS: Record<FilterTheme, { wrapper: string; header: string }> = {
  teal: {
    wrapper: "overflow-hidden rounded-sm bg-teal-500 dark:bg-teal-900",
    header: "px-2 pt-1 pb-1 text-[10px] font-semibold uppercase tracking-wide text-teal-950 dark:text-teal-300",
  },
  orange: {
    wrapper: "overflow-hidden rounded-sm bg-orange-500 dark:bg-orange-900",
    header: "px-2 pt-1 pb-1 text-[10px] font-semibold uppercase tracking-wide text-orange-950 dark:text-orange-300",
  },
  // Financiero -- gris neutro, mismo tono que las tarjetas KPI
  // (FINANCIERO_SURFACE, ver TablaGrupoExpandible.tsx), NO azul
  // (confirmado comparando 3 versiones contra la referencia). Antes era
  // un hex fijo (#1e293b) que se quedaba oscuro en modo claro, igual
  // que las tarjetas -- ahora sigue el mismo patrón claro/oscuro que
  // teal/orange (chip claro + texto oscuro en modo claro, #444444 +
  // texto claro en oscuro).
  gris: {
    wrapper: "overflow-hidden rounded-sm bg-slate-300 dark:bg-[#444444]",
    // Sin `uppercase`: en Power BI el título del segmentador dice "Año y Mes" (mayúscula solo inicial).
    header: "px-2 pt-1 pb-1 text-[10px] font-semibold tracking-wide text-slate-900 dark:text-slate-300",
  },
};

const VALUE_WRAPPER_CLASS = "relative px-1.5 pb-1.5";

// Ancho FIJO opcional (prop `anchoFijo`), usado SOLO por "Importaciones"
// (dentro del Financiero): ahí el filtro de solo-Año debe verse del
// MISMO tamaño de caja que el de Año+Mes de las demás pantallas del
// módulo (misma esquina superior derecha, mismo top, mismo ancho),
// aunque le sobre espacio -- así lo pidió el usuario explícitamente.
// Detrás de un prop opt-in (no el default) para no afectar el ancho ya
// aprobado de FilterYearMonth en Presupuestos/Otros informes, que se
// autodimensiona a su contenido igual que siempre.
const ANCHO_CAJA_FILTRO = "w-56";
// El "chip" de cabecera (TEMAS, arriba) es un color fijo por dashboard y
// no responde al tema — pero el control en sí (input, flecha, dropdown,
// checkboxes) sí debe verse bien en claro y oscuro, así que usa los
// tokens semánticos (bg-app/bg-surface/text-ink, ver index.css) en vez
// de colores slate fijos.
const CONTROL_CLASS =
  "w-full appearance-none rounded-[2px] border border-line-strong bg-app px-2 py-1 text-xs text-ink placeholder:text-ink-faint focus:outline-none focus:ring-1 focus:ring-line-strong";

function Chevron() {
  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none absolute right-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-ink-faint"
      viewBox="0 0 20 20"
      fill="currentColor"
    >
      <path
        fillRule="evenodd"
        d="M5.23 7.21a.75.75 0 011.06.02L10 11.19l3.71-3.96a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z"
        clipRule="evenodd"
      />
    </svg>
  );
}

/** Año y "hasta el mes" como UN solo filtro visual (igual que "2026 +
 * Julio" en Power BI): una sola cabecera y una sola caja con borde, con
 * dos <select> anidados adentro en vez de dos cajas independientes una
 * junto a la otra.
 *
 * Si se pasa `onChangeMesDesde` (solo Plaguicidas y Nutrientes) la caja
 * pasa a tener TRES selectores -- Año, Desde y Hasta -- cada uno con su
 * rótulo encima, en la misma fila de cabecera de siempre (misma altura
 * que la versión de dos selectores). `mes` es el "Hasta". Sin esa prop el
 * componente se ve y se comporta exactamente igual que antes
 * (Financiero y demás pantallas). */
export function FilterYearMonth({
  label = "Año",
  anio,
  mes,
  onChangeAnio,
  onChangeMes,
  aniosOpciones,
  mesesOpciones,
  mesDesde,
  onChangeMesDesde,
  mesesDesdeOpciones,
  theme = "teal",
  anchoFijo = false,
}: {
  label?: string;
  anio: string;
  mes: string;
  onChangeAnio: (v: string) => void;
  onChangeMes: (v: string) => void;
  aniosOpciones: string[];
  mesesOpciones: { value: string; label: string }[];
  mesDesde?: string;
  onChangeMesDesde?: (v: string) => void;
  mesesDesdeOpciones?: { value: string; label: string }[];
  theme?: FilterTheme;
  anchoFijo?: boolean;
}) {
  const { wrapper, header } = TEMAS[theme];
  if (onChangeMesDesde) {
    const rotulo = header.replace("px-2", "px-0.5");
    const columnas = [
      { rotulo: label, ancho: "flex-[0.8]", valor: anio, cambiar: onChangeAnio, opciones: aniosOpciones.map((a) => ({ value: a, label: a })) },
      { rotulo: "Desde", ancho: "flex-[1.1]", valor: mesDesde ?? "1", cambiar: onChangeMesDesde, opciones: mesesDesdeOpciones ?? mesesOpciones },
      { rotulo: "Hasta", ancho: "flex-[1.1]", valor: mes, cambiar: onChangeMes, opciones: mesesOpciones },
    ];
    return (
      <div className={anchoFijo ? `${wrapper} ${ANCHO_CAJA_FILTRO}` : wrapper}>
        <div className="flex gap-1 px-1.5">
          {columnas.map((c) => (
            <div key={c.rotulo} className={`min-w-0 ${c.ancho}`}>
              <div className={rotulo}>{c.rotulo}</div>
              <div className="relative pb-1.5">
                <select
                  value={c.valor}
                  onChange={(e: ChangeEvent<HTMLSelectElement>) => c.cambiar(e.target.value)}
                  className={CONTROL_CLASS}
                  aria-label={c.rotulo}
                >
                  {c.opciones.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </select>
                <Chevron />
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }
  return (
    <div className={anchoFijo ? `${wrapper} ${ANCHO_CAJA_FILTRO}` : wrapper}>
      <div className={header}>{label}</div>
      <div className="flex items-center gap-1 px-1.5 pb-1.5">
        <div className="relative min-w-0 flex-1">
          <select
            value={anio}
            onChange={(e: ChangeEvent<HTMLSelectElement>) => onChangeAnio(e.target.value)}
            className={CONTROL_CLASS}
            aria-label="Año"
          >
            {aniosOpciones.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
          <Chevron />
        </div>
        <span className="text-xs text-ink-faint">+</span>
        <div className="relative min-w-[112px] flex-[1.4]">
          <select
            value={mes}
            onChange={(e: ChangeEvent<HTMLSelectElement>) => onChangeMes(e.target.value)}
            className={CONTROL_CLASS}
            aria-label="Hasta el mes"
          >
            {mesesOpciones.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>
          <Chevron />
        </div>
      </div>
    </div>
  );
}

/** Filtro de "solo Año" -- mismo envoltorio visual que FilterYearMonth
 * (cabecera + caja con borde), pero con un único <select>, para las
 * pantallas del Grupo 2 (Año solamente) del módulo Financiero:
 * "Ingresos por importación" e "Ingresos por importación comparativo". */
export function FilterYear({
  label = "Año",
  anio,
  onChangeAnio,
  aniosOpciones,
  theme = "teal",
  anchoFijo = false,
}: {
  label?: string;
  anio: string;
  onChangeAnio: (v: string) => void;
  aniosOpciones: string[];
  theme?: FilterTheme;
  anchoFijo?: boolean;
}) {
  const { wrapper, header } = TEMAS[theme];
  return (
    <div className={anchoFijo ? `${wrapper} ${ANCHO_CAJA_FILTRO}` : wrapper}>
      <div className={header}>{label}</div>
      <div className="px-1.5 pb-1.5">
        <div className="relative min-w-[96px]">
          <select
            value={anio}
            onChange={(e: ChangeEvent<HTMLSelectElement>) => onChangeAnio(e.target.value)}
            className={CONTROL_CLASS}
            aria-label="Año"
          >
            {aniosOpciones.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
          <Chevron />
        </div>
      </div>
    </div>
  );
}

/** Filtro de UNA sola elección (<select>) con el mismo envoltorio que los demás filtros del dashboard (cabecera de color +
 * control oscuro). Lo usa el selector «Mes» de la tabla de detalle, que vive encima de la tabla y no en la fila de filtros. */
export function FilterSelect({
  label,
  value,
  onChange,
  opciones,
  theme = "teal",
  className = "",
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  opciones: { value: string; label: string }[];
  theme?: FilterTheme;
  className?: string;
}) {
  const { wrapper, header } = TEMAS[theme];
  return (
    <div className={`${wrapper} ${className}`}>
      <div className={header}>{label}</div>
      <div className="px-1.5 pb-1.5">
        <div className="relative">
          <select
            value={value}
            onChange={(e: ChangeEvent<HTMLSelectElement>) => onChange(e.target.value)}
            className={CONTROL_CLASS}
            aria-label={label}
          >
            {opciones.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
          <Chevron />
        </div>
      </div>
    </div>
  );
}

function Checkbox({ marcado }: { marcado: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-sm border ${
        marcado ? "border-ink bg-ink" : "border-line-strong"
      }`}
    >
      {marcado && (
        <svg viewBox="0 0 12 12" className="h-2.5 w-2.5 text-app" fill="currentColor">
          <path d="M4.7 8.3 2.1 5.7l.9-.9 1.7 1.7 4.3-4.3.9.9z" />
        </svg>
      )}
    </span>
  );
}

/** Combobox con búsqueda y selección múltiple (dropdown + campo de texto
 * integrado + casillas), igual al buscador de los slicers de Power BI
 * pero permitiendo marcar varios valores a la vez (semántica OR en el
 * backend — ver _filtro_grupo/_filtro_producto_agrupado y los `.in_()`
 * en dashboard_plaguicidas.py / dashboard_nutrientes.py). Al escribir,
 * filtra la lista desplegada por coincidencia parcial en cualquier parte
 * del texto (sin distinguir mayúsculas/minúsculas). Marcar/desmarcar una
 * opción no cierra el dropdown, para poder seguir marcando más; "Todos"
 * desmarca todo. */
export function FilterMultiCombobox({
  label,
  values,
  onChange,
  options,
  placeholder = "Todos",
  theme = "teal",
}: {
  label: string;
  values: string[];
  onChange: (v: string[]) => void;
  options: string[];
  placeholder?: string;
  theme?: FilterTheme;
}) {
  const { wrapper, header } = TEMAS[theme];
  const [abierto, setAbierto] = useState(false);
  const [busqueda, setBusqueda] = useState("");
  const contenedorRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClickFuera(e: MouseEvent) {
      if (contenedorRef.current && !contenedorRef.current.contains(e.target as Node)) {
        setAbierto(false);
        setBusqueda("");
      }
    }
    document.addEventListener("mousedown", onClickFuera);
    return () => document.removeEventListener("mousedown", onClickFuera);
  }, []);

  const filtradas = busqueda
    ? options.filter((o) => o.toLowerCase().includes(busqueda.toLowerCase()))
    : options;

  function alternar(v: string) {
    onChange(values.includes(v) ? values.filter((x) => x !== v) : [...values, v]);
  }

  function limpiarTodos() {
    onChange([]);
    setBusqueda("");
    setAbierto(false);
  }

  const textoValor =
    values.length === 0 ? "" : values.length === 1 ? values[0] : `${values.length} seleccionados`;

  return (
    <div className="relative" ref={contenedorRef}>
      <div className={wrapper}>
        <div className={header}>{label}</div>
        <div className={VALUE_WRAPPER_CLASS}>
          <input
            value={abierto ? busqueda : textoValor}
            onChange={(e) => setBusqueda(e.target.value)}
            onFocus={() => {
              setAbierto(true);
              setBusqueda("");
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                setAbierto(false);
                setBusqueda("");
              } else if (e.key === "Enter" && filtradas.length > 0) {
                alternar(filtradas[0]);
                setBusqueda("");
              }
            }}
            placeholder={placeholder}
            title={values.length > 1 ? values.join(", ") : undefined}
            className={CONTROL_CLASS}
            autoComplete="off"
          />
          <Chevron />
        </div>
      </div>
      {abierto && (
        <div className="absolute left-1.5 right-1.5 top-full z-20 mt-1 max-h-56 overflow-y-auto rounded-[2px] border border-line bg-surface shadow-lg">
          <button
            type="button"
            onMouseDown={(e) => e.preventDefault()}
            onClick={limpiarTodos}
            className="block w-full px-2 py-1 text-left text-xs text-ink-muted hover:bg-surface-hover"
          >
            {placeholder}
          </button>
          {filtradas.length === 0 && <p className="px-2 py-1 text-xs text-ink-faint">Sin coincidencias</p>}
          {filtradas.map((o) => {
            const marcado = values.includes(o);
            return (
              <button
                key={o}
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => alternar(o)}
                className={`flex w-full items-center gap-2 px-2 py-1 text-left text-xs hover:bg-surface-hover ${
                  marcado ? "bg-surface-hover text-ink" : "text-ink-muted"
                }`}
                title={o}
              >
                <Checkbox marcado={marcado} />
                <span className="truncate">{o}</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
