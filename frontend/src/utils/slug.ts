/** Genera un slug válido para el backend (^[a-z0-9]+(-[a-z0-9]+)*$) a partir de un texto. */
export function slugify(texto: string): string {
  return texto
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '') // quita tildes
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 100)
    .replace(/-+$/g, '')
}

export const SLUG_REGEX = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
