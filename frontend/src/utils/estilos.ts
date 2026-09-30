/** Clases de un input/select de formulario, con borde rojo si hay error. */
export function claseInput(conError: boolean): string {
  return `w-full rounded-lg bg-surface border px-3 py-2 text-sm text-ink placeholder:text-ink-subtle shadow-sm
    transition-colors focus:outline-none focus:ring-4
    disabled:bg-surface-muted disabled:text-ink-muted
    ${conError ? 'border-red-400 focus:border-red-500 focus:ring-red-500/15' : 'border-line-strong focus:border-primary-500 focus:ring-primary-500/15'}`
}
