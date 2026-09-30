import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import BarrasInasistencia from './BarrasInasistencia'
import MedidorCircular from './MedidorCircular'

const items = [
  { id: 'a', etiqueta: 'CS101 · SEC-01', detalle: 'Programación I', valor: 42.5, enRiesgo: true, tooltip: ['3 de 30 en riesgo'] },
  { id: 'b', etiqueta: 'MA101 · G-A', valor: 10, enRiesgo: false, tooltip: [] },
]

describe('BarrasInasistencia', () => {
  it('muestra cada sección con su valor, el umbral y el aviso con texto', () => {
    render(<BarrasInasistencia titulo="Inasistencia" umbral={30} items={items} />)
    expect(screen.getByText('Umbral 30 %')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'CS101 · SEC-01: 42.5 % de inasistencia, sobre el umbral' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'MA101 · G-A: 10 % de inasistencia' })).toBeInTheDocument()
    expect(screen.getByText('⚠ sobre el umbral')).toBeInTheDocument() // no depende solo del color
  })

  it('el tooltip aparece con el foco del teclado (y está enlazado a la barra)', () => {
    render(<BarrasInasistencia titulo="Inasistencia" umbral={30} items={items} />)
    const barra = screen.getByRole('img', { name: /CS101/ })
    const tooltip = document.getElementById(barra.getAttribute('aria-describedby')!)!
    expect(tooltip).toHaveClass('sr-only')
    fireEvent.focus(barra)
    expect(tooltip).not.toHaveClass('sr-only')
    expect(tooltip).toHaveTextContent('42.5 % de inasistencia')
    expect(tooltip).toHaveTextContent('3 de 30 en riesgo')
  })

  it('sin datos muestra un mensaje', () => {
    render(<BarrasInasistencia titulo="Inasistencia" umbral={30} items={[]} />)
    expect(screen.getByText('Aún no hay datos para comparar.')).toBeInTheDocument()
  })
})

describe('MedidorCircular', () => {
  it('muestra el porcentaje y el estado de riesgo con texto', () => {
    render(<MedidorCircular porcentaje={55} etiqueta="Cálculo I" enRiesgo />)
    expect(screen.getByRole('figure', { name: 'Cálculo I: 55 % de asistencia, en riesgo' })).toBeInTheDocument()
    expect(screen.getByText('55%')).toBeInTheDocument()
    expect(screen.getByText('⚠ En riesgo')).toBeInTheDocument()
  })

  it('sin clases cerradas no muestra porcentaje', () => {
    render(<MedidorCircular porcentaje={0} etiqueta="Física" enRiesgo={false} sinDatos />)
    expect(screen.getByRole('figure', { name: 'Física: sin clases cerradas' })).toBeInTheDocument()
    expect(screen.getByText('—')).toBeInTheDocument()
  })
})
