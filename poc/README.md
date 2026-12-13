# PoC DistriBAC (2026-006) — canvas offline + fotos controladas

Prueba de concepto técnica para resolver las incógnitas **I1, I2 e I3** de `/home/gmaker/conocimiento/proyectos/2026-006-distribac/factibilidad-tecnica.md` (I4, code apps, queda fuera). Entorno: **Dev** (`org36e60d9d`), solución `sanic_dbac_sol_poc` (unmanaged).

**Empezá por `guia/paso-a-paso.md`.** El registro de resultados va en `resultados/registro.md`.

## Qué hay

| Carpeta | Contenido |
|---|---|
| `herramientas/` | Python (patrón ControlArreglosDePago): `instalar.py` (todo, idempotente, `--solo-verificar`), `cargar_datos.py` (rol + 40 asignaciones por UPN), `reasignar.py` (I3), `reporte.py`, `retencion.py`, `auditoria_lectura.py` (I7), `configurar_plugin.py`, `configurar_requisito.py`, `probar_servidor.py` (reglas del plugin contra el entorno, sin teléfonos), `desplegar_app.py`, `verificar_app.py`, `compartir_app.py`, `generar_snk.py` |
| `plugin/Sanic.DistriBac.Plugins/` | C# net462: `ValidarEvento` (Pre-Create), `AplicarEvento` (Post-Create), `CompletarFotos` (Post-Update) |
| `app/` | `generar_src.py` genera `Src/*.pa.yaml` de la canvas (6 pantallas) |
| `datos/` | `documento-prueba.pdf/.png` (documento ficticio con texto de 14 a 3 pt para la prueba de legibilidad) |
| `guia/` | `paso-a-paso.md` |
| `resultados/` | `registro.md` (plantilla), `auditoria-lectura.json` (resultado I7) y los `reporte-*.json` que se generen |

Todas las herramientas terminan con una línea JSON `{estado, componente, detalle}` y leen las credenciales solo con `herramientas/credenciales.py` (`~/projects/pp_secrets.env`; nunca se imprimen).

## Decisiones

- **Publisher/prefijo:** se reutiliza `Sistemas_Abiertos_Nicaragua` (`sanic`), el mismo de cobranza-movil y ControlArreglosDePago (el entorno es compartido y ya lo tiene). Tablas `sanic_dbac_tbl_*`; rol `SR - DBAC - Oficial PoC`.
- **Image vs File → Image** (3 columnas `Photo1..3` en el evento). Motivos: el control **Camera** (`Photo`) y **Add picture** (`Media`) entregan una referencia de imagen que se asigna directo a una columna Image con `Patch`; el offline de canvas baja imágenes "on view" por defecto y la subida es automática; las columnas File requieren la tabla `FileAttachment` en el perfil y no hay un camino documentado para asignarles el resultado de la cámara en canvas. Costo: cada columna Image consume 1 relación implícita del perfil (tope 14 columnas Image). **File offline NO se probó.** Si el negocio necesita más de 14 fotos por perfil habría que pasar a una tabla hija de fotos (1 columna Image por fila) — ojo con el tope de **una** relación 1:N.
- **Hallazgos de Dataverse verificados contra el entorno (importantes para el diseño real):**
  1. Una columna Image **no primaria no puede subirse en el Create** (`Non-primary image attribute … is not allowed to upload during Create operation`). Las fotos llegan en Update(s) posteriores. Por eso el plugin se divide en dos fases: el evento nace `Pendiente` y `CompletarFotos` lo acepta/rechaza cuando llegan las fotos; la app declara cuántas fotos adjunta (`Photos Declared`).
  2. Al crear una columna Image por la Web API, `CanStoreFullImage` queda en **False** (solo guardaría miniatura 144x144); `instalar.py` lo corrige con un PUT.
  3. Leer una imagen sin `?size=full` devuelve la **miniatura** (144x144): `reporte.py` siempre pide la completa.
  4. El control Location de Power Fx no expone **precisión** del GPS (solo latitud, longitud, altitud): `GPS Accuracy` queda vacío.
- **Perfil offline (`DistriBAC PoC - Oficial`)**, creado por Web API y publicado (consultas de sincronización regeneradas para las 6 tablas): configuración (tipo, etapa, acción, requisito) con regla "todas las filas" (son de organización y chicas); asignaciones: FetchXML `ownerid eq-userid` y `abierta = 1`; eventos: `ownerid eq-userid` y creados en los últimos 14 días. **Relaciones del perfil: 0 asociaciones explícitas + 3 implícitas (ImageDescriptor por las 3 columnas Image) = 3 de 15; 1:N/M:N usadas: 0 (tope 1); autorreferencias: 0; columnas Image: 3 de 14.** Por qué entra holgado: la configuración "aplanada" son 4 tablas de organización sin reglas de "filas relacionadas" (las referencias son lookups N:1 más una copia de texto del código —`Type Code`, `Action Code`…— para filtrar offline sin recorrer un segundo nivel de lookup); lo que consume relaciones son las reglas "solo filas relacionadas", no la cantidad de tablas. Las fotos no se bajan "on sync" (el oficial solo las sube).
- **Plugin:** modo configurable sin recompilar (`configurar_plugin.py`): `rechazar` (excepción → el reproductor revierte y escribe un `Sync Error`) o `marcar` (el registro entra `Rechazado` con motivo, patrón de cobranza-movil). Rechazos: (A) la asignación ya no es del usuario que ejecutó la acción; (B) falta una foto/GPS/comentario obligatorio según la configuración de la acción.
- **Fotos:** viven solo en memoria de la app (`colFotos`) hasta el `Patch` del evento; no hay `SaveData/LoadData` de fotos. Lo único que se persiste con `SaveData` es texto (ids de intentos y el nombre del teléfono).
- **Compilación:** el `.dll` se compila una vez como artefacto de despliegue (`instalar.py` lo hace si el código cambió) y se firma con una clave que vive **fuera** del árbol (`~/.local/share/distribac-poc/distribac.snk`, modo 600). Conservala: Dataverse rechaza actualizar el ensamblado con otra clave.

## Estado de verificación (ver también el informe final)

Verificado releyendo el entorno: solución, 6 tablas con 47 columnas propias + 9 lookups, 3 columnas Image (full), 4 tablas de config con 32 filas, rol (26 privilegios + 488 de Basic User), ensamblado + 3 pasos, perfil offline, reglas del plugin (`probar_servidor.py`: 14/14), cargador, reasignación, retención y reporte (autopruebas).
**NO verificado:** la app canvas dentro de Studio y en un teléfono real (necesita el cascarón, paso 1.4 de la guía); todo lo que ocurre en el dispositivo (I1, I2 en campo, I3 real); `compartir_app.py`; File vs Image offline; Purview (I7).
