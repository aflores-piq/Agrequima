import type { ReactNode } from "react";
import { Icono } from "./iconos";
import type { NombreIcono } from "./iconos";

/** Encabezado de página: ícono, título de la página, título dinámico del PBIX debajo y, a la derecha, los filtros. */
export function CabeceraPagina({ icono, titulo, subtitulo, children }: { icono: NombreIcono; titulo: string; subtitulo: string | undefined; children: ReactNode }) {
  return (
    <div className="ind-cab">
      <div className="ind-cab-tit">
        <div className="ind-cab-ico">
          <Icono nombre={icono} tam={26} />
        </div>
        <div style={{ minWidth: 0 }}>
          <h1>{titulo}</h1>
          <p title={subtitulo}>{subtitulo ?? " "}</p>
        </div>
      </div>
      <div className="ind-cab-filtros">{children}</div>
    </div>
  );
}

/** Mensaje que ocupa el cuerpo de la página cuando falla la carga o todavía no hay datos. */
export function EstadoPagina({ error, sinDatos, textoSinDatos }: { error: string | null; sinDatos: boolean; textoSinDatos: string }) {
  if (error)
    return (
      <div className="ind-card ind-error" role="alert">
        No se pudo cargar la página: {error}
      </div>
    );
  if (sinDatos)
    return (
      <div className="ind-card ind-error" style={{ color: "var(--muted)" }}>
        {textoSinDatos}
      </div>
    );
  return null;
}
