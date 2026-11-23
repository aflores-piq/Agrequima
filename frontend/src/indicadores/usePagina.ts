import { useEffect, useState } from "react";
import { mensajeError } from "../api/client";
import { obtenerPeriodos } from "./api";
import type { MesDisponible, PaginaPeriodos, Periodo } from "./tipos";

/** Meses con datos de la página y el período elegido (por defecto, el que manda el servidor: último mes con datos en
 * Viáticos, último año con datos en CuidAgro). */
export function usePeriodo(pagina: PaginaPeriodos) {
  const [meses, setMeses] = useState<MesDisponible[]>([]);
  const [periodo, setPeriodo] = useState<Periodo | null>(null);
  const [sinDatos, setSinDatos] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let vigente = true;
    obtenerPeriodos(pagina)
      .then((r) => {
        if (!vigente) return;
        setMeses(r.meses);
        if (r.por_defecto) setPeriodo(r.por_defecto);
        else setSinDatos(true);
      })
      .catch((e) => vigente && setError(mensajeError(e)));
    return () => {
      vigente = false;
    };
  }, [pagina]);

  return { meses, periodo, setPeriodo, sinDatos, error };
}

/** Carga los datos de la página cada vez que cambia el período o algún filtro (`claves`). */
export function useCarga<T>(cargar: (() => Promise<T>) | null, claves: unknown[]) {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const clave = JSON.stringify(claves);

  useEffect(() => {
    if (!cargar) return;
    let vigente = true;
    setError(null);
    cargar()
      .then((r) => vigente && setDatos(r))
      .catch((e) => vigente && setError(mensajeError(e)));
    return () => {
      vigente = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave]);

  return { datos, error };
}
