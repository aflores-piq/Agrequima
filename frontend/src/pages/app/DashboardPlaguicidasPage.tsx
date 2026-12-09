import { useEffect, useRef, useState } from "react";
import { ProgressBar, Title, Text } from "@tremor/react";
import { obtenerDashboardPlaguicidas, obtenerOpcionesPlaguicidas } from "../../api/dashboard";
import { mensajeError } from "../../api/client";
import { FilterMultiCombobox, FilterSelect, FilterYearMonth } from "../../components/filters/PowerBiFilter";
import { KpiCard } from "../../components/KpiCard";
import { ChartCard } from "../../components/ChartCard";
import { BotonExportarExcel } from "../../components/BotonExportarExcel";
import { SimpleDataTable } from "../../components/SimpleDataTable";
import { ScrollDataTable } from "../../components/ScrollDataTable";
import { RankingTable } from "../../components/RankingTable";
import { CategoricalDonut } from "../../components/charts/CategoricalDonut";
import { ComparativeBarChart } from "../../components/charts/ComparativeBarChart";
import { MultiAnnualLineChart } from "../../components/charts/MultiAnnualLineChart";
import { RankingBarChart } from "../../components/charts/RankingBarChart";
import { RankingBarChartKilolitros } from "../../components/charts/RankingBarChartKilolitros";
import { formatNumber, formatNumeroAbrev, formatQAbrev, formatUSDAbrev, MESES, MESES_LARGOS, periodoMesesGrafica, periodoMesesPagina } from "../../utils/format";
import { claseBadgeCategoria, dashboardAccent } from "../../theme/colors";
import type {
  DashboardPlaguicidasResponse,
  DetalleTransaccionPlaguicida,
  OpcionesFiltroPlaguicidas,
} from "../../types/dashboard";

const ACCENT = dashboardAccent.plaguicidas;
const TAMANO_BLOQUE_DETALLE = 50;

/** Badge de categoría de aplicación (Herbicida/Insecticida/Fungicida/...):
 * mismo color fijo por categoría en toda la app (ver APLICACION_COLOR en
 * theme/colors.ts). "SIN CLASIFICAR" cuando la transacción de origen no
 * trae ningún valor de aplicación (no es lo mismo que "Otros", que sí es
 * una categoría real con datos que no encajan en las demás). */
function BadgeCategoria({ valorOriginal, categoria }: { valorOriginal: string | null; categoria: string }) {
  if (!valorOriginal) {
    return <span className="text-ink-faint">SIN CLASIFICAR</span>;
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${claseBadgeCategoria(categoria)}`}>
      {categoria}
    </span>
  );
}

export function DashboardPlaguicidasPage() {
  const [opciones, setOpciones] = useState<OpcionesFiltroPlaguicidas | null>(null);

  const [anio, setAnio] = useState("");
  // `mes` es el "Hasta"; `mesDesde` el "Desde" (por defecto Enero).
  const [mes, setMes] = useState("");
  const [mesDesde, setMesDesde] = useState("1");
  const [origen, setOrigen] = useState<string[]>([]);
  const [aplicacion, setAplicacion] = useState<string[]>([]);
  const [ingredienteAct, setIngredienteAct] = useState<string[]>([]);
  const [producto, setProducto] = useState<string[]>([]);
  // Métrica mostrada en la tarjeta "Top 20 moléculas plaguicidas": una
  // sola tarjeta, el selector solo cambia qué datos/componente se
  // dibujan adentro (ver más abajo) -- no hay dos tarjetas separadas.
  const [metricaMoleculas, setMetricaMoleculas] = useState<"cif_usd" | "kilolitros">("cif_usd");
  // Misma métrica para la tarjeta "Top N importadores" (mismo patrón que moléculas; arranca en CIF USD para no
  // cambiar lo que ya se veía). El backend devuelve las dos listas; esto solo elige cuál se dibuja y se exporta.
  const [metricaImportadores, setMetricaImportadores] = useState<"cif_usd" | "kilolitros">("cif_usd");

  const [data, setData] = useState<DashboardPlaguicidasResponse | null>(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [filasDetalle, setFilasDetalle] = useState<DetalleTransaccionPlaguicida[]>([]);
  const [bloqueDetalle, setBloqueDetalle] = useState(1);
  const [cargandoMasFilas, setCargandoMasFilas] = useState(false);
  // Selector «Mes» propio de la tabla de detalle ("" = Todos los meses del rango). Solo cambia la tabla (y su Excel): los
  // gráficos y tarjetas no se vuelven a pedir ni cambian. `totalDetalle` es el total de filas de lo que muestra la tabla.
  const [mesDetalle, setMesDetalle] = useState("");
  const [totalDetalle, setTotalDetalle] = useState(0);
  const [cargandoDetalle, setCargandoDetalle] = useState(false);
  // Número de la última petición del detalle: una respuesta que llega tarde (otro mes o filtros ya cambiados) se descarta.
  const peticionDetalle = useRef(0);

  useEffect(() => {
    obtenerOpcionesPlaguicidas().then(setOpciones).catch(() => {});
  }, []);

  useEffect(() => {
    let cancelado = false;
    setCargando(true);
    peticionDetalle.current += 1;
    obtenerDashboardPlaguicidas({
      anio: anio ? Number(anio) : undefined,
      mes: mes ? Number(mes) : undefined,
      mesDesde: Number(mesDesde),
      origen,
      aplicacion,
      ingredienteAct,
      producto,
      pagina: 1,
      tamanoPagina: TAMANO_BLOQUE_DETALLE,
      mesDetalle: mesDetalle ? Number(mesDetalle) : undefined,
    })
      .then((res) => {
        if (cancelado) return;
        setData(res);
        setError(null);
        setFilasDetalle(res.detalle.filas);
        setBloqueDetalle(1);
        setTotalDetalle(res.detalle.total);
        setCargandoDetalle(false);
        // Si con los filtros nuevos el mes elegido en la tabla ya no tiene filas (queda fuera del rango), vuelve a «Todos».
        if (mesDetalle && !res.detalle.meses.some((m) => String(m.mes) === mesDetalle)) {
          setMesDetalle("");
          cargarPrimerBloqueDetalle("");
        }
        // Si el usuario no fijó año/mes explícitos, reflejar en los
        // selectores los valores por defecto que resolvió el backend
        // (el mes por defecto es independiente por dashboard, ver
        // services/dashboard_plaguicidas.py).
        if (!anio) setAnio(String(res.anio_actual));
        if (!mes) setMes(String(res.mes_seleccionado));
        // Si al cambiar de año el mes ya elegido queda fuera del rango
        // con datos del nuevo año, lo ajustamos al último disponible
        // (sin quedar nunca por debajo del Desde elegido).
        else if (Number(mes) > Math.max(res.mes_maximo, Number(mesDesde)))
          setMes(String(Math.max(res.mes_maximo, Number(mesDesde))));
      })
      .catch((err) => {
        if (!cancelado) setError(mensajeError(err));
      })
      .finally(() => {
        if (!cancelado) setCargando(false);
      });
    return () => {
      cancelado = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [anio, mes, mesDesde, origen, aplicacion, ingredienteAct, producto]);

  // Primer bloque del detalle para el mes elegido ("" = todos), con los filtros vigentes; reinicia la tabla al primer bloque.
  function cargarPrimerBloqueDetalle(mesElegido: string) {
    peticionDetalle.current += 1;
    const peticion = peticionDetalle.current;
    setCargandoDetalle(true);
    obtenerDashboardPlaguicidas({
      anio: anio ? Number(anio) : undefined,
      mes: mes ? Number(mes) : undefined,
      mesDesde: Number(mesDesde),
      origen,
      aplicacion,
      ingredienteAct,
      producto,
      pagina: 1,
      tamanoPagina: TAMANO_BLOQUE_DETALLE,
      mesDetalle: mesElegido ? Number(mesElegido) : undefined,
    })
      .then((res) => {
        if (peticion !== peticionDetalle.current) return;
        setFilasDetalle(res.detalle.filas);
        setBloqueDetalle(1);
        setTotalDetalle(res.detalle.total);
      })
      .catch(() => {})
      .finally(() => {
        if (peticion === peticionDetalle.current) setCargandoDetalle(false);
      });
  }

  function cambiarMesDetalle(v: string) {
    setMesDetalle(v);
    cargarPrimerBloqueDetalle(v);
  }

  function cargarMasFilasDetalle() {
    setCargandoMasFilas(true);
    const siguienteBloque = bloqueDetalle + 1;
    const peticion = peticionDetalle.current;
    obtenerDashboardPlaguicidas({
      anio: anio ? Number(anio) : undefined,
      mes: mes ? Number(mes) : undefined,
      mesDesde: Number(mesDesde),
      origen,
      aplicacion,
      ingredienteAct,
      producto,
      pagina: siguienteBloque,
      tamanoPagina: TAMANO_BLOQUE_DETALLE,
      mesDetalle: mesDetalle ? Number(mesDetalle) : undefined,
    })
      .then((res) => {
        if (peticion !== peticionDetalle.current) return;
        setFilasDetalle((prev) => [...prev, ...res.detalle.filas]);
        setBloqueDetalle(siguienteBloque);
      })
      .catch(() => {})
      .finally(() => setCargandoMasFilas(false));
  }

  // Un Desde posterior al Hasta (o un Hasta anterior al Desde) nunca es un
  // estado válido: se corrige solo, sin mensajes.
  function cambiarMesDesde(v: string) {
    setMesDesde(v);
    if (mes && Number(v) > Number(mes)) setMes(v);
  }

  function cambiarMesHasta(v: string) {
    setMes(v);
    if (Number(v) < Number(mesDesde)) setMesDesde(v);
  }

  function limpiarFiltros() {
    // Desde vuelve a Enero y Hasta a su valor por defecto (el backend lo
    // resuelve al recargar con `mes` vacío).
    setMesDesde("1");
    setMes("");
    setMesDetalle("");
    setOrigen([]);
    setAplicacion([]);
    setIngredienteAct([]);
    setProducto([]);
  }

  if (error) {
    return <p className="rounded-tremor-small bg-danger-surface px-4 py-3 text-sm text-danger">{error}</p>;
  }

  const anioActual = data?.anio_actual;
  const anioAnterior = data?.anio_anterior;

  const filtrosExport = {
    anio: anio ? Number(anio) : undefined,
    mes: mes ? Number(mes) : undefined,
    mes_desde: Number(mesDesde),
    origen: origen.length ? origen : undefined,
    ingrediente_act: ingredienteAct.length ? ingredienteAct : undefined,
    aplicacion: aplicacion.length ? aplicacion : undefined,
    producto: producto.length ? producto : undefined,
  };
  // "Exportar todo" lleva el Top importadores en la métrica elegida en pantalla (solo se envía si no es la de siempre).
  const filtrosExportTodo = {
    ...filtrosExport,
    metrica_importadores: metricaImportadores === "kilolitros" ? "kilolitros" : undefined,
  };
  // El Excel de la tabla de detalle lleva el mes elegido en su selector (sin mes: todos los del rango); los Excel de los
  // gráficos y «Exportar todo» no lo usan.
  const filtrosExportDetalle = { ...filtrosExport, mes_detalle: mesDetalle ? Number(mesDetalle) : undefined };
  const sufijoArchivo = `${anioActual ?? ""}`;

  const dataComparacionAcumulada =
    data?.comparacion_acumulada_mensual.map((m) => ({
      mes: MESES[m.mes - 1],
      [`${anioActual}`]: m.cif_usd_actual_acumulado,
      [`${anioAnterior}`]: m.cif_usd_anterior_acumulado,
    })) ?? [];

  const dataComparacionMensual =
    data?.comparacion_mensual.map((m) => ({
      mes: MESES[m.mes - 1],
      [`${anioActual}`]: m.cif_usd_actual,
      [`${anioAnterior}`]: m.cif_usd_anterior,
    })) ?? [];

  const serieMultianual = data?.comparativo_acumulado_multianual ?? [];
  const dataComparacionMultianual = (serieMultianual[0]?.puntos ?? []).map((punto, i) => {
    const fila: Record<string, string | number> = { mes: MESES[punto.mes - 1] };
    for (const serie of serieMultianual) {
      fila[String(serie.anio)] = serie.puntos[i]?.cif_usd_acumulado ?? 0;
    }
    return fila;
  });

  return (
    <div className="space-y-6">
      <div>
        <Title className="text-ink">Dashboard de Plaguicidas</Title>
        {data && (
          <Text className="text-ink-muted">
            {anioActual} + {periodoMesesPagina(data.mes_desde, data.mes_seleccionado)} · Comparado contra {anioAnterior}
          </Text>
        )}
      </div>

      <div className="rounded-tremor-default bg-surface p-4 ring-1 ring-line">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-[290px_repeat(4,minmax(0,1fr))]">
          <div className="col-span-2 lg:col-span-1">
            <FilterYearMonth
              anio={anio}
              mes={mes}
              mesDesde={mesDesde}
              onChangeAnio={setAnio}
              onChangeMes={cambiarMesHasta}
              onChangeMesDesde={cambiarMesDesde}
              mesesDesdeOpciones={MESES_LARGOS.map((nombre, i) => ({ value: String(i + 1), label: nombre }))}
              aniosOpciones={(opciones?.anios ?? []).map((a) => String(a))}
              mesesOpciones={MESES_LARGOS.slice(0, Math.max(data?.mes_maximo ?? 12, Number(mesDesde))).map((nombre, i) => ({
                value: String(i + 1),
                label: nombre,
              }))}
            />
          </div>
          <FilterMultiCombobox
            label="Ingrediente activo"
            values={ingredienteAct}
            onChange={setIngredienteAct}
            options={opciones?.ingredientes_activos ?? []}
          />
          <FilterMultiCombobox
            label="Aplicación"
            values={aplicacion}
            onChange={setAplicacion}
            options={opciones?.aplicaciones ?? []}
          />
          <FilterMultiCombobox
            label="Producto"
            values={producto}
            onChange={setProducto}
            options={opciones?.productos ?? []}
          />
          <FilterMultiCombobox
            label="País de origen"
            values={origen}
            onChange={setOrigen}
            options={opciones?.origenes ?? []}
          />
        </div>
        <div className="mt-3 flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={limpiarFiltros}
            className="text-xs font-medium text-ink-muted hover:text-ink"
          >
            Limpiar filtros
          </button>
          <BotonExportarExcel
            theme="plaguicidas"
            endpoint="/dashboard/plaguicidas/export-todo"
            filtros={filtrosExportTodo}
            nombreArchivoPorDefecto={`plaguicidas_completo_${sufijoArchivo}.xlsx`}
            etiqueta="Exportar todo"
          />
        </div>
      </div>

      {cargando && !data && <p className="text-sm text-ink-muted">Cargando…</p>}

      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <KpiCard label="Total CIF USD" value={formatUSDAbrev(data.kpis.cif_total_usd)} accentColor={ACCENT.tremor} />
            <KpiCard label="Total CIF Quetzales" value={formatQAbrev(data.kpis.cif_total_q)} accentColor={ACCENT.tremor} />
            <KpiCard label="Registros" value={formatNumber(data.kpis.registros)} accentColor={ACCENT.tremor} />
          </div>

          <ChartCard
            theme="plaguicidas"
            title="Comparativo acumulado de CIF USD por mes"
            subtitle={`${anioActual} vs. ${anioAnterior}, ${periodoMesesGrafica(data.mes_desde, data.mes_seleccionado)}`}
            exportar={
              <BotonExportarExcel
                theme="plaguicidas"
                endpoint="/dashboard/plaguicidas/export/acumulado-mensual"
                filtros={filtrosExport}
                nombreArchivoPorDefecto={`plaguicidas_acumulado_mensual_${sufijoArchivo}.xlsx`}
              />
            }
            chart={
              <ComparativeBarChart
                data={dataComparacionAcumulada}
                index="mes"
                categories={[`${anioAnterior}`, `${anioActual}`]}
                colors={["slate", ACCENT.tremor]}
              />
            }
            table={
              <SimpleDataTable
                sinLimiteAltura
                columnas={[
                  { header: "Mes", accessor: (r: any) => r.mes },
                  { header: `CIF USD ${anioActual}`, accessor: (r: any) => formatUSDAbrev(r[`${anioActual}`]), align: "right" },
                  { header: `CIF USD ${anioAnterior}`, accessor: (r: any) => formatUSDAbrev(r[`${anioAnterior}`]), align: "right" },
                ]}
                filas={dataComparacionAcumulada}
                getKey={(r: any) => r.mes}
              />
            }
          />

          <ChartCard
            theme="plaguicidas"
            title="Comparación mensual de CIF"
            subtitle={`${anioActual} vs. ${anioAnterior}, ${periodoMesesGrafica(data.mes_desde, data.mes_seleccionado)}`}
            exportar={
              <BotonExportarExcel
                theme="plaguicidas"
                endpoint="/dashboard/plaguicidas/export/comparativo-mensual"
                filtros={filtrosExport}
                nombreArchivoPorDefecto={`plaguicidas_comparativo_mensual_${sufijoArchivo}.xlsx`}
              />
            }
            chart={
              <ComparativeBarChart
                data={dataComparacionMensual}
                index="mes"
                categories={[`${anioAnterior}`, `${anioActual}`]}
                colors={["slate", ACCENT.tremor]}
              />
            }
            table={
              <SimpleDataTable
                sinLimiteAltura
                columnas={[
                  { header: "Mes", accessor: (r: any) => r.mes },
                  { header: `CIF USD ${anioActual}`, accessor: (r: any) => formatUSDAbrev(r[`${anioActual}`]), align: "right" },
                  { header: `CIF USD ${anioAnterior}`, accessor: (r: any) => formatUSDAbrev(r[`${anioAnterior}`]), align: "right" },
                ]}
                filas={dataComparacionMensual}
                getKey={(r: any) => r.mes}
              />
            }
          />

          <ChartCard
            theme="plaguicidas"
            title="Comparativo acumulado de CIF USD por año"
            subtitle={`Últimos ${serieMultianual.length} año(s) con datos, ${periodoMesesGrafica(data.mes_desde, data.mes_seleccionado)}`}
            exportar={
              <BotonExportarExcel
                theme="plaguicidas"
                endpoint="/dashboard/plaguicidas/export/acumulado-multianual"
                filtros={filtrosExport}
                nombreArchivoPorDefecto={`plaguicidas_acumulado_multianual_${sufijoArchivo}.xlsx`}
              />
            }
            chart={<MultiAnnualLineChart theme="plaguicidas" series={serieMultianual} />}
            table={
              <SimpleDataTable
                sinLimiteAltura
                columnas={[
                  { header: "Mes", accessor: (r: any) => r.mes },
                  ...serieMultianual.map((serie) => ({
                    header: `CIF USD ${serie.anio}`,
                    accessor: (r: any) => formatUSDAbrev(r[`${serie.anio}`]),
                    align: "right" as const,
                  })),
                ]}
                filas={dataComparacionMultianual}
                getKey={(r: any) => r.mes}
              />
            }
          />

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard
              theme="plaguicidas"
              title="Top 5 tipos de aplicación"
              subtitle={`Año ${anioActual}`}
              exportar={
                <BotonExportarExcel
                  theme="plaguicidas"
                  endpoint="/dashboard/plaguicidas/export/por-aplicacion"
                  filtros={filtrosExport}
                  nombreArchivoPorDefecto={`plaguicidas_por_aplicacion_${sufijoArchivo}.xlsx`}
                />
              }
              chart={<CategoricalDonut data={data.diversificacion_aplicacion} totalReal={data.kpis.cif_total_usd} />}
              table={
                <SimpleDataTable
                  sinLimiteAltura
                  compacto="px-1 py-1 text-xs"
                  columnas={[
                    { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                    { header: "Tipo de aplicación", accessor: (r) => r.etiqueta },
                    { header: "CIF USD", accessor: (r) => formatUSDAbrev(r.cif_usd), align: "right" },
                  ]}
                  filas={data.diversificacion_aplicacion}
                  getKey={(r) => r.etiqueta}
                />
              }
            />

            <ChartCard
              theme="plaguicidas"
              title="Top 20 moléculas plaguicidas"
              subtitle={metricaMoleculas === "cif_usd" ? "Por CIF USD" : "Kilolitros"}
              exportar={
                metricaMoleculas === "cif_usd" ? (
                  <BotonExportarExcel
                    theme="plaguicidas"
                    endpoint="/dashboard/plaguicidas/export/top-moleculas"
                    filtros={filtrosExport}
                    nombreArchivoPorDefecto={`plaguicidas_top_moleculas_${sufijoArchivo}.xlsx`}
                  />
                ) : undefined
              }
              controlesExtra={
                // Mismo patrón visual que el selector Gráfico/Tabla de
                // ChartCard (mismas clases) -- UNA sola tarjeta, esto solo
                // elige qué datos/componente se dibujan adentro. La
                // gráfica de Kilolitros replica la medida DAX "Kilolitros"
                // del reporte de Power BI anterior: SUM(cantidad) sin
                // filtrar/convertir por unidad_medida (ver
                // df_top_moleculas_kilolitros en el backend), ya validada
                // por el cliente contra sus propios registros.
                <div
                  role="group"
                  aria-label="Cambiar métrica de Top 20 moléculas plaguicidas"
                  className="flex rounded-tremor-small bg-surface-hover p-0.5 text-xs"
                >
                  <button
                    type="button"
                    aria-pressed={metricaMoleculas === "cif_usd"}
                    onClick={() => setMetricaMoleculas("cif_usd")}
                    className={`rounded-tremor-small px-2.5 py-1 transition-colors ${
                      metricaMoleculas === "cif_usd" ? "bg-teal-600 text-white" : "text-ink-muted hover:text-ink"
                    }`}
                  >
                    CIF USD
                  </button>
                  <button
                    type="button"
                    aria-pressed={metricaMoleculas === "kilolitros"}
                    onClick={() => setMetricaMoleculas("kilolitros")}
                    className={`rounded-tremor-small px-2.5 py-1 transition-colors ${
                      metricaMoleculas === "kilolitros" ? "bg-teal-600 text-white" : "text-ink-muted hover:text-ink"
                    }`}
                  >
                    Kilolitros
                  </button>
                </div>
              }
              chart={
                metricaMoleculas === "cif_usd" ? (
                  <RankingBarChart theme="plaguicidas" data={data.top_ingredientes} />
                ) : (
                  <RankingBarChartKilolitros theme="plaguicidas" data={data.top_ingredientes_kilolitros} />
                )
              }
              table={
                metricaMoleculas === "cif_usd" ? (
                  <SimpleDataTable
                    sinLimiteAltura
                    compacto="px-1 py-1 text-xs"
                    columnas={[
                      { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                      { header: "Ingrediente activo", accessor: (r) => r.etiqueta },
                      { header: "CIF USD", accessor: (r) => formatUSDAbrev(r.cif_usd), align: "right" },
                    ]}
                    filas={data.top_ingredientes}
                    getKey={(r) => r.etiqueta}
                  />
                ) : (
                  <SimpleDataTable
                    sinLimiteAltura
                    compacto="px-1 py-1 text-xs"
                    columnas={[
                      { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                      { header: "Ingrediente activo", accessor: (r) => r.etiqueta },
                      { header: "Kilolitros", accessor: (r) => formatNumeroAbrev(r.kilolitros), align: "right" },
                    ]}
                    filas={data.top_ingredientes_kilolitros}
                    getKey={(r) => r.etiqueta}
                  />
                )
              }
            />

          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard
              theme="plaguicidas"
              title={`Top ${(metricaImportadores === "cif_usd" ? data.top_importadores : data.top_importadores_kilolitros).length} importadores`}
              subtitle={metricaImportadores === "cif_usd" ? "Por CIF USD" : "Por Kilolitros"}
              exportar={
                // La descarga del gráfico sigue la métrica elegida (a diferencia de moléculas, aquí sí se exporta en Kilolitros).
                metricaImportadores === "cif_usd" ? (
                  <BotonExportarExcel
                    theme="plaguicidas"
                    endpoint="/dashboard/plaguicidas/export/top-importadores"
                    filtros={filtrosExport}
                    nombreArchivoPorDefecto={`plaguicidas_top_importadores_${sufijoArchivo}.xlsx`}
                  />
                ) : (
                  <BotonExportarExcel
                    theme="plaguicidas"
                    endpoint="/dashboard/plaguicidas/export/top-importadores-kilolitros"
                    filtros={filtrosExport}
                    nombreArchivoPorDefecto={`plaguicidas_top_importadores_kilolitros_${sufijoArchivo}.xlsx`}
                  />
                )
              }
              controlesExtra={
                // Mismo patrón visual y mismas clases que el selector de "Top 20 moléculas plaguicidas".
                <div
                  role="group"
                  aria-label="Cambiar métrica de Top importadores"
                  className="flex rounded-tremor-small bg-surface-hover p-0.5 text-xs"
                >
                  <button
                    type="button"
                    aria-pressed={metricaImportadores === "cif_usd"}
                    onClick={() => setMetricaImportadores("cif_usd")}
                    className={`rounded-tremor-small px-2.5 py-1 transition-colors ${
                      metricaImportadores === "cif_usd" ? "bg-teal-600 text-white" : "text-ink-muted hover:text-ink"
                    }`}
                  >
                    CIF USD
                  </button>
                  <button
                    type="button"
                    aria-pressed={metricaImportadores === "kilolitros"}
                    onClick={() => setMetricaImportadores("kilolitros")}
                    className={`rounded-tremor-small px-2.5 py-1 transition-colors ${
                      metricaImportadores === "kilolitros" ? "bg-teal-600 text-white" : "text-ink-muted hover:text-ink"
                    }`}
                  >
                    Kilolitros
                  </button>
                </div>
              }
              chart={
                metricaImportadores === "cif_usd" ? (
                  <RankingBarChart theme="plaguicidas" data={data.top_importadores} />
                ) : (
                  <RankingBarChartKilolitros theme="plaguicidas" data={data.top_importadores_kilolitros} />
                )
              }
              table={
                metricaImportadores === "cif_usd" ? (
                  <SimpleDataTable
                    sinLimiteAltura
                    compacto="px-1 py-1 text-xs"
                    columnas={[
                      { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                      { header: "Importador", accessor: (r) => r.etiqueta },
                      { header: "CIF USD", accessor: (r) => formatUSDAbrev(r.cif_usd), align: "right" },
                    ]}
                    filas={data.top_importadores}
                    getKey={(r) => r.etiqueta}
                  />
                ) : (
                  <SimpleDataTable
                    sinLimiteAltura
                    compacto="px-1 py-1 text-xs"
                    columnas={[
                      { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                      { header: "Importador", accessor: (r) => r.etiqueta },
                      { header: "Kilolitros", accessor: (r) => formatNumeroAbrev(r.kilolitros), align: "right" },
                    ]}
                    filas={data.top_importadores_kilolitros}
                    getKey={(r) => r.etiqueta}
                  />
                )
              }
            />

            <div className="flex h-full flex-col rounded-tremor-default bg-surface p-4 ring-1 ring-line">
              <div className="mb-3 flex items-center justify-between gap-3">
                <Title className="text-ink">{`Top ${data.top_origenes.length} países de origen`}</Title>
                <BotonExportarExcel
                  theme="plaguicidas"
                  endpoint="/dashboard/plaguicidas/export/top-paises"
                  filtros={filtrosExport}
                  nombreArchivoPorDefecto={`plaguicidas_top_paises_${sufijoArchivo}.xlsx`}
                />
              </div>
              <div className="min-h-0 flex-1">
                <RankingTable filas={data.top_origenes} etiquetaColumna="País" etiquetaConteo="Transacciones" />
              </div>
            </div>
          </div>

          <div className="rounded-tremor-default bg-surface p-4 ring-1 ring-line">
            <div className="mb-3 flex items-center justify-between gap-3">
              <Title className="text-ink">Nombres comerciales — ordenado por CIF USD</Title>
              <BotonExportarExcel
                theme="plaguicidas"
                endpoint="/dashboard/plaguicidas/export/nombres-comerciales"
                filtros={filtrosExport}
                nombreArchivoPorDefecto={`plaguicidas_nombres_comerciales_${sufijoArchivo}.xlsx`}
              />
            </div>
            <SimpleDataTable
              sinLimiteAltura
              compacto="px-0.5 py-1.5 text-xs"
              columnas={[
                { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                { header: "Producto", accessor: (r) => r.producto, ancho: "max-w-[240px]" },
                { header: "Grupo", accessor: (r) => r.grupo ?? "SIN CLASIFICAR", ancho: "max-w-[175px]" },
                {
                  header: "Aplicación",
                  accessor: (r) => <BadgeCategoria valorOriginal={r.aplicacion} categoria={r.categoria_aplicacion} />,
                  ancho: "max-w-[195px]",
                },
                { header: "Importador", accessor: (r) => r.importador ?? "SIN INFORMACIÓN", ancho: "max-w-[200px]" },
                { header: "Origen", accessor: (r) => r.origen ?? "SIN INFORMACIÓN", ancho: "max-w-[180px]" },
                { header: "Cantidad", accessor: (r) => formatNumber(r.cantidad), align: "right" },
                { header: "Unidad", accessor: (r) => r.unidad_medida ?? "SIN INFORMACIÓN", ancho: "max-w-[100px]" },
                { header: "CIF USD", accessor: (r) => formatUSDAbrev(r.cif_usd), align: "right" },
                { header: "CIF Q", accessor: (r) => formatQAbrev(r.cif_q), align: "right" },
              ]}
              filas={data.tabla_nombres_comerciales.slice(0, 10)}
              getKey={(r, i) => `${r.producto}-${i}`}
            />
            <p className="mt-2 text-xs text-ink-faint">Mostrando los 10 nombres comerciales con mayor CIF USD.</p>
          </div>

          <div className="rounded-tremor-default bg-surface p-4 ring-1 ring-line">
            <div className="mb-3 flex items-center justify-between gap-3">
              <Title className="text-ink">Ingrediente activo ordenado por CIF USD</Title>
              <BotonExportarExcel
                theme="plaguicidas"
                endpoint="/dashboard/plaguicidas/export/grupo"
                filtros={filtrosExport}
                nombreArchivoPorDefecto={`plaguicidas_grupo_${sufijoArchivo}.xlsx`}
              />
            </div>
            <SimpleDataTable
              sinLimiteAltura
              compacto
              columnas={[
                { header: "#", accessor: (_r, i = 0) => i + 1, align: "right" },
                { header: "Ingrediente activo", accessor: (r) => r.grupo, ancho: "max-w-[170px]" },
                {
                  header: "Proporción",
                  accessor: (r) => (
                    <div className="flex items-center gap-2">
                      <ProgressBar value={r.porcentaje_del_total} color={ACCENT.tremor} className="w-24" />
                      <span className="w-12 text-xs text-ink-muted">{r.porcentaje_del_total.toFixed(1)}%</span>
                    </div>
                  ),
                },
                {
                  header: "Aplicación principal",
                  accessor: (r) => (
                    <BadgeCategoria valorOriginal={r.aplicacion_principal} categoria={r.categoria_aplicacion} />
                  ),
                  ancho: "max-w-[200px]",
                },
                { header: "Cantidad", accessor: (r) => formatNumber(r.cantidad), align: "right" },
                { header: "Unidad", accessor: (r) => r.unidad_medida ?? "SIN INFORMACIÓN", ancho: "max-w-[100px]" },
                { header: "CIF USD", accessor: (r) => formatUSDAbrev(r.cif_usd), align: "right" },
                { header: "CIF Q", accessor: (r) => formatQAbrev(r.cif_q), align: "right" },
              ]}
              filas={data.tabla_grupos.slice(0, 10)}
              getKey={(r) => r.grupo}
            />
            <p className="mt-2 text-xs text-ink-faint">Mostrando los 10 ingredientes activos con mayor CIF USD.</p>
          </div>

          <div className="rounded-tremor-default bg-surface p-4 ring-1 ring-line">
            <div className="mb-3 flex items-center justify-between gap-3">
              <Title className="text-ink">Detalle de transacciones</Title>
              <BotonExportarExcel
                theme="plaguicidas"
                endpoint="/dashboard/plaguicidas/export/detalle"
                filtros={filtrosExportDetalle}
                nombreArchivoPorDefecto={`plaguicidas_detalle_${sufijoArchivo}.xlsx`}
              />
            </div>
            <div className="mb-3 w-52">
              <FilterSelect
                label="Mes"
                theme="teal"
                value={mesDetalle}
                onChange={cambiarMesDetalle}
                opciones={[
                  { value: "", label: "Todos" },
                  ...data.detalle.meses.map((m) => ({ value: String(m.mes), label: `${MESES_LARGOS[m.mes - 1]} (${m.filas})` })),
                ]}
              />
            </div>
            <div className={cargandoDetalle ? "opacity-60 transition-opacity" : "transition-opacity"}>
              <ScrollDataTable
                columnas={[
                  { header: "Año", accessor: (r) => r.anio ?? "—" },
                  { header: "Fecha", accessor: (r) => r.fecha ?? "—" },
                  { header: "Mes", accessor: (r) => (r.mes ? MESES_LARGOS[r.mes - 1] : "—") },
                  { header: "Recibo interno", accessor: (r) => r.recibointerno ?? "—" },
                  { header: "Serie SAT", accessor: (r) => r.serie_sat ?? "—" },
                  { header: "Número recibo SAT", accessor: (r) => r.numero_recibo_sat ?? "—" },
                  { header: "Aplicación", accessor: (r) => r.aplicacion ?? "—" },
                  { header: "Empresa importadora", accessor: (r) => r.importador ?? "—" },
                  { header: "Nombre comercial", accessor: (r) => r.producto ?? "—" },
                  { header: "Ingrediente activo", accessor: (r) => r.ingrediente_act ?? "—" },
                  { header: "Cantidad", accessor: (r) => (r.cantidad != null ? formatNumber(r.cantidad) : "—"), align: "right" },
                  { header: "Unidad", accessor: (r) => r.unidad_medida ?? "—" },
                  { header: "CIF USD", accessor: (r) => (r.cif_usd != null ? formatUSDAbrev(r.cif_usd) : "—"), align: "right" },
                  { header: "CIF Q", accessor: (r) => (r.cif_q != null ? formatQAbrev(r.cif_q) : "—"), align: "right" },
                  { header: "Porcentaje", accessor: (r) => (r.porcentaje != null ? `${r.porcentaje}%` : "—"), align: "right" },
                  { header: "Exportador", accessor: (r) => r.exportador ?? "—" },
                  { header: "Origen", accessor: (r) => r.origen ?? "—" },
                  { header: "Tipo de cambio", accessor: (r) => r.tipo_cambio ?? "—" },
                  { header: "Institución", accessor: (r) => r.institucion ?? "—" },
                  { header: "UMSP", accessor: (r) => r.umsp ?? "—", align: "right" },
                  { header: "Grupo", accessor: (r) => r.grupo ?? "—" },
                  { header: "Código agrupador", accessor: (r) => r.codigo_agrupador ?? "—" },
                ]}
                filas={filasDetalle}
                total={totalDetalle}
                cargandoMas={cargandoMasFilas}
                hayMas={filasDetalle.length < totalDetalle}
                onCargarMas={cargarMasFilasDetalle}
                getKey={(r, i) => `${r.recibointerno}-${i}`}
              />
            </div>
          </div>
        </>
      )}
    </div>
  );
}
