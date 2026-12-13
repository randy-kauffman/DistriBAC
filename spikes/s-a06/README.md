# Spike S-A06: PCF de carga en página personalizada

Corrido el 2026-12-13 en el Dev del estudio (`org36e60d9d`). Cierra A-06 (definición) y V-08 (diseño `03`).

El prefijo de todo es `sanic_dbac_s6_` y está en `sanic_dbac_sol_poc`. Se borra con la PoC (E-07).

## Qué se armó

| Pieza | Nombre | Quién |
|---|---|---|
| Custom API de eco (no guarda nada) | `sanic_dbac_s6_Eco` + `Sanic.Dbac.SpikeA06.Eco` | `instalar.py` |
| PCF | `sanic_SanicDbacS6.CargaArchivo` 0.0.1 | `pac pcf push` |
| App model-driven y página | `S6 Spike carga` / `S6 Carga` | El usuario, con `GUIA.md` |
| Acceso de user11 | Rol `SR - DBAC - Spike S2` asociado a la app | Script |

Todas las mediciones se hicieron como **user11**, que no es maker (Basic User más el rol del spike), sobre la app publicada y sin ventana (`medir.mjs`).

## Resultados

**Servidor solo, sin PCF** (`techo-servidor.mjs`, user11 por Web API): aceptó hasta **80 MB**, y el hash coincidió en todos los casos.

**En la página publicada** (`medir.mjs`):

| MB | Lectura en el navegador | Camino A (`fetch`) | Camino B (Power Fx) |
|---|---|---|---|
| 0,1 | 24 ms | 0,3 s | 1,2 s |
| 1 | 88 ms | 0,8 s | 0,6 s |
| 2 | 0,2 s | 1,4 s | 1,1 s |
| 5 | 0,3 s | 1,5 s | 1,4 s |
| 10 | 0,6 s | 3,6 s | 2,5 s |
| 20 | 1,6 s | 5,6 s | 4,4 s |
| 30 | 3,2 s | 9,1 s | 6,8 s |

En todos los casos la API devolvió exactamente los bytes enviados.

## Respuestas a A-06

1. **Lee el archivo sin guardarlo: sí.** Usa `<input type=file>` con `File.arrayBuffer()` y lo pasa a base64 en memoria. Lo único que persiste es lo que haga la Custom API.
2. **Se puede usar en una página personalizada: sí.**
   - El entorno ya tiene `iscustomcontrolsincanvasappsenabled = true`.
   - Los componentes de código en páginas personalizadas son GA (Learn, 2026-12-13).
3. **Genera la descarga: sí, por los dos caminos.**
   - Con el camino A, desde la respuesta del `fetch`.
   - Con el camino B, desde una propiedad de entrada que Power Fx llena con la respuesta.
   - Detalle de diseño: el PCF descarga cuando el valor **cambia**. Si dos respuestas son idénticas, la segunda no descarga. El PCF real tiene que disparar la descarga con una clave distinta en cada envío, por ejemplo el id del lote.
4. **Cómo invoca la Custom API: por los dos caminos, sin límite práctico hasta 30 MB.**
   - **A:** el PCF hace un `fetch` a `/api/data/v9.2/<api>`. El frame del PCF tiene el origen del CRM, aunque el reproductor canvas cargue desde `apps.powerapps.com`. Por eso el `fetch` es del mismo origen y lleva la cookie de sesión. **No es una API documentada del PCF**: `context.webAPI` solo hace CRUD.
   - **B:** el PCF expone el base64 en una propiedad `bound` y Power Fx llama a `Environment.<api>({...})`. **Es el camino soportado** y fue igual o más rápido que A desde 1 MB.
5. **Límite de tamaño (V-08):** no se encontró hasta 30 MB por ninguno de los dos caminos, ni hasta 80 MB en el servidor. El tope lo va a poner el tiempo del plugin real (parseo y validación), no el transporte.

## Recomendación

- **Camino B.** Es soportado, rinde igual o mejor que A, y deja la llamada a la API visible en Power Fx: el error se muestra con `IfError` en la página.
- **El PCF hace solo la lectura y la descarga.** Nada de autenticación ni de llamadas propias.
- **`sanic_dbac_ev_maximobytes` se queda en 5 MB (5242880).**
  - El transporte aguanta mucho más.
  - Con `maximofilas` = 2000, un CSV real pesa unos 300 KB.
  - 5 MB deja holgura y corta temprano un archivo equivocado.

## Lo que no se midió

- **El tamaño de la respuesta por el camino B.** Solo se probaron 2 KB.
  - El reporte de errores de un lote de 2000 filas pesa menos de 1 MB.
  - Se confirma al construir la página real, con un lote de 2000 filas con error.
- **El tiempo del plugin real con 2000 filas.** Es otro spike: el de `ProcesarArchivo`, al construir.
