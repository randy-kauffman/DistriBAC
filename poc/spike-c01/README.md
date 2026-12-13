# Spike C-01 DistriBAC (2026-006)

El spike junta la evidencia que exige la condición C-01 de `definicion.md` antes de cerrar el modelo:

- **I2b**: el perfil sin conexión real.
- **I3b**: la conciliación y el orden de los eventos.
- **A-01**: la lectura completa de la imagen.
- **I1b**: una cédula real con Camera. Es la única parte manual.

Entorno: Dev `org36e60d9d`, solución `sanic_dbac_sol_poc`, componentes `sanic_dbac_s1_*`. Todos los datos son ficticios.

| Archivo | Qué hace |
|---|---|
| `spike_modelo.py` | Las 8 tablas del perfil de D-10, todas de propiedad de usuario (D-26). Evidencia tiene una sola columna Image, primaria y con imagen completa |
| `plugin/Sanic.DistriBac.Spike/Conciliar.cs` | Custom API `sanic_dbac_s1_Conciliar`, la única vía de efectos (D-07, D-29) |
| `instalar_spike.py` | Instala tablas, lookups, plugin, Custom API y perfil. Es idempotente y acepta `--solo-verificar` |
| `probar_conciliar.py` | Corre los escenarios S1 a S6 contra el entorno y deja el JSON en `../resultados/spike-c01-*.json` |

## Resultados del 2026-12-08

### I2b: perfil sin conexión real

El perfil `DistriBAC Spike C01 - Oficial` tiene 8 tablas:

- Asignación, Cliente, Teléfono, Dirección, Historial e Incidencia se bajan por propietario.
- Acción disponible se baja completa (todas las filas).
- Evidencia es solo de subida: su filtro no devuelve ninguna fila.

El servidor lo publicó y lo dejó con `isvalidated = true`.

- **Relaciones:** 0 explícitas y 1 implícita (la columna Image de Evidencia). Son **1 de 15**, sin ninguna 1:N ni M:N, y con **1 de 14** columnas Image. Queda muy por debajo de la estimación de diseño (8 a 10), porque ninguna tabla usa reglas de "filas relacionadas": todo se resuelve por propietario.
- **La publicación se valida en el servidor.** Una variante de prueba con "filas relacionadas" y sin relaciones definidas fue rechazada con un error explícito, y después se borró.
- **Lo que NO se probó:**
  - No se pudo crear una variante con dos reglas 1:N por API para ver el rechazo del límite: la creación de asociaciones devolvió 400. El límite está documentado en Microsoft Learn ("Mobile offline limitations for canvas apps").
  - El **tiempo de la primera sincronización** y la propagación de un cambio de configuración necesitan una app canvas sobre estas tablas en un teléfono. Esa app no se construyó en el spike.

### I3b y A-01: Conciliar

`probar_conciliar.py --rendimiento 10` pasó los **14 de 14 chequeos**. Las fotos se suben por el endpoint de la columna, el mismo camino que usa el reproductor sin conexión.

| Escenario | Resultado |
|---|---|
| S1 completo | Validado y etapa derivada. **La huella que calcula el servidor es igual al SHA-256 local de la imagen completa** (622 KB, no la miniatura): A-01 queda resuelta con `InitializeFileBlocksDownload` y `DownloadBlock` |
| S2 foto faltante | Antes del plazo espera. Con el plazo vencido pasa a "Para revisión: foto faltante" y la etapa no se mueve. Cuando llega la foto, se recupera y queda Validado |
| S3 encadenados | Sin foto ambos esperan. Con el plazo vencido, E1 queda en "foto faltante" y E2 en "depende de un evento en revisión". Cuando llega la foto, E1 y E2 quedan Validados y la etapa termina en ACTIV |
| S4 llegada invertida | E2 se creó antes que E1. Se aplican en el orden de la secuencia local y la etapa termina en ACTIV |
| S5 idempotencia | Otra corrida no escribe nada |
| S6 rendimiento | 10 entregas con 3 fotos de 622 KB cada una se procesaron en 4,9 s en el servidor: **~162 ms por evidencia**, unas **556 evidencias por llamada de 90 s**. El volumen real es de ~1.500 entregas por semana, unas 900 evidencias por día hábil, así que alcanza de sobra con una llamada cada 5 minutos |

### Hechos de plataforma nuevos

- Una columna Image creada como **primaria** (`IsPrimaryImage = true`) queda con `CanStoreFullImage = true` desde el alta. En la PoC, una columna no primaria quedaba en `false` y había que corregirla.
- Recién creada, una tabla aparece en la colección `EntityDefinitions`, pero el GET por `LogicalName` devuelve 404 durante varios minutos. Hay que leerla por `MetadataId`.
- `PublishXml` de un perfil sin conexión valida la configuración y la rechaza con un mensaje claro.

## I1b, cédula real: hecha el 2026-12-08

Se tomaron frente y reverso con Camera en la PoC, a 640 × 480 y ~530 KB cada una. El número y el nombre se leen bien. Las fechas del frente quedan justas. El reverso es muy legible, incluida la zona de lectura mecánica. Conclusión: **aprobada con las dos caras obligatorias**. Las imágenes se borraron del entorno (verificado: imagen completa y miniatura devuelven 204) y de la copia local.

De paso se confirmó otra vez que la subida sin conexión no dispara Update: el evento quedó "Pendiente" con las dos fotos ya en el servidor. Por eso hace falta `Conciliar`.

### Procedimiento usado (histórico)

Lo hace el desarrollador, con la app de la PoC y una cédula real autorizada:

1. En el teléfono Android de producción, abrí **DistriBAC PoC**, elegí una asignación y ejecutá una acción con foto **usando Camera**.
2. Fotografiá el frente de la cédula con la luz y la distancia que usaría un oficial.
3. Sincronizá.
4. Avisale a Claude. Claude descarga la imagen completa con `herramientas/reporte.py` y alguien de back office confirma que lee el número, el nombre y las fechas.
5. Con la evidencia leída, la imagen se borra del entorno (`herramientas/retencion.py`).
