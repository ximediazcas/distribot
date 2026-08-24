import { describe, it, expect } from 'vitest'
import { formatFecha, escHtml, markdownToHtml, buildSparklineSVG, autoResize } from '../../frontend/js/utils.js'

describe('formatFecha', () => {
  it('convierte YYYY-MM-DD a DD/MM/YYYY', () => {
    expect(formatFecha('2026-05-04')).toBe('04/05/2026')
  })

  it('convierte ISO date a DD/MM/YYYY', () => {
    expect(formatFecha('2026-03-15')).toBe('15/03/2026')
  })

  it('retorna "—" si input es falsy', () => {
    expect(formatFecha(null)).toBe('—')
    expect(formatFecha(undefined)).toBe('—')
    expect(formatFecha('')).toBe('—')
  })

  it('maneja fechas con separadores incompletos', () => {
    expect(formatFecha('2026-01-01')).toBe('01/01/2026')
  })
})

describe('escHtml', () => {
  it('escapa &, <, >', () => {
    expect(escHtml('<script>')).toBe('&lt;script&gt;')
    expect(escHtml('Tom & Jerry')).toBe('Tom &amp; Jerry')
    expect(escHtml('<b>bold</b>')).toBe('&lt;b&gt;bold&lt;/b&gt;')
  })

  it('no modifica texto sin caracteres especiales', () => {
    expect(escHtml('Hello World')).toBe('Hello World')
    expect(escHtml('123')).toBe('123')
  })

  it('retorna string vacío para input vacío', () => {
    expect(escHtml('')).toBe('')
  })
})

describe('markdownToHtml', () => {
  it('convierte **bold** a <strong>', () => {
    const result = markdownToHtml('**bold text**')
    expect(result).toContain('<strong>')
    expect(result).toContain('bold text')
  })

  it('convierte ***italic*** a <em>', () => {
    const result = markdownToHtml('***italic***')
    expect(result).toContain('<em>')
  })

  it('convierte # header a <h2>', () => {
    const result = markdownToHtml('# Título')
    expect(result).toContain('<h2>')
    expect(result).toContain('Título')
  })

  it('preserva código inline entre backticks', () => {
    const result = markdownToHtml('Use `code` here')
    expect(result).toContain('<code>')
    expect(result).toContain('code')
  })

  it('sanitiza tags peligrosos', () => {
    const result = markdownToHtml('<script>alert("xss")</script>')
    expect(result).not.toContain('<script>')
  })
})

describe('buildSparklineSVG', () => {
  it('genera SVG válido para array de puntos', () => {
    const svg = buildSparklineSVG([10, 20, 30, 40, 50])
    expect(svg).toContain('<svg')
    expect(svg).toContain('</svg>')
  })

  it('contiene path para la línea', () => {
    const svg = buildSparklineSVG([10, 20, 30])
    expect(svg).toContain('<path')
  })

  it('tiene punto final en verde', () => {
    const svg = buildSparklineSVG([10, 20, 30, 40])
    expect(svg).toContain('#84e87a')
  })

  it('retorna string vacío para array vacío', () => {
    expect(buildSparklineSVG([])).toBe('')
  })
})

describe('autoResize', () => {
  it('ajusta altura de textarea', () => {
    const textarea = document.createElement('textarea')
    textarea.value = 'Línea 1\nLínea 2'
    document.body.appendChild(textarea)
    autoResize(textarea)
    expect(textarea.style.height).not.toBe('')
    document.body.removeChild(textarea)
  })

  it('respeta altura máxima', () => {
    const textarea = document.createElement('textarea')
    textarea.value = 'A'.repeat(500)
    document.body.appendChild(textarea)
    autoResize(textarea)
    const height = parseInt(textarea.style.height)
    expect(height).toBeLessThanOrEqual(140)
    document.body.removeChild(textarea)
  })
})
