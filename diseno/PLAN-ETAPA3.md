# Plan de la etapa 3: qué falta diseñar y decidir antes de construir

Proyecto: 2026-006-distribac · Creado: 2026-12-08 · Definición aprobada: `/home/gmaker/conocimiento/proyectos/2026-006-distribac/definicion.md` (2026-12-08).

Regla (reforzada por el dueño de la solución el 2026-12-13): **no se crea ningún componente hasta que el diseño de TODA la solución, Corte A y Corte B, esté escrito y aprobado**, incluidos los playbooks y su revisión (D). Los spikes sí se hacen antes, en Dev del estudio, como descartables que se borran con la PoC (E-07). El diseño se escribe en el orden de los cortes (§6 Lógica J): primero el Corte A, después el B.

## 1. Lo que ya está cerrado

| Pieza | Dónde |
|---|---|
| Definición aprobada, con 31 decisiones (D-01 a D-31) | `definicion.md` §6 |
| C-01: I1b (cédula real), I2b del lado del servidor (1 de 15 relaciones), I3b (`Conciliar` 14/14) y A-01 (huella sobre la imagen completa) | `poc/spike-c01/README.md`, `poc/resultados/spike-c01-20261208-211748.json` |
| A-07: el secreto del HMAC va en una tabla dedicada, por decisión del dueño de la solución | `definicion.md` §10 |
| C-05: validación de Cumplimiento y firma de Auditoría Interna (documentos confidenciales, no se anexan) | `definicion.md` §10 |

## 2. Lo que falta

### A. Decisiones del dueño de la solución

| # | Pendiente | Bloquea |
|---|---|---|
| A1 | ✅ Excepciones E-01 a E-07 aprobadas el 2026-12-08 | — |
| A2 | ✅ Convenciones aprobadas el 2026-12-08, con los tipos nuevos `Canvas`, `CPage` y `MOB` | — |

### B. Diseño del Corte A

| # | Documento | Contenido | Depende de |
|---|---|---|---|
| B0 | `00-excepciones-a-la-definicion.md` | Inconsistencias de la definición y su resolución | — |
| B1 | `01-convenciones.md` | Publisher, prefijo, abreviatura, idiomas, nombres, repositorio | A2 |
| B2 | `02-diccionario-datos.md` | Las 27 tablas: columnas, tipos, choices, claves, relaciones, primaria (BP-PP-192), auditoría, clasificación, y qué entra al perfil sin conexión | A1, A2 |
| B3 | `03-contratos-custom-api.md` | Las 5 Custom API del Corte A (`ProcesarArchivo`, `ProcesarFilas`, `PublicarConfiguracion`, `ObtenerEvidencia`, `Conciliar`): parámetros, gate, elevación, validaciones en orden, códigos de error, efectos e idempotencia. Y los 8 pasos de plugin: validación de Historial, protección y Assign (E-12) | B2 |
| B4 | `04-matriz-privilegios.md` | Los 6 roles con privilegio y profundidad por tabla, privilegios fuera de tablas, chequeo cruzado con los gates de `03` | B2, B3 |
| B5 | `05-perfil-y-app-campo.md` | Perfil sin conexión (filtros por tabla), pantallas de la canvas, fórmula nombrada del estado efectivo, Camera, GPS, pendientes, mockup HTML (BP-PP-102) | B2 |
| B6 | `06-inventario-componentes.md` | Un renglón por componente construible, con su orden y su playbook | B2 a B5 |
| B7 | `07-app-model-driven.md` | Sitemap por rol, vistas, formularios, páginas "Carga de archivo" y "Revisión de asignación", PCF, comandos, mockup HTML | B2, B3, spike A-06 |
| B8 | `08-codigo-plugins.md` | Estructura del paquete .NET, clases, steps, biblioteca de dominio, pruebas (TDD estricto, doble propio) | B3 |
| B9 | `09-alm-despliegue.md` | ✅ Aprobado el 2026-12-13 (v2, E-15, E-16): GitHub Release, instalador web resource, variables de entorno, referencias de conexión | — |
| B10 | `10-plan-pruebas.md` | Sets de aceptación por requisito del Corte A | B3 a B8 |

### C. Spikes que quedan del Corte A

| # | Spike | Bloquea |
|---|---|---|
| S-A06 | ✅ **Hecho el 2026-12-13** (`spikes/s-a06/README.md`): camino Power Fx, máximo 5 MB, V-08 cerrada | — |
| S-V24 | El recurso web abierto por URL directa escribe con la sesión, incluido el valor de una variable de entorno de una administrada (`09` V-24) | Instalador |
| S-A02 | ~~Rol por equipo con profundidad de unidad de negocio~~ **Cancelado por E-14** (2026-12-09): sin unidades de negocio ni equipos propios | — |
| S-I2b | Primera sincronización del perfil real en el teléfono | B5 |
| S-GPS | GPS sin conexión | B5 |
| S-ASG | ✅ **Hecho el 2026-12-09** (`spikes/s-asg/README.md`): el cambio de propietario por Web API dispara solo Update; `Reasignar` va sobre Update de `ownerid`. Residual: confirmar el diálogo Asignar de la model-driven en la aceptación | — |

### E. Diseño del Corte B

Se escribe al cerrar B. Sus documentos y spikes se listan al empezarlo, a partir de la definición §6 Lógica J. Ningún componente se crea antes de que esté aprobado.

### D. Preparación de la construcción

| # | Pendiente | Depende de |
|---|---|---|
| D1 | Herramientas de construcción con sus pruebas, reutilizadas del proyecto más reciente del estudio | B1 |
| D2 | Un playbook por componente (`playbooks/<tipo>/<nombre lógico>.md`), con `power-platform-especificar` | B |
| D3 | Revisión de los playbooks antes de construir | D2 |
