import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import FullScreenLoader from './components/common/FullScreenLoader'
import ProtectedRoute from './components/guards/ProtectedRoute'
import RoleGuard from './components/guards/RoleGuard'
import AuthLayout from './components/layout/AuthLayout'
import AppShell from './components/layout/AppShell'
import { AuthProvider } from './context/AuthContext'
import { useAuth } from './hooks/useAuth'
import AdminConfiguracion from './pages/admin/AdminConfiguracion'
import AdminDashboard from './pages/admin/AdminDashboard'
import JustificacionesPage from './pages/admin/JustificacionesPage'
import CarrerasCursosPage from './pages/admin/CarrerasCursosPage'
import PeriodosPage from './pages/admin/PeriodosPage'
import SeccionesPage from './pages/admin/SeccionesPage'
import UsuariosListPage from './pages/admin/UsuariosListPage'
import ActivarCuentaPage from './pages/auth/ActivarCuentaPage'
import LoginPage from './pages/auth/LoginPage'
import OlvidePasswordPage from './pages/auth/OlvidePasswordPage'
import RestablecerPasswordPage from './pages/auth/RestablecerPasswordPage'
import BandejaJustificacionesPage from './pages/docente/BandejaJustificacionesPage'
import DocenteDashboard from './pages/docente/DocenteDashboard'
import DocenteMisCursosPage from './pages/docente/MisCursosPage'
import SesionClasePage from './pages/docente/SesionClasePage'
import EstudianteDashboard from './pages/estudiante/EstudianteDashboard'
import HistorialAsistenciasPage from './pages/estudiante/HistorialAsistenciasPage'
import MisJustificacionesPage from './pages/estudiante/MisJustificacionesPage'
import EstudianteMisCursosPage from './pages/estudiante/MisCursosPage'
import NotFoundPage from './pages/not-found/NotFoundPage'
import AdministradoresPage from './pages/superadmin/AdministradoresPage'
import InstitucionesListPage from './pages/superadmin/InstitucionesListPage'
import SuperadminDashboard from './pages/superadmin/SuperadminDashboard'
import { RUTA_INICIO_POR_ROL } from './utils/roles'

// Pantallas pesadas o de uso ocasional: se descargan solo al abrirlas
// (el lector QR incluye html5-qrcode; los reportes, gráficos y la matriz; la auditoría;
// el detalle de sección con sus matrículas, docentes y horarios)
const EscanearQRPage = lazy(() => import('./pages/estudiante/EscanearQRPage'))
const DetalleSeccionPage = lazy(() => import('./pages/admin/DetalleSeccionPage'))
const AuditoriaPage = lazy(() => import('./pages/admin/AuditoriaPage'))
const AuditoriaGlobalPage = lazy(() => import('./pages/superadmin/AuditoriaGlobalPage'))
const ReportesInstitucionPage = lazy(() => import('./pages/admin/ReportesInstitucionPage'))
const ReporteSeccionAdminPage = lazy(() => import('./pages/admin/ReporteSeccionAdminPage'))
const ReportesDocentePage = lazy(() => import('./pages/docente/ReportesDocentePage'))
const ReporteSeccionPage = lazy(() => import('./pages/docente/ReporteSeccionPage'))

function Diferido({ children, mensaje = 'Cargando…' }: { children: React.ReactNode; mensaje?: string }) {
  return <Suspense fallback={<FullScreenLoader mensaje={mensaje} />}>{children}</Suspense>
}

/** Redirige "/" al inicio del rol del usuario autenticado. */
function RedirigirAInicio() {
  const { user } = useAuth()
  return <Navigate to={user ? RUTA_INICIO_POR_ROL[user.rol] : '/login'} replace />
}

/** Árbol de rutas (separado de App para poder probarlo con MemoryRouter). */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<LoginPage />} />
        {/* Públicas: se abren desde los enlaces de los correos */}
        <Route path="/activar-cuenta" element={<ActivarCuentaPage />} />
        <Route path="/olvide-password" element={<OlvidePasswordPage />} />
        <Route path="/restablecer-password" element={<RestablecerPasswordPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route index element={<RedirigirAInicio />} />

        <Route element={<AppShell />}>
          <Route path="/superadmin" element={<RoleGuard roles={['SUPERADMIN']} />}>
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<SuperadminDashboard />} />
            <Route path="instituciones" element={<InstitucionesListPage />} />
            <Route path="instituciones/:institucionId/administradores" element={<AdministradoresPage />} />
            <Route path="auditoria" element={<Diferido><AuditoriaGlobalPage /></Diferido>} />
          </Route>

          <Route path="/admin" element={<RoleGuard roles={['ADMIN_INSTITUCION']} />}>
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<AdminDashboard />} />
            <Route path="usuarios" element={<UsuariosListPage />} />
            <Route path="periodos" element={<PeriodosPage />} />
            <Route path="carreras" element={<CarrerasCursosPage />} />
            <Route path="secciones" element={<SeccionesPage />} />
            <Route path="secciones/:seccionId" element={<Diferido><DetalleSeccionPage /></Diferido>} />
            <Route path="justificaciones" element={<JustificacionesPage />} />
            <Route path="reportes" element={<Diferido><ReportesInstitucionPage /></Diferido>} />
            <Route path="secciones/:seccionId/reporte" element={<Diferido><ReporteSeccionAdminPage /></Diferido>} />
            <Route path="auditoria" element={<Diferido><AuditoriaPage /></Diferido>} />
            <Route path="configuracion" element={<AdminConfiguracion />} />
          </Route>

          <Route path="/docente" element={<RoleGuard roles={['DOCENTE']} />}>
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<DocenteDashboard />} />
            <Route path="mis-cursos" element={<DocenteMisCursosPage />} />
            <Route path="secciones/:seccionId/asistencia" element={<SesionClasePage />} />
            <Route path="justificaciones" element={<BandejaJustificacionesPage />} />
            <Route path="reportes" element={<Diferido><ReportesDocentePage /></Diferido>} />
            <Route path="secciones/:seccionId/reporte" element={<Diferido><ReporteSeccionPage /></Diferido>} />
          </Route>

          <Route path="/estudiante" element={<RoleGuard roles={['ESTUDIANTE']} />}>
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<EstudianteDashboard />} />
            <Route path="mis-cursos" element={<EstudianteMisCursosPage />} />
            <Route path="historial" element={<HistorialAsistenciasPage />} />
            <Route path="justificaciones" element={<MisJustificacionesPage />} />
            <Route
              path="escanear"
              element={
                <Diferido mensaje="Cargando lector de QR…">
                  <EscanearQRPage />
                </Diferido>
              }
            />
          </Route>
        </Route>
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
