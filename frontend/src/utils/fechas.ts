const formato = new Intl.DateTimeFormat('es-PE', { day: '2-digit', month: 'short', year: 'numeric' })

/**
 * Formatea una fecha ISO "YYYY-MM-DD" como fecha local. No usa new Date(iso),
 * que la interpreta en UTC y en zonas como Perú (UTC−5) mostraría el día anterior.
 */
export function formatearFecha(iso: string): string {
  const [anio, mes, dia] = iso.split('-').map(Number)
  return formato.format(new Date(anio, mes - 1, dia))
}
