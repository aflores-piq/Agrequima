import { Icono } from "./iconos";

// Sugerencias sobre viáticos e indicadores (en la pantalla de referencia son preguntas de ventas, inventario y tiendas).
const SUGERENCIAS = [
  "¿Cuál es el técnico con más viáticos este mes?",
  "Viáticos por tipo de gasto del mes",
  "DTE sin viático cargado este mes",
];
const SUGERENCIA_ANALISIS = "Prueba el modo análisis →";

/** Copiloto PronostiQ (SOLO la interfaz, sin conexión a ninguna IA): todo está deshabilitado y marcado «Próximamente».
 * La estructura y los textos siguen la vista del Copiloto de la referencia (vanna-poc/static/index.html, #view-copiloto):
 * título «Pregúntale a tus datos», mensaje de bienvenida, sugerencias, lugar de la consulta SQL de cada respuesta, medidor
 * de cuota, interruptor «Modo análisis», cuadro de texto con botón de enviar y la nota «Impulsado por Claude». Solo lo
 * monta el marco para el rol Administrador. */
export function CopilotoPanel({ onCerrar }: { onCerrar: () => void }) {
  return (
    <aside className="ind-copiloto" aria-label="Copiloto PronostiQ">
      <div className="ind-cop-cab">
        <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
          Copiloto PronostiQ <Icono nombre="chispas" tam={18} />
        </span>
        <span className="ind-cop-pronto">Próximamente</span>
        <button type="button" onClick={onCerrar} aria-label="Cerrar el Copiloto" title="Cerrar">
          <Icono nombre="minimizar" tam={18} grosor={2.2} />
        </button>
      </div>

      <div className="ind-cop-intro">
        <h3>Pregúntale a tus datos</h3>
        <p>Lenguaje natural, sin necesidad de escribir SQL. Cada respuesta muestra la consulta que se ejecutó.</p>
      </div>

      <div className="ind-cop-flujo">
        <div className="ind-cop-burbuja">
          Hola — puedo responder preguntas sobre viáticos, registros DTE e indicadores de CuidAgro. Prueba una de las sugerencias de abajo, o escribe tu propia pregunta.
        </div>

        <div className="ind-cop-respuesta" aria-label="Así se mostrará cada respuesta">
          <span className="etiqueta">respuesta de ejemplo</span>
          <div className="titular">Aquí irá el titular de la respuesta</div>
          <div className="esqueleto">
            <i />
            <i />
            <i style={{ width: "62%" }} />
          </div>
          <div className="acciones">
            <span className="sql-toggle">
              <span aria-hidden="true">▾</span> Ver consulta SQL
            </span>
            <span className="exportar">⬇ Exportar a Excel</span>
          </div>
          <pre className="sql-cuerpo">{"-- Próximamente: aquí se mostrará la consulta SQL\n-- que se ejecutó para cada respuesta."}</pre>
        </div>
      </div>

      <div className="ind-cop-sugerencias">
        {SUGERENCIAS.map((s) => (
          <span key={s} className="chip" aria-disabled="true" title="Próximamente">
            {s}
          </span>
        ))}
        <span className="chip analisis" aria-disabled="true" title="Próximamente">
          <Icono nombre="barras" tam={14} grosor={2.2} /> {SUGERENCIA_ANALISIS}
        </span>
      </div>

      <div className="ind-cop-cuota" role="status">
        <div className="fila">
          <span>Cuota del mes</span>
          <b>—</b>
        </div>
        <div className="medidor" aria-hidden="true">
          <i style={{ width: "0%" }} />
        </div>
        <div className="nota">Próximamente: aquí verás tus créditos del mes y lo que cuesta una pregunta o un análisis.</div>
      </div>

      <div className="ind-cop-entrada">
        <label className="ind-cop-modo" aria-disabled="true" title="Próximamente">
          <input type="checkbox" disabled aria-label="Modo análisis (Próximamente)" />
          <span className="pista">
            <span className="perilla" />
          </span>
          <span className="txt">
            Modo análisis <small>— más lento, con recomendación</small>
          </span>
        </label>
        <div className="fila-entrada">
          <textarea rows={1} disabled placeholder="Próximamente — pregunta lo que necesites…" aria-label="Escribe tu pregunta (Próximamente)" />
          <button type="button" disabled aria-label="Enviar pregunta (Próximamente)" title="Próximamente">
            <Icono nombre="flechaArriba" tam={20} grosor={2.4} />
          </button>
        </div>
        <div className="nota-pie">Impulsado por Claude · los datos nunca salen de tu ambiente</div>
      </div>
    </aside>
  );
}
