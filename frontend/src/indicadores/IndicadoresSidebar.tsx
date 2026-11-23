import { Link, NavLink } from "react-router-dom";
import agrequimaLogo from "../assets/agrequima-logo.png";
import pronostiqIcono from "../assets/pronostiq-icono.png";
import pronostiqTexto from "../assets/pronostiq-texto.png";
import { Icono } from "./iconos";
import type { NombreIcono } from "./iconos";

interface Pagina {
  titulo: string;
  icono: NombreIcono;
  /** Sin ruta = todavía no existe: se muestra, pero no navega (ya están las 7 páginas del PBIX). */
  ruta?: string;
}

// Nombres exactos de las páginas del PBIX (la 2.ª está guardada sin tilde en el PBIX).
const GRUPOS: { titulo: string; paginas: Pagina[] }[] = [
  {
    titulo: "Viáticos",
    paginas: [
      { titulo: "Resumen General", icono: "resumen", ruta: "/app/indicadores/resumen-general" },
      { titulo: "Tecnico y tipo de gasto", icono: "tecnico", ruta: "/app/indicadores/tecnico-tipo-gasto" },
      { titulo: "Registros Faltantes de Carga", icono: "registros", ruta: "/app/indicadores/registros-faltantes" },
    ],
  },
  {
    titulo: "CuidAgro",
    paginas: [
      { titulo: "Agricultura Sostenible", icono: "agricultura", ruta: "/app/indicadores/agricultura-sostenible" },
      { titulo: "Ecosistemas y Ambiente", icono: "ecosistemas", ruta: "/app/indicadores/ecosistemas-ambiente" },
      { titulo: "Resiliencia", icono: "resiliencia", ruta: "/app/indicadores/resiliencia" },
      { titulo: "Salud", icono: "salud", ruta: "/app/indicadores/salud" },
    ],
  },
];

/** Barra lateral azul marino del módulo Indicadores (estilo de la imagen del nuevo diseño): logo de PronostiQ, logo de
 * Agrequima y las páginas agrupadas en «Viáticos» y «CuidAgro». Colapsable a una franja de íconos. */
export function IndicadoresSidebar({ cerrada }: { cerrada: boolean }) {
  return (
    <aside className={`ind-side${cerrada ? " cerrada" : ""}`} aria-label="Páginas de Indicadores">
      <div className="ind-side-marca">
        <div className="ind-logo-pq">
          <img className="icono" src={pronostiqIcono} alt="" />
          <img className="texto" src={pronostiqTexto} alt="PronostiQ" />
        </div>
        <div className="ind-logo-ag">
          <img src={agrequimaLogo} alt="Agrequima" />
        </div>
      </div>

      <nav className="ind-nav">
        {GRUPOS.map((grupo) => (
          <div key={grupo.titulo} style={{ display: "contents" }}>
            <div className="ind-nav-grupo">{grupo.titulo}</div>
            {grupo.paginas.map((p) =>
              p.ruta ? (
                <NavLink key={p.titulo} to={p.ruta} data-n={p.titulo} className={({ isActive }) => `ind-item${isActive ? " activa" : ""}`}>
                  <Icono nombre={p.icono} />
                  <span className="etq">{p.titulo}</span>
                </NavLink>
              ) : (
                <div key={p.titulo} className="ind-item pronto" data-n={`${p.titulo} (próximamente)`} aria-disabled="true" title="Próximamente">
                  <Icono nombre={p.icono} />
                  <span className="etq">{p.titulo}</span>
                  <span className="pronto-tag">Pronto</span>
                </div>
              )
            )}
          </div>
        ))}
      </nav>

      <div className="ind-side-pie">
        <Link to="/app" className="ind-item" data-n="Volver al menú general">
          <Icono nombre="atras" />
          <span className="etq">Volver al menú general</span>
        </Link>
      </div>
    </aside>
  );
}
