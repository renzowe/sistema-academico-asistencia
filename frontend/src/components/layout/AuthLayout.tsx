import { GraduationCap } from 'lucide-react'
import { Outlet } from 'react-router-dom'

const ANIO = new Date().getFullYear()

/** Layout de las pantallas públicas (login, activación, recuperación): centrado y sobrio. */
export default function AuthLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md animate-fade-in">
          <div className="mb-8 flex flex-col items-center text-center">
            <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-primary-600 text-white shadow-sm">
              <GraduationCap className="h-6 w-6" aria-hidden="true" />
            </span>
            <h1 className="text-xl font-semibold text-ink">Sistema Académico</h1>
            <p className="mt-1 text-sm text-ink-muted">Control de asistencia multiinstitución</p>
          </div>
          <Outlet />
        </div>
      </main>
      <footer className="px-4 pb-6 text-center text-xs text-ink-muted">
        © {ANIO} Sistema Académico · Control de asistencia
      </footer>
    </div>
  )
}
