import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { RequireRole, RequireModulo, destinoPorRol } from "./auth/RequireRole";
import { ThemeProvider } from "./theme/ThemeContext";
import { LoginPage } from "./pages/LoginPage";
import { AppLayout } from "./pages/app/AppLayout";
import { InicioPage } from "./pages/app/InicioPage";
import { DashboardPlaguicidasPage } from "./pages/app/DashboardPlaguicidasPage";
import { DashboardNutrientesPage } from "./pages/app/DashboardNutrientesPage";
import { DashboardFinancieroPage } from "./pages/app/DashboardFinancieroPage";
import { DashboardOtrosInformesPage } from "./pages/app/DashboardOtrosInformesPage";
import { DashboardPresupuestosPage } from "./pages/app/DashboardPresupuestosPage";
import { DashboardImportacionesFinancieroPage } from "./pages/app/DashboardImportacionesFinancieroPage";
import { DashboardOtroIngresoPage } from "./pages/app/DashboardOtroIngresoPage";
import { IndicadoresLayout } from "./indicadores/IndicadoresLayout";
import { AgriculturaSosteniblePage, EcosistemasAmbientePage, ResilienciaPage, SaludPage } from "./indicadores/CuidAgroPages";
import { RegistrosFaltantesPage } from "./indicadores/RegistrosFaltantesPage";
import { ResumenGeneralPage } from "./indicadores/ResumenGeneralPage";
import { TecnicoTipoGastoPage } from "./indicadores/TecnicoTipoGastoPage";
import { AdminLayout } from "./pages/admin/AdminLayout";
import { CargaPlaguicidasPage } from "./pages/admin/CargaPlaguicidasPage";
import { CargaNutrientesPage } from "./pages/admin/CargaNutrientesPage";
import { CargaSaldoBancarioPage } from "./pages/admin/CargaSaldoBancarioPage";
import { CargaOtroIngresoPage } from "./pages/admin/CargaOtroIngresoPage";
import { NomenclaturaPlaguicidasPage } from "./pages/admin/NomenclaturaPlaguicidasPage";
import { AgrupadorNutrientesPage } from "./pages/admin/AgrupadorNutrientesPage";
import { HomologacionEmpresasPage } from "./pages/admin/HomologacionEmpresasPage";
import { HomologacionNombresComercialesPage } from "./pages/admin/HomologacionNombresComercialesPage";
import { UsuariosPage } from "./pages/admin/UsuariosPage";
import { BitacoraIngresosPage } from "./pages/admin/BitacoraIngresosPage";

function InicioRedirect() {
  const { sesion } = useAuth();
  if (!sesion) return <Navigate to="/login" replace />;
  return <Navigate to={destinoPorRol(sesion.rol)} replace />;
}

function AdminIndexRedirect() {
  const { sesion } = useAuth();
  const destino = sesion?.rol === "Administrador de Usuarios" ? "usuarios" : "cargas/plaguicidas";
  return <Navigate to={destino} replace />;
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<InicioRedirect />} />
          <Route path="/login" element={<LoginPage />} />

          <Route
            path="/app"
            element={
              <RequireRole roles={["Administrador", "Usuario", "Administrador de Usuarios"]}>
                <AppLayout />
              </RequireRole>
            }
          >
            <Route index element={<InicioPage />} />
            <Route
              path="plaguicidas"
              element={
                <RequireModulo modulo="importaciones">
                  <DashboardPlaguicidasPage />
                </RequireModulo>
              }
            />
            <Route
              path="nutrientes"
              element={
                <RequireModulo modulo="importaciones">
                  <DashboardNutrientesPage />
                </RequireModulo>
              }
            />
            <Route
              path="financiero"
              element={
                <RequireModulo modulo="financiero">
                  <DashboardFinancieroPage />
                </RequireModulo>
              }
            />
            <Route
              path="financiero/otros-informes"
              element={
                <RequireModulo modulo="financiero">
                  <DashboardOtrosInformesPage />
                </RequireModulo>
              }
            />
            <Route
              path="financiero/presupuestos"
              element={
                <RequireModulo modulo="financiero">
                  <DashboardPresupuestosPage />
                </RequireModulo>
              }
            />
            <Route
              path="financiero/importaciones"
              element={
                <RequireModulo modulo="financiero">
                  <DashboardImportacionesFinancieroPage />
                </RequireModulo>
              }
            />
            <Route
              path="financiero/otros-ingresos"
              element={
                <RequireModulo modulo="financiero">
                  <DashboardOtroIngresoPage />
                </RequireModulo>
              }
            />
          </Route>

          {/* Indicadores tiene su propio marco (barra lateral, barra superior y Copiloto solo para Administrador);
              va aparte de /app para no tocar el AppLayout de Importaciones/Financiero. */}
          <Route
            path="/app/indicadores"
            element={
              <RequireRole roles={["Administrador", "Usuario", "Administrador de Usuarios"]}>
                <RequireModulo modulo="indicadores">
                  <IndicadoresLayout />
                </RequireModulo>
              </RequireRole>
            }
          >
            <Route index element={<Navigate to="resumen-general" replace />} />
            <Route path="resumen-general" element={<ResumenGeneralPage />} />
            <Route path="tecnico-tipo-gasto" element={<TecnicoTipoGastoPage />} />
            <Route path="registros-faltantes" element={<RegistrosFaltantesPage />} />
            <Route path="agricultura-sostenible" element={<AgriculturaSosteniblePage />} />
            <Route path="ecosistemas-ambiente" element={<EcosistemasAmbientePage />} />
            <Route path="resiliencia" element={<ResilienciaPage />} />
            <Route path="salud" element={<SaludPage />} />
            <Route path="*" element={<Navigate to="resumen-general" replace />} />
          </Route>

          <Route
            path="/admin"
            element={
              <RequireRole roles={["Administrador", "Administrador de Usuarios"]}>
                <AdminLayout />
              </RequireRole>
            }
          >
            <Route index element={<AdminIndexRedirect />} />
            {/* Carga/Nomenclatura: exclusivas de "Administrador" — "Administrador
                de Usuarios" solo entra a /admin para usar Usuarios. Un enlace
                directo a estas rutas debe rebotar, no solo estar oculto del menú. */}
            <Route
              path="cargas/plaguicidas"
              element={
                <RequireRole roles={["Administrador"]}>
                  <CargaPlaguicidasPage />
                </RequireRole>
              }
            />
            <Route
              path="cargas/nutrientes"
              element={
                <RequireRole roles={["Administrador"]}>
                  <CargaNutrientesPage />
                </RequireRole>
              }
            />
            <Route
              path="nomenclatura/plaguicidas"
              element={
                <RequireRole roles={["Administrador"]}>
                  <NomenclaturaPlaguicidasPage />
                </RequireRole>
              }
            />
            <Route
              path="nomenclatura/nutrientes"
              element={
                <RequireRole roles={["Administrador"]}>
                  <AgrupadorNutrientesPage />
                </RequireRole>
              }
            />
            <Route
              path="homologacion-empresas"
              element={
                <RequireRole roles={["Administrador", "Administrador de Usuarios"]}>
                  <HomologacionEmpresasPage />
                </RequireRole>
              }
            />
            <Route
              path="homologacion-nombres-comerciales"
              element={
                <RequireRole roles={["Administrador", "Administrador de Usuarios"]}>
                  <HomologacionNombresComercialesPage />
                </RequireRole>
              }
            />
            <Route
              path="cargas/saldos-bancarios"
              element={
                <RequireRole roles={["Administrador"]}>
                  <CargaSaldoBancarioPage />
                </RequireRole>
              }
            />
            <Route
              path="cargas/otros-ingresos"
              element={
                <RequireRole roles={["Administrador"]}>
                  <CargaOtroIngresoPage />
                </RequireRole>
              }
            />
            <Route path="usuarios" element={<UsuariosPage />} />
            <Route path="bitacora-ingresos" element={<BitacoraIngresosPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </ThemeProvider>
  );
}
