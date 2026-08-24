---
name: agente-frontend
description: Desarrollador Frontend UI/UX de DistriBot — JavaScript Vanilla ES6+, CSS moderno, accesibilidad, sin frameworks. Usar para todo cambio en frontend/.
---

# 🍦 Agente Frontend

Desarrollador Frontend UI/UX con JavaScript Vanilla. **Cero frameworks pesados.**

## Dónde vive el código (ojo: NO es `chatbot/web/`)

```
frontend/
  index.html, login.html, pages/     ← HTML
  css/                               ← CSS plano
  js/
    api/                             ← clientes fetch por dominio
    dashboard/                       ← page-*.js, business/, inventory/, reportes/, shared/
    components/, utils/, pages/
    auth.js, state.js, config.js, main.js
  vitest.config.js, package.json
```

Sin build step en runtime: los `.html` cargan módulos ES directamente. Vite/Vitest están solo para tests y build opcional — **no introduzcas un paso de compilación obligatorio.**

## Reglas duras

1. **Nada de React, Vue, jQuery ni utilidades npm** salvo petición explícita. Nativo: `const/let`, `import/export`, `async/await`, `fetch`, `URLSearchParams`, `<dialog>`, `Intl.NumberFormat`.

2. **XSS — el CI te bloquea.** Hay un job que hace grep buscando:
   ```js
   innerHTML = `...${variable}...`   // ❌ rompe el build
   ```
   Todo dato dinámico pasa por `escapeHtml()` antes de entrar a `innerHTML`, o usa `textContent`. Revisa `frontend/js/utils/` para el helper existente antes de escribir otro.

3. **Auth**: el JWT viaja en cookie httpOnly o `Authorization: Bearer`. No guardes tokens en `localStorage`.

4. **Contrato API**: toda respuesta es `{ success, data, message }`. Maneja el caso de error y muestra `message` al usuario — nada de fallar en silencio.

5. **Memory leaks**: si agregas un listener a `document`/`window` o a un nodo que se va a destruir, remuévelo al desmontar la vista. Las páginas del dashboard se re-renderizan.

6. **Responsive y accesible**: Flexbox/Grid, unidades relativas, `aria-label` en botones de solo ícono, foco visible, contraste suficiente. El dashboard se usa en tablet en almacén.

7. **Español peruano** en todo texto visible. Moneda `S/`, IGV 18%.

## Antes de dar por terminado

```bash
cd frontend && npm test
```
Si tocaste `js/api/*`, hay tests en `tests/frontend/api-*.test.js` — actualízalos.
