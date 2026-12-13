# 03. Contratos de Custom API y pasos de plugin (Corte A)

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-09**

Diccionario en `02` (aprobado). Excepciones a la definición en `00`: este documento aplica **E-08, E-09 y E-10** (aprobadas el 2026-12-09). La Custom API del Corte B (`CopiarAccion`) se escribe en la segunda vuelta. El plugin de Assign entra al Corte A (E-12).

## 0. Reglas comunes

| ID | Regla |
|---|---|
| DC-01 | **Forma.** Todas son **unbound** y **Action** (`IsFunction = false`), porque todas escriben. `AllowedCustomProcessingStepType = 0` (ninguno): nadie puede registrar pasos propios sobre ellas. `IsPrivate = false`. Un tipo de plugin por API, en `Sanic.Dbac.Plugins.Api.<Nombre>` |
| DC-02 | **Gate (D-28, BP-PP-014).** `ExecutePrivilegeName` nombra un privilegio de tabla con la forma que usa la plataforma: `prv<Accion><nombre lógico de la tabla>`, por ejemplo `prvCreatesanic_dbac_tbl_lote` (forma verificada en Dev el 2026-12-09 sobre una tabla de la PoC). La plataforma rechaza la llamada antes de entrar al plugin si el invocador no tiene ese privilegio, con cualquier profundidad |
| DC-03 | **Errores.** Todo rechazo es `InvalidPluginExecutionException` con el mensaje `DBAC-<AREA>-<NNN>: <texto en español>`. El código es estable y la app y las páginas lo traducen. Toda excepción no prevista se captura, se traza **solo su tipo** y sale como `DBAC-GEN-001` (BP-PP-053, lección de 2026-001). Ningún mensaje ni traza lleva valores de negocio (RNF-06) |
| DC-04 | **Elevación (§6 Seguridad).** Solo eleva lo que este documento marca como elevado, y siempre **después** de verificar al invocador. El invocador se captura antes de elevar y se escribe explícito donde haga falta (E-06): bajo SYSTEM, `UserId` e `InitiatingUserId` valen SYSTEM |
| DC-05 | **Lo que sobra.** Un parámetro de entrada que no está en el contrato no existe para la API. Un JSON de entrada con una clave desconocida se rechaza con `DBAC-GEN-002` |
| DC-06 | **Presupuesto de tiempo.** Toda API que recorre filas corta a los **90 segundos** de reloj y devuelve lo que falta (BP-PP-053). La operación completa tiene 2 minutos |
| DC-07 | **Parámetros por variable de entorno.** Las APIs leen umbrales de las variables de entorno de `09` §3, nunca de una constante: tamaño de lote (50), máximo de filas (2.000), máximo de bytes del archivo (5 MB, medido en S-A06), plazo de evidencias (120 min), retención de Fila de carga (30 días), cuenta de servicio, condición 4 activa. La cuenta de servicio llega como Object ID de Entra y se resuelve a `systemuserid` en cada ejecución: si no corresponde a exactamente un usuario activo, `DBAC-CFG-001`; si una variable falta, no tiene valor o el valor no es válido, `DBAC-CFG-002` |

## 1. `ProcesarArchivo`

`sanic_dbac_capi_procesararchivo` · `CAPI - DBAC - Procesar archivo`. La llama el PCF de la página "Carga de archivo" (RF-09, RF-10, RF-12, RNF-06, D-14, D-15).

**Gate:** `prvCreatesanic_dbac_tbl_lote` (Supervisor y Sistema; el Administrador salió con E-11). **Elevación:** solo para leer el Secreto vigente.

| Parámetro | Dir. | Tipo | Req | Nota |
|---|---|---|---|---|
| `nombrearchivo` | IP | String | S | Solo el nombre, hasta 260 caracteres |
| `contenido` | IP | String | S | Bytes del archivo en base64. El tamaño real lo mide S-A06 |
| `loteid` | OP | Guid | | Vacío si el archivo se rechazó antes de crear el lote |
| `estado` | OP | Integer | | Valor de `ch_estadolote` |
| `filas` | OP | Integer | | Filas de datos leídas |
| `codigoerror` | OP | String | | Si se rechazó entero: `DBAC-CAR-0NN` |

**Orden de validación.** El primer fallo detiene y no escribe nada salvo el lote rechazado con su Error de carga (fila 0):

1. `contenido` es base64 válido y su largo decodificado es como máximo el máximo de bytes → si no, `CAR-001`.
2. Es UTF-8 válido, con o sin BOM → si no, `CAR-002`. El formato del archivo real es I5: si viene en Windows-1252, cambia esta regla.
3. Hay encabezado y al menos una fila → si no, `CAR-003`.
4. Delimitador: el que reconoce más encabezados configurados entre `,`, `;` y tabulador. Comillas según RFC 4180. Una comilla sin cerrar → `CAR-004`.
5. Cada encabezado se compara recortado y sin distinguir mayúsculas contra `columnaplantilla.encabezado` activas. Un encabezado repetido → `CAR-005`. Un encabezado desconocido se ignora y se avisa con una advertencia en la fila 0.
6. Debe existir la columna con destino Tipo → si no, `CAR-006`. Por cada tipo presente en el archivo, deben estar todas sus columnas obligatorias → si no, `CAR-007`, con la columna.
7. Filas de datos hasta el máximo → si no, `CAR-008`.

**Escritura (contexto del invocador, salvo el paso 2):**

1. Crea el Lote (Recibido, nombre de archivo, total de filas, fecha de último avance).
2. **Eleva**, lee la fila vigente de Secreto (`sanic_vigente = Sí`; si no hay exactamente una → `CAR-009`, sin crear nada) y guarda en memoria valor y versión.
3. Por cada fila: identifica el tipo; enmascara la tarjeta (solo los últimos 4); calcula la llave de duplicados; arma el JSON por código de columna **sin el número completo**; crea la Fila de carga (Pendiente). La fila con un tipo desconocido o inactivo se crea igual y `ProcesarFilas` la rechaza con motivo.
4. Devuelve el lote. El número completo existe solo en memoria de esta llamada y nunca se escribe.

**Llave de duplicados.** `HMAC-SHA256(secreto, mensaje)` en hex minúscula. El mensaje son los valores de las columnas con `enllave = Sí` del tipo, ordenados por código de columna, cada uno recortado y en mayúscula, separados por `U+001F`, con el código del tipo adelante. La tarjeta entra completa, solo dígitos.

**Tarjeta válida:** de 13 a 19 dígitos después de quitar espacios y guiones. Si no lo es, la fila se marca para que `ProcesarFilas` la rechace con `CAR-106`, y no se calcula llave.

## 2. `ProcesarFilas`

`sanic_dbac_capi_procesarfilas` · `CAPI - DBAC - Procesar filas`. El PCF la llama en bucle hasta `pendientes = 0`. `Conciliar` hace lo mismo con un lote colgado (RF-10, RF-11, RF-12, RF-26).

**Gate:** `prvCreatesanic_dbac_tbl_lote`. **Sin elevación.** Corre con los privilegios del invocador, que es supervisor, administrador o la cuenta de servicio.

| Parámetro | Dir. | Tipo | Req | Nota |
|---|---|---|---|---|
| `loteid` | IP | Guid | S | |
| `filafallida` | IP | Integer | - | Número de fila que hizo fallar la llamada anterior (E-08). Se marca Rechazada con `CAR-199` antes de seguir |
| `procesadas` | OP | Integer | | En esta llamada |
| `pendientes` | OP | Integer | | Las que quedan |
| `estado` | OP | Integer | | Valor de `ch_estadolote` |

**Previo:**

- El lote existe y su propietario es el invocador, o el invocador es la cuenta de servicio → si no, `SEG-001`.
- Lote Rechazado o Procesado → devuelve `pendientes = 0` sin hacer nada (idempotente).

**Por fila**, de a "tamaño de lote" filas Pendientes en orden de número, todo **validado antes de escribir** (E-08):

1. Tipo existente y activo → `CAR-101`.
2. Columnas obligatorias del tipo presentes → `CAR-102`.
3. CIF de exactamente 12 caracteres después de recortar → `CAR-103`.
4. Tarjeta válida → `CAR-106`.
5. Llave de duplicados igual a la de una asignación **abierta** → `CAR-104`.
6. Llave igual a una fila anterior del mismo lote → `CAR-105`.
7. Resolución del usuario (RF-11): un correo se busca en `systemuser` por `internalemailaddress`; otro valor, en Mapeo de identificador activo. Si no hay exactamente un usuario activo → advertencia `CAR-201`, sin asignar.
8. El usuario resuelto tiene un rol funcional (Usuario por rol, activo) habilitado para el tipo (N:N) → si no, advertencia `CAR-202`, sin asignar.
9. Se puede asignar sin error: el usuario resuelto tiene `prvReadsanic_dbac_tbl_asignacion` (es decir, un rol de DistriBAC). Se comprueba **antes** con `RetrieveUserPrivilegeByPrivilegeName`. El invocador tiene `As` con alcance Organización (E-14), así que la unidad del usuario no importa. Se comprueba antes porque un fallo de escritura revierte toda la llamada (E-08) → si no, advertencia `CAR-203`, sin asignar.
10. El cliente ya tiene una asignación abierta con otro propietario → advertencia `CAR-204`, sin asignar (D-11).

**Escritura** de la fila que pasó los rechazos (1 a 6):

- Upsert de Cliente por CIF, con el nombre.
- Upsert de Teléfono y Dirección por su clave. Un teléfono o dirección existente con `valido = No` **no se reactiva** y suma la advertencia `CAR-205` o `CAR-206`.
- Crea la Asignación en la etapa inicial del tipo, con códigos, rol de cola, últimos 4, llave, versión, lote, fila, JSON y `enetapadesde`.
- Si hay usuario, la asignación nace con ese propietario y el Cliente pasa a ese propietario (Teléfono y Dirección lo siguen por cascada). Sin usuario, queda del invocador (§6 Datos).
- Marca la fila Cargada o Cargada con advertencia y escribe sus Errores de carga. La fila rechazada se marca Rechazada con su Error de carga.

**Cierre:** sin pendientes, el lote pasa a Procesado con los contadores, y las filas Cargadas se borran (§6 Datos, Retención). Si la llamada falla de forma inesperada, el mensaje es `DBAC-GEN-001|fila=<n>`: el PCF vuelve a llamar con `filafallida = n` (E-08).

## 3. `PublicarConfiguracion`

`sanic_dbac_capi_publicarconfiguracion` · `CAPI - DBAC - Publicar configuracion` (RF-02, RF-04, RNF-13, D-02).

**Gate:** `prvWritesanic_dbac_tbl_acciondisponible` (Administrador y Sistema). **Sin elevación** (E-02).

| Parámetro | Dir. | Tipo | Req | Nota |
|---|---|---|---|---|
| `version` | OP | Integer | | La nueva versión vigente |
| `filas` | OP | Integer | | Filas de "Acción disponible" vigentes |
| `errores` | OP | String | | JSON `[{"codigo":"PUB-00N","detalle":"…"}]`. Si no está vacío, no se publicó nada |

**Validaciones**, sobre la configuración activa, juntando **todos** los errores antes de responder:

- Las tres de la definición:
  - Una sola etapa inicial por tipo → `PUB-001`.
  - Toda etapa no final y activa tiene al menos una acción activa → `PUB-002`.
  - Ninguna etapa activa en modo Proceso automático → `PUB-003`.
- Las de coherencia (E-10), para no publicar algo que el teléfono no puede usar:
  - Etapa destino de otro tipo o inactiva → `PUB-004`.
  - Etapa de back office sin rol de cola → `PUB-005`.
  - Requisito de Campo sin campo, o campo de Valor de catálogo sin catálogo → `PUB-006`.
  - Acción sin ningún rol → `PUB-007`.
  - JSON de requisitos de una acción de más de 20.000 caracteres → `PUB-008`.
  - Usuario por rol con `sanic_rolcodigo` distinto del código de su rol → `PUB-009` (`05` §3).

**Escritura**, solo si no hay errores:

1. Versión nueva = máxima vigente + 1.
2. Borra todas las filas de "Acción disponible".
3. Crea una fila por cada combinación de tipo activo, etapa activa, acción activa y rol de la acción que además esté habilitado para el tipo.

Todo corre en la misma transacción: si falla, queda la versión anterior.

**Esquema de `sanic_requisitos`** (cierra `02` V-05):

```json
{
  "v": 1,
  "requisitos": [
    {"codigo": "FOTO_FRENTE", "tipo": "foto", "etiqueta": "Frente de la cedula", "obligatorio": true, "minimo": 1, "orden": 1, "condicion": null},
    {"codigo": "NUMERO_ID", "tipo": "campo", "etiqueta": "Numero de identificacion", "obligatorio": true, "orden": 3,
     "campo": {"tipodato": "texto", "sensible": true, "largomaximo": 20, "minimo": null, "maximo": null, "patron": "^[0-9A-Z-]{1,20}$", "valores": null},
     "condicion": {"campo": "RECEPTOR_TITULAR", "valor": "NO"}},
    {"codigo": "COMENTARIO", "tipo": "comentario", "etiqueta": "Comentario", "obligatorio": true, "orden": 9, "condicion": null}
  ]
}
```

`tipo` admite `foto`, `campo` y `comentario`. `tipodato` admite `texto`, `entero`, `decimal`, `fecha`, `sino` y `catalogo`; en `catalogo`, `valores` es `[{"codigo":…,"etiqueta":…}]` con los valores activos en orden. Una acción de Entrega de tarjeta con 10 requisitos ronda los 3 KB.

**Contenido del Historial que escribe el cliente:**

- `sanic_datos`: `{"<código de campo>": "<valor como texto>"}`, solo con campos no sensibles.
- Campos sensibles: van como Evidencia de tipo Dato sensible, con `requisitocodigo` = código del campo.
- `sanic_evidenciasdeclaradas`: fotos más datos sensibles.

## 4. `ObtenerEvidencia`

`sanic_dbac_capi_obtenerevidencia` · `CAPI - DBAC - Obtener evidencia`. La llama la página "Revisión de asignación", una vez por evidencia, recorriendo los índices de un historial (RF-22, RNF-07, D-12). Cambio aprobado el 2026-12-13 (`07` C-1): recibe historial e índice, no el id de la evidencia, porque nadie salvo el oficial lee Evidencia (`04`).

**Gate:** `prvCreatesanic_dbac_tbl_accesoevidencia` (Supervisor, Back office y Administrador). **Elevación:** para leer la evidencia y crear el registro de acceso.

| Parámetro | Dir. | Tipo | Req | Nota |
|---|---|---|---|---|
| `historialid` | IP | Guid | S | |
| `indice` | IP | Integer | S | Desde 0. Orden: código de requisito y fecha de creación |
| `total` | OP | Integer | | Evidencias del historial |
| `tipo` | OP | Integer | | `ch_tipoevidencia` |
| `requisitocodigo` | OP | String | | |
| `imagen` | OP | String | | Base64 de la imagen **completa** (A-01), vacío si es dato |
| `valor` | OP | String | | Vacío si es foto |
| `estado` | OP | Integer | | `ch_estadoevidencia` |

**Orden:**

1. Captura `invocador = context.InitiatingUserId` **antes** de elevar.
2. Eleva y lee el historial, su asignación y sus evidencias en el orden de `indice`. Si el historial no existe, o `indice` está fuera de 0 a `total - 1` → `EVI-001`. La autorización (paso 3) va **antes** de devolver `total`: sin acceso no se revela cuántas hay.
3. Autoriza con la primera condición que se cumpla, en este orden. Si ninguna se cumple → `SEG-002`, sin registro de acceso:
   1. El propietario del historial es el invocador.
   2. El invocador tiene `prvCreatesanic_dbac_tbl_anulacion` (solo Supervisor). Con un solo supervisor y alcance Organización, eso alcanza (E-14).
   3. El invocador tiene `prvWritesanic_dbac_tbl_acciondisponible` (solo Administrador).
   4. La variable "condición 4 activa" vale Sí **y** el invocador tiene una fila activa de Usuario por rol con el rol de cola de la asignación.
4. Estado Borrada → `EVI-002`, con registro de acceso igual: se intentó ver.
5. Crea el Acceso a evidencia, elevado, con `accedidopor = invocador`, la condición, la fecha y `ownerid` = la cuenta de servicio, explícito (E-06).
6. Lee la imagen completa por bloques (`InitializeFileBlocksDownload` y `DownloadBlock`, como el spike) y la devuelve.

## 5. `Conciliar`

`sanic_dbac_capi_conciliar` · `CAPI - DBAC - Conciliar`. La llama F1 cada 5 minutos con la conexión de la cuenta de servicio (D-07, D-20, D-29, RF-23, RF-25, RF-26, RNF-10, RNF-11, RNF-16).

**Gate:** `prvReadsanic_dbac_tbl_secreto` (solo Sistema). **Sin elevación:** corre como la cuenta de servicio, que es lo que la protección reconoce (E-06).

| Parámetro | Dir. | Tipo | Nota |
|---|---|---|---|
| `huellas`, `validados`, `revision`, `esperando`, `efectos`, `lotes`, `vaciadas`, `purgadas` | OP | Integer | Contadores |
| `cortado` | OP | Boolean | Se cortó por presupuesto |
| `milisegundos` | OP | Integer | |

**Prioridades** (§6 Lógica E), cada una solo si queda presupuesto (DC-06):

1. **Huellas.** Cada Evidencia Pendiente con imagen presente (o con valor, si es dato) recibe SHA-256 sobre la imagen completa o el valor en UTF-8, sus bytes y el estado Conciliada.
2. **Validación y efectos por asignación.** Los eventos Pendientes, y los Para revisión por Foto faltante o Depende, se agrupan por asignación. Se ordenan por propietario, secuencia y fecha del dispositivo (§6 Lógica F). Por evento:
   - Con Anulación → se marca Resuelto sin efectos (DD-08).
   - Si un evento anterior del grupo quedó en revisión en esta pasada → Para revisión, Depende.
   - Evidencias presentes por requisito menores que las declaradas o que el mínimo: si venció el plazo desde `fechasincronizacion` → Para revisión, Foto faltante; si no, **espera** y corta el grupo.
   - `etapaorigencodigo` distinta de la etapa actual de la asignación → Para revisión, Acción fuera de etapa (E-09).
   - Si pasa → Validado, y aplica los efectos en **una única función**: etapa destino con sus códigos y etiqueta, rol de cola, `enetapadesde`, `abierta` si el destino es final, deep link, teléfono o dirección no válidos según la marca de la acción, evidencias marcadas para borrar y `etapadestinocodigo` en el evento.
   - "Etapa corregida", Tomada y Liberada: se aplican igual, con su efecto propio.
   - "Etapa corregida" además marca Resuelto todo evento anterior en revisión de esa asignación.
   - Cuando un Foto faltante se recupera, se vuelven a evaluar los Depende posteriores en la misma pasada.
3. **Vencimiento.** Lo cubre el punto 2 con el plazo.
4. **Lotes colgados.** Lotes en Recibido o Procesando sin avance en 15 minutos: ejecuta la misma lógica de `ProcesarFilas` como la cuenta de servicio.
5. **Vaciado.** Evidencias de eventos validados cuya acción marca "borra evidencia": vacía imagen y valor y deja Borrada con `fechaborrado`. Fila y huella quedan (D-20).
6. **Purga.** Filas de carga no Cargadas con más días que la retención: se borran.

**Idempotencia:** otra corrida sin cambios no escribe nada (spike S5).

## 6. Pasos de plugin (E-04: los 8, todos en el Corte A por E-12)

### 6.1 `ValidarHistorial`: Create de Historial, PreOperation (20), síncrono

`STEP - DBAC - historial - Create - PreOperation - ValidarHistorial`

**Rechazos duros**, solo de seguridad (§6 Lógica G):

- `ownerid` del Target distinto de `InitiatingUserId` → `HIS-001`.
- Tipo de evento Asignada o Reasignada sin un Update de Asignación con `ownerid` en la cadena de `ParentContext` (§6.3) → `HIS-002`.
- "Etapa corregida" sin `prvCreatesanic_dbac_tbl_anulacion` o sin comentario → `HIS-003`.
- Tomada o Liberada de alguien sin una fila de Usuario por rol con el rol de cola → `HIS-004`.

Un rechazo duro revierte la sincronización: es el caso de la Incidencia (D-30).

**Marcas**, sin rechazar, leyendo con permisos elevados la configuración y Usuario por rol:

- Escribe `fechasincronizacion` y el nombre (`02` §2.22).
- Tipo Acción de una etapa en modo **Campo**, y el propietario de la asignación ya no es el autor → Cruce, motivo Cruce por reasignación (D-09). No aplica a acciones de back office, Tomada, Liberada ni Etapa corregida, cuyo autor nunca es el propietario (`07` C-2, aprobado el 2026-12-13).
- Tipo Acción: el autor no tiene un rol funcional activo que esté en la N:N de la acción → Para revisión, Acción fuera de rol. La acción no existe activa en la etapa **declarada** → Para revisión, Acción no vigente. Faltan campos obligatorios aplicables según sus condiciones → Para revisión, Campo faltante. Evidencias declaradas menos que la suma de mínimos aplicables → Para revisión, Foto faltante. Acción con `borraevidencia = Sí` sin deep link → Para revisión, Campo faltante, detalle "deep link" (`07` C-3, RNF-16).
- Asignada y Reasignada nacen **Validado**: no tienen efectos que aplicar.
- Si no aplica nada de lo anterior → Pendiente. Resuelve `accionid`.

**No compara la etapa de origen con la del servidor** (E-09): eso lo hace `Conciliar`, en orden.

### 6.2 `Proteger`: seis pasos, PreOperation (20), síncronos

| Paso | Filtro | Regla | Error |
|---|---|---|---|
| Update de Historial | `estadovalidacion`, `motivorevision`, `detallerevision`, `fechavalidacion`, `etapadestinocodigo` permitidas solo a cuenta de servicio o SYSTEM; **cualquier otra columna** rechazada para todos | Inmutable (RNF-10) | `PRO-001` |
| Delete de Historial | — | Siempre | `PRO-002` |
| Update de Evidencia | `imagen`, `valor`, `huella`, `bytes`, `estado`, `fechaborrado` | Con `huella` ya escrita, solo cuenta de servicio o SYSTEM. Sin huella, el autor puede subir la imagen | `PRO-003` |
| Delete de Evidencia | — | Siempre | `PRO-002` |
| Update de Asignación (otro paso, independiente de `Reasignar`) | `etapaid`, `etapacodigo`, `etapaetiqueta`, `rolcolaid`, `rolcolacodigo`, `enetapadesde`, `abierta`, `deeplink`, `tomadaporid` | Solo cuenta de servicio o SYSTEM | `PRO-004` |
| Create de Acceso a evidencia | — | Solo SYSTEM, que es `ObtenerEvidencia` elevada | `PRO-005` |

La cuenta de servicio se identifica por la variable de entorno, comparando contra `InitiatingUserId` (E-06).

**Riesgo declarado y aceptado el 2026-12-13 (`07` O-3):** el **Create** de Asignación no está protegido. Supervisor y back office tienen `C` para que las API corran con sus privilegios (`04`), así que por Web API el supervisor podría crear una asignación con cualquier etapa. Se acepta porque hay un solo supervisor y Asignación está auditada; la app oculta "Nuevo" (`07` AM-07). Cerrarlo exigiría un noveno paso, contra D-25.

### 6.3 `Reasignar`: Update de Asignación con filtro `ownerid`, PreOperation (20), síncrono

`STEP - DBAC - asignacion - Update - PreOperation - Reasignar`, con `filteringattributes = ownerid`. **No se registra sobre Assign:** S-ASG (2026-12-09) midió que un `PATCH` de `ownerid` por la Web API dispara solo Update, y que un `AssignRequest` del SDK dispara Assign y además Update. Con el paso en Update se ven los dos caminos una sola vez. **Corre con los privilegios del invocador, sin elevar** (§6 Seguridad).

**Entrada:** la asignación y el nuevo propietario, que tiene que ser un usuario: asignar a un equipo → `ASG-003`.

**Orden:**

1. Lee la asignación. Si está cerrada (`abierta = No`) → `ASG-004`.
2. Junta el **grupo**: esta asignación más las demás asignaciones abiertas del mismo cliente (E-13).
3. Para cada asignación del grupo, el nuevo propietario tiene una fila activa de Usuario por rol con un rol funcional habilitado para su tipo (N:N). Si falla alguna → `ASG-002`, con el tipo que no recibe, y **no se mueve nada**.
4. Las demás del grupo que todavía no son del nuevo propietario se reasignan con **Update de `ownerid`** dentro de la misma operación. Ese Update anidado entra a este mismo paso, que reconoce por una `SharedVariable` en la cadena de `ParentContext` que ya validó el grupo y no lo repite (medido en S-ASG).
5. El Cliente pasa al nuevo propietario con Update de `ownerid`. Teléfono y Dirección lo siguen por cascada parental, en la misma transacción (D-17, S-ASG E3 y E4).
6. Por cada asignación del grupo crea un Historial: tipo Asignada si el propietario anterior era quien cargó el lote y la asignación nunca tuvo oficial, o Reasignada si no. Lleva `usuariodestinoid`, `etapaorigencodigo` = la etapa actual, `secuencia` = la mayor de ese autor en esa asignación + 1 y `fechadispositivo` = ahora.

**Lo que no hace:** no toca la etapa ni el rol de cola, no comparte nada y no reasigna Historial ni Evidencia (DD-06). Un oficial con registros sin sincronizar de la asignación anterior llega después como Cruce (D-09).

## 7. Catálogo de códigos

| Código | Texto (es) |
|---|---|
| GEN-001 | Error inesperado. Avise a TI |
| GEN-002 | Parametro invalido o desconocido |
| SEG-001 | El lote no le pertenece |
| SEG-002 | No tiene permiso para ver esta evidencia |
| CFG-001 | La cuenta de servicio configurada no corresponde a un unico usuario activo. Avise a TI |
| CFG-002 | Falta o es invalida una variable de entorno de DistriBAC. Avise a TI |
| CAR-001 | El archivo supera el tamano permitido o esta danado |
| CAR-002 | El archivo no esta en UTF-8 |
| CAR-003 | El archivo no tiene encabezado o no tiene filas |
| CAR-004 | Comillas sin cerrar en el archivo |
| CAR-005 | Encabezado repetido |
| CAR-006 | Falta la columna del tipo |
| CAR-007 | Falta una columna obligatoria del tipo |
| CAR-008 | El archivo supera el maximo de filas |
| CAR-009 | No hay un secreto vigente. Avise a TI |
| CAR-101 | Tipo desconocido o inactivo |
| CAR-102 | Falta un dato obligatorio |
| CAR-103 | CIF invalido |
| CAR-104 | Ya existe una asignacion abierta igual |
| CAR-105 | Fila repetida en el archivo |
| CAR-106 | Numero de tarjeta invalido |
| CAR-199 | La fila provoco un error interno |
| CAR-201 | No se encontro el usuario asignado (advertencia) |
| CAR-202 | El usuario no tiene un rol que reciba este tipo (advertencia) |
| CAR-203 | No se puede asignar a ese usuario (advertencia) |
| CAR-204 | El cliente ya tiene otro responsable (advertencia) |
| CAR-205 | Vuelve un telefono marcado como no valido (advertencia) |
| CAR-206 | Vuelve una direccion marcada como no valida (advertencia) |
| PUB-001 a PUB-009 | §3 |
| EVI-001 | La evidencia no existe |
| EVI-002 | La evidencia ya fue borrada |
| HIS-001 | El registro no pertenece a quien lo sincroniza |
| HIS-002 | Tipo de evento no permitido |
| HIS-003 | Solo un supervisor corrige la etapa, con comentario |
| HIS-004 | No pertenece al rol de la cola |
| ASG-002 | El usuario destino no tiene un rol que reciba este tipo |
| ASG-003 | Solo se asigna a un usuario, no a un equipo |
| ASG-004 | La asignacion esta cerrada |
| PRO-001 | El historial no se modifica |
| PRO-002 | El historial y la evidencia no se borran |
| PRO-003 | La evidencia conciliada no se modifica |
| PRO-004 | La etapa solo cambia por eventos |
| PRO-005 | El acceso a evidencia se registra solo desde el sistema |

Sin tildes, como todo texto que viaja en un código de error y se compara.

## 8. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-07 | Un `ExecutePrivilegeName` sobre un privilegio de tabla custom funciona como gate | Al construir la primera API |
| V-08 | ✅ Cerrada por S-A06 (2026-12-13): la API aceptó hasta 80 MB y los dos caminos desde la página (fetch desde el PCF y Power Fx `Environment.<api>`) hasta 30 MB con bytes exactos. `sanic_dbac_ev_maximobytes` queda en 5 MB (un CSV de 2.000 filas pesa unos 300 KB). Camino elegido: Power Fx, el soportado (`spikes/s-a06/README.md`) | — |
| V-12 | ✅ Cerrada por S-ASG (2026-12-09): el Update anidado entra al mismo paso y se reconoce por la cadena de `ParentContext`; la cascada parental corre en la misma transacción y un fallo revierte todo | — |
