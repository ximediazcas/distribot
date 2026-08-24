/**
 * Guarda de sincronía entre la landing y el catálogo de planes.
 *
 * La landing escribe sus precios en HTML estático a propósito (una página que
 * los pinta con JS se queda en blanco ante cualquier error y se indexa peor).
 * El costo de esa decisión es que el HTML puede desincronizarse del catálogo:
 * exactamente lo que pasó cuando terminos.html publicó S/ 349 durante meses
 * para un plan de S/ 699.
 *
 * Este test es lo que paga ese costo. Si alguien cambia un precio o un límite
 * en frontend/js/data/planes.js y no en landing.html (o al revés), el CI falla
 * diciendo qué celda no cuadra.
 */

import { readFileSync } from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import { describe, it, expect, beforeAll } from 'vitest'

import {
  PLANES,
  PLANES_ORDEN,
  DESPEGUE_12,
  FILAS_COMPARATIVA,
  formatSoles,
  costoRutaMensualEquivalente,
  ahorroDespegue12,
  ahorroDespegue12Pct,
} from '../../frontend/js/data/planes.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const LANDING = path.resolve(__dirname, '../../frontend/pages/landing.html')

let doc
let html

beforeAll(() => {
  html = readFileSync(LANDING, 'utf8')
  doc = new DOMParser().parseFromString(html, 'text/html')
})

describe('Tabla comparativa de la landing', () => {
  it('tiene las columnas en el mismo orden que PLANES_ORDEN', () => {
    // Arrange: el mapeo fila→columna de los demás tests depende de este orden.
    // Si las columnas se reordenan sin actualizar el catálogo, todas las
    // comparaciones de abajo estarían leyendo la celda equivocada.
    const encabezados = [...doc.querySelectorAll('.cmp-table thead th[data-plan]')]

    // Act
    const slugs = encabezados.map((th) => th.dataset.plan)

    // Assert
    expect(slugs).toEqual(PLANES_ORDEN)
  })

  it('declara en el HTML todas las filas de FILAS_COMPARATIVA', () => {
    const enHtml = [...doc.querySelectorAll('.cmp-table tbody tr[data-fila]')].map(
      (tr) => tr.dataset.fila,
    )
    const enCatalogo = FILAS_COMPARATIVA.map((f) => f.id)

    expect(enHtml).toEqual(enCatalogo)
  })

  // Una aserción por celda: el mensaje de fallo apunta al plan y a la fila
  // exactos en vez de a un diff gigante de toda la tabla.
  FILAS_COMPARATIVA.forEach((fila) => {
    PLANES_ORDEN.forEach((slug, columna) => {
      it(`fila "${fila.id}" · columna "${slug}" coincide con el catálogo`, () => {
        // Arrange
        const tr = doc.querySelector(`.cmp-table tbody tr[data-fila="${fila.id}"]`)
        expect(tr, `falta la fila data-fila="${fila.id}" en landing.html`).not.toBeNull()

        // Act
        const celda = tr.querySelectorAll('td')[columna]
        expect(
          celda,
          `la fila "${fila.id}" no tiene celda para la columna ${columna} (${slug})`,
        ).toBeTruthy()

        const enHtml = celda.textContent.trim().replace(/\s+/g, ' ')
        const esperado = fila.valor(PLANES[slug])

        // Assert
        expect(
          enHtml,
          `landing.html dice "${enHtml}" y planes.js dice "${esperado}" ` +
            `para ${slug} / ${fila.etiqueta}`,
        ).toBe(esperado)
      })
    })
  })

  it('marca como ancla la misma columna que el catálogo', () => {
    const ancla = doc.querySelector('.cmp-table thead th.is-ancla')

    expect(ancla).not.toBeNull()
    expect(ancla.dataset.plan).toBe(
      PLANES_ORDEN.find((slug) => PLANES[slug].destacado),
    )
  })
})

describe('Grilla de precios de la landing', () => {
  it('muestra el precio mensual de cada plan tal como lo define el catálogo', () => {
    PLANES_ORDEN.forEach((slug) => {
      const nodo = doc.querySelector(`.pricing-grid [data-plan="${slug}"]`)
      expect(nodo, `no hay tarjeta con data-plan="${slug}" en la grilla`).not.toBeNull()

      const esperado = PLANES[slug].precioMensual

      // El atributo alimenta el toggle mensual/anual...
      expect(
        Number(nodo.dataset.monthly),
        `data-monthly de ${slug} no coincide con planes.js`,
      ).toBe(esperado)

      // ...y el texto es lo que el cliente realmente lee. Los dos tienen que
      // decir lo mismo: se han desincronizado antes.
      expect(
        nodo.textContent.trim(),
        `el precio visible de ${slug} no coincide con planes.js`,
      ).toBe(esperado.toLocaleString('en-US'))
    })
  })

  it('muestra el precio anual solo de los planes que se venden en anual', () => {
    PLANES_ORDEN.forEach((slug) => {
      const nodo = doc.querySelector(`.pricing-grid [data-plan="${slug}"]`)
      const anual = PLANES[slug].precioAnual

      if (anual === null) {
        // Starter no tiene contrato de 12 meses porque dura 3. Publicar un
        // precio anual suyo es la contradiccion que Despegue 12 vino a cerrar.
        expect(
          nodo.dataset.annual,
          `${slug} no se vende en anual pero la landing le pone data-annual`,
        ).toBeUndefined()
      } else {
        expect(
          Number(nodo.dataset.annual),
          `data-annual de ${slug} no coincide con planes.js`,
        ).toBe(anual)
      }
    })
  })
})

describe('DESPEGUE 12', () => {
  it('publica el precio mensual parejo del catálogo', () => {
    const nodo = doc.querySelector(`[data-plan-anual="${DESPEGUE_12.slug}"]`)

    expect(nodo, 'falta la cara anual de la tarjeta de entrada').not.toBeNull()
    expect(nodo.textContent.trim()).toBe(String(DESPEGUE_12.precioMensualParejo))
  })

  it('publica el total anual y la ruta mensual equivalente sin contradecir el cálculo', () => {
    // Estos dos importes sostienen el argumento de venta ("ahorras S/ 828").
    // El catálogo los deriva de los precios de Starter y Comercial, así que si
    // alguno sube, el texto de la landing queda mintiendo salvo que se corrija.
    expect(
      html,
      `la landing debería mencionar el total anual ${formatSoles(DESPEGUE_12.precioAnioTotal)}`,
    ).toContain(formatSoles(DESPEGUE_12.precioAnioTotal))

    expect(
      html,
      `la landing debería mencionar la ruta mensual equivalente ${formatSoles(costoRutaMensualEquivalente())}`,
    ).toContain(formatSoles(costoRutaMensualEquivalente()))
  })

  it('el ahorro declarado se sostiene con los precios vigentes', () => {
    // No lee el HTML: verifica que la aritmética del catálogo siga dando el
    // 20% que se comunica. Si Comercial cambia de precio, esto avisa.
    expect(costoRutaMensualEquivalente()).toBe(
      3 * PLANES.starter.precioMensual + 9 * PLANES.comercial.precioMensual,
    )
    expect(ahorroDespegue12()).toBe(
      costoRutaMensualEquivalente() - DESPEGUE_12.precioAnioTotal,
    )
    expect(ahorroDespegue12Pct()).toBe(20)
  })

  it('cubre los 12 meses con tramos contiguos y sin huecos', () => {
    const meses = Array.from({ length: DESPEGUE_12.mesesPrepagados }, (_, i) => i + 1)
    const cubiertos = meses.filter((mes) =>
      DESPEGUE_12.tramos.some((t) => mes >= t.desde && mes <= t.hasta),
    )

    expect(cubiertos).toEqual(meses)
  })
})
