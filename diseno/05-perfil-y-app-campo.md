# 05. Perfil sin conexión y app de campo (Corte A)

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-09**

Cubre RF-16 a RF-19, RNF-01 a RNF-04, RNF-08 y RNF-12 (D-04, D-05, D-08, D-10). La parte 2 de la app (Incidencia de sincronización, rechazos en español y devoluciones del oficial: RF-15, RF-19 y RF-20) es del Corte B y se agrega a este documento en la segunda vuelta.

## 1. Perfil `MOB - DBAC - Oficial`

Todas las reglas son **por propietario o "todas las filas"**, sin "filas relacionadas" (DD-05): el spike lo midió en 1 de 15 relaciones. Los filtros son los del spike, que el servidor validó al publicar.

| Tabla | Criterio | Filtro | Por qué |
|---|---|---|---|
| Asignacion | Filtro | `ownerid eq-userid` y `sanic_abierta = 1` | Solo las abiertas del oficial (RNF-03) |
| Cliente | Filtro | `ownerid eq-userid` | Lo mueve `Reasignar` junto con la asignación (E-12) |
| Telefono | Filtro | `ownerid eq-userid` y `sanic_valido = 1` | Solo teléfonos válidos (RF-16). Uno que `Conciliar` invalida desaparece en la sincronización siguiente |
| Direccion | Filtro | `ownerid eq-userid` y `sanic_valido = 1` | Igual que Teléfono |
| Historial | Filtro | `ownerid eq-userid` y `createdon` en los últimos 14 días | Lo propio y reciente: para el estado efectivo (§3) y para que el oficial vea lo que hizo |
| Evidencia | Filtro | `createdon < 2000-01-01` | **Solo subida**: el filtro no devuelve filas, las fotos no bajan (RNF-03) |
| Accion disponible | Todas las filas | — | La configuración vigente completa (D-02) |
| Usuario por rol | Filtro | `sanic_usuarioid eq-userid` y `sanic_activo = 1` | Los roles funcionales del oficial, para filtrar sus acciones (§3, V-14, aprobado el 2026-12-09) |

- **Incidencia** entra al perfil en el Corte B.
- **Intervalo de sincronización:** el mínimo que permita el perfil. La sincronización solo corre con la app en primer plano y la pantalla desbloqueada (RNF-04), así que la app lo muestra (§4.5).
- **Sin tablas de configuración normalizada en el perfil** (D-02).

## 2. Decisiones de la app

| ID | Decisión | Motivo |
|---|---|---|
| DA-01 | **Standalone en Power Apps Mobile, solo Android** (BP-PP-098, RNF-01). Datos solo desde las tablas del perfil. Ningún conector más que Dataverse | Lo que la PoC probó sin conexión |
| DA-02 | **Fotos solo con el control Camera**, a 640 × 480 (I1b). Ni Add picture, ni Attachments, ni galería, ni `SaveData` de fotos. La foto vive en una colección en memoria hasta el `Patch` de la Evidencia (RNF-08, D-05) | Lo que Auditoría aceptó como "0 fotos en el celular" |
| DA-03 | **Formulario dinámico desde el JSON de "Acción disponible"** (`03` §3), con `ParseJSON`. Una galería de requisitos muestra el control que corresponde a cada `tipodato`. Cada foto requerida abre una pantalla de cámara con la etiqueta del requisito y un marco de encuadre (I1b: frente y reverso con guía) | Un tipo nuevo no exige publicar otra versión de la app (RNF-13) |
| DA-04 | **Secuencia local = segundos desde 2026-01-01 UTC** según el reloj del dispositivo. Es monótona por dispositivo y entra en un entero hasta 2094 | Contar los eventos locales falla cuando los viejos ya no están en el perfil (14 días): la secuencia se repetiría |
| DA-05 | **El GPS no bloquea el guardado.** Si `Location` no da posición en 15 segundos, el registro se guarda sin coordenadas y con `"gps": "sin_senal"` en el JSON del Historial. El reporte lo cuenta | Bloquear dejaría sin registrar una entrega ya hecha. GPS sin conexión no se probó (S-GPS) |
| DA-06 | **El id de cada Historial lo genera la app** con `GUID()` antes del `Patch` (idempotencia del reintento, `02` §2.22). Las Evidencias se crean después, con el lookup a ese Historial | Así un reintento no duplica |
| DA-07 | **Los textos de la app están en español**, sin traducción a 1033: la app la usan solo oficiales de Nicaragua | Las etiquetas de la plataforma sí van en los dos idiomas (`01` §0) |
| DA-08 | **El código de la app vive en el repositorio** como fuente `.pa.yaml`, con el mismo enfoque de la PoC (`poc/app/generar_src.py`) | Versionable y revisable |

## 3. Estado efectivo (D-08)

Una fórmula nombrada única, `nfEtapaEfectiva`, calcula para cada asignación abierta la etapa en la que el oficial la ve:

1. Toma los Historial propios de esa asignación con estado **Pendiente**: los creados sin conexión y los ya sincronizados que `Conciliar` todavía no aplicó.
2. Si no hay ninguno, la etapa efectiva es la del servidor: `sanic_etapacodigo` de la Asignación.
3. Si hay, es el `sanic_destinocodigo` de la fila de "Acción disponible" que corresponde a la acción del **último** de esos eventos, por secuencia.

Los eventos Validados ya están reflejados en la Asignación, porque `Conciliar` mueve la etapa y marca el evento en la misma operación. Los que están Para revisión o en Cruce no mueven nada, y por eso no cuentan.

Las acciones disponibles de una asignación salen de "Acción disponible" filtrada por tipo, etapa efectiva y los roles funcionales del oficial. Los roles salen de "Usuario por rol", que está en el perfil filtrada por el propio usuario (aprobado el 2026-12-09). El oficial tiene `R` sobre esa tabla (`04`). La tabla tiene un lookup a Rol funcional, que no está en el perfil: el código del rol se lee con una columna de texto (V-14).

Si el destino es una etapa final, la asignación sale de la lista de abiertas en ese momento, sin esperar la sincronización.

## 4. Pantallas

### 4.1 Mis asignaciones

- Lista de asignaciones abiertas del oficial: número, cliente, tipo y etapa efectiva.
- Búsqueda por número, CIF o nombre.
- Arriba, el indicador de sincronización (§4.5).

**Propuesta del 2026-12-17, pendiente de aprobación** (pedido del dueño de la solución al revisar el mockup):

- Saludo según la hora con el primer nombre del usuario: "Buenos dias, Ana" (`User().FullName`, disponible sin conexión).
- Tres pestañas con su cantidad:
  - **Pendientes**: abiertas con al menos una acción disponible para el oficial en su etapa efectiva (§3).
  - **En proceso**: abiertas sin acción para él (por ejemplo, entregadas esperando la activación de back office).
  - **Finalizadas**: las que llegaron a una etapa final en los últimos 14 días, con su desenlace (cambio del 2026-12-17: reemplaza a "Gestionadas", que mostraba acciones sueltas y no se entendía). **Cambia el perfil:** Asignación pasa a bajar `abierta = Sí` **o** cerrada hace 14 días o menos, con una columna nueva `sanic_fechacierre` que escribe `Conciliar` al cerrar (`02`). Que el perfil acepte la condición O es la verificación V-30 (S-I2b); si no la acepta, se usan dos reglas o se resigna la pestaña.
- **Fecha de carga**: las pestañas Pendientes y En proceso se agrupan por la fecha de creación de la asignación ("Carga del 13/12"), de la más vieja a la más nueva. Se usa `createdon` de Asignación, que ya baja con el perfil: no hace falta bajar Lote.
- Las pestañas no nombran ningún tipo ni acción: salen de la configuración (RNF-13).
- **El detalle** muestra solo lo necesario para atender: cliente, tarjeta, etapa, aviso de devolución, "También lleva", teléfonos y direcciones. Las acciones y la bitácora van detrás de dos botones, **Registrar acción** y **Ver bitácora**, cada uno en su pantalla.

### 4.2 Detalle de la asignación

- Cliente.
- Teléfonos válidos: un toque llama con `Launch("tel:…")` (RF-16).
- Direcciones válidas: un toque abre el mapa con `Launch("geo:0,0?q=…")`.
- Etapa efectiva, últimas acciones propias y botones de las acciones disponibles (§3).

**Propuesta del 2026-12-17, pendiente de aprobación:** el detalle muestra **la tarjeta (últimos 4 dígitos) y el tipo**, para cotejar con lo que el oficial tiene en la mano, y un recuadro **"También lleva para este cliente"** con las demás asignaciones abiertas del mismo cliente (tarjeta, tipo y etapa efectiva), cada una con acceso a su detalle. Sale de Asignación filtrada por el mismo Cliente, que ya está en el perfil; por D-11 (un cliente, un responsable) todas son del mismo oficial. No cambia el perfil.

### 4.2b Confirmar recepción (propuesta del 2026-12-17, pendiente de aprobación)

Hoy se asume que lo que se carga lo tiene el oficial en la mano. Se propone que **la custodia empiece cuando el oficial la confirma**:

- **Configuración, no código** (RNF-13): la etapa inicial de Entrega de tarjeta pasa a ser **"Por recibir"** (modo Campo). Sus acciones:
  - **"Confirmar recepción"** → "Por entregar". Canal Back office (no pide teléfono ni dirección), solo comentario opcional y **permite bloque**.
  - **"Reportar no recibida"** → **"No recibida"**, con comentario obligatorio. "No recibida" es una etapa en modo Back office con rol de cola **Supervisor** (un rol funcional más): aparece en su cola y en Vencidas. La resuelve con "Etapa corregida" a "Por recibir" cuando llega la tarjeta, o reasigna.
- **En la app** (lo único nuevo): en Pendientes, si hay asignaciones en "Por recibir", un aviso **"N tarjetas por confirmar recepción"** abre la pantalla **Confirmar recepción**: lista por carga con los últimos 4 dígitos, casillas y "Seleccionar todas". Crea un Historial por asignación marcada, igual que una acción individual, también sin conexión. Solo ofrece acciones con "permite bloque", el mismo criterio de D-31 para back office.
- **Cuándo:** al recibir físicamente el lote de tarjetas, antes de salir a ruta. Mientras no confirme, la asignación solo ofrece esas dos acciones: no puede registrar una entrega de algo que no confirmó tener.
- **Toca:** el flujo de ejemplo de la configuración, `07` (la vista "Mi cola" del supervisor ya cubre "No recibida") y el plan de pruebas.

### 4.2c Bitácora de la gestión (propuesta del 2026-12-17, pendiente de aprobación)

**Problema:** el oficial no puede ver por qué le devolvieron una asignación. El comentario de back office está en un Historial **de back office**: el oficial solo lee Historial propio (`04`, `R U`) y el perfil baja solo los propios (§1). Hoy el detalle muestra solo sus últimas acciones.

**Propuesta:**

- Columna nueva en Asignación, `sanic_bitacora` (M(20000), JSON): una entrada por evento con fecha, acción o tipo de evento, autor (nombre y rol funcional), comentario y resultado de la validación. **Sin coordenadas, sin evidencia y sin datos sensibles.** Baja con la Asignación, que ya está en el perfil: no cambia el perfil ni los privilegios.
- La escribe **solo `Conciliar`** (cuenta de servicio): una prioridad nueva agrega a la bitácora cada Historial que todavía no está (marca nueva `sanic_enbitacora` en Historial), en el orden de §6 Lógica F. La carga agrega la entrada inicial. La protección (`03` §6.2) suma `bitacora` a las columnas de Asignación que solo escribe la cuenta de servicio, y `enbitacora` a las de Historial que puede escribir.
- Si la bitácora se acerca al límite, se descartan las entradas más viejas salvo la primera.
- **En la app**, el detalle muestra la bitácora completa, de la más nueva a la más vieja, más los eventos propios que todavía no se enviaron ("Pendiente de envío"). Si la etapa es "Requisitos no cumplidos", arriba aparece un recuadro **"Devuelta por back office"** con el comentario, la fecha y quién la devolvió.
- **Demora:** una entrada aparece en el teléfono después de que `Conciliar` la procesa (hasta 5 minutos) y de la sincronización siguiente.
- **Toca documentos aprobados:** `02` (dos columnas), `03` §5 y §6.2, y `10` cuando exista.
- En la bitácora, un evento propio que todavía no salió del teléfono dice **"Pendiente de envío"**.

### 4.3 Ejecutar acción

Lo que muestra:

- El canal de la acción define qué se elige: Telefónica pide el teléfono marcado, Presencial la dirección visitada.
- Los requisitos del JSON, en orden, con las condiciones evaluadas en vivo.
- El comentario.

Lo que se valida en el dispositivo antes de guardar (RNF-02):

- Campos obligatorios aplicables.
- Largo, rango y patrón (`IsMatch`).
- Mínimo de fotos por requisito.

Si falta algo, el mensaje dice qué falta y **no se guarda** (RF-17).

Al guardar, en este orden:

1. GPS (DA-05).
2. `Patch` del Historial con el id generado (DA-06): tipo Acción, código de acción, etapa de origen = la efectiva, secuencia, evidencias declaradas, fecha del dispositivo en UTC, coordenadas, teléfono o dirección, comentario, JSON de los campos no sensibles y versión de configuración.
3. `Patch` de una Evidencia por foto (con la imagen) y una por dato sensible (con el valor).
4. Se vacía la colección de fotos.

### 4.4 Cámara

- Control Camera a pantalla completa, con el nombre del requisito y un marco de encuadre.
- Botones: tomar, repetir y aceptar. Al aceptar, la foto se agrega a la colección en memoria, con su requisito.
- Muestra cuántas fotos lleva contra el mínimo del requisito.

### 4.5 Pendientes de sincronización

- Cuántos registros faltan subir y la hora de la última sincronización correcta (RF-19, RNF-04).
- Aviso fijo: "Mantenga la aplicacion abierta y la pantalla encendida para sincronizar".
- **Registro de los textos (2026-12-17):** la app trata al oficial de **usted** y con lenguaje formal, sin jerga.
- **Cómo cuenta la app lo que falta subir es la verificación V-13.** Si la plataforma no lo expone, la app cuenta los Historial propios creados desde el último inicio de sincronización correcto y que todavía no tienen `sanic_fechasincronizacion`.

## 5. Mockup

Antes de construir la app se publica un mockup HTML funcional de las pantallas de §4 (BP-PP-102), para que lo apruebe el dueño de la solución. Hecho el 2026-12-13: `mockups/05-campo.html`, pendiente de revisión. Simula sin conexión, GPS sin señal y la sincronización desde un panel lateral.

## 6. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-01 | Un lookup hacia una tabla fuera del perfil no rompe la sincronización (`02`) | S-I2b |
| V-02 | El autonumérico de Evidencia sin conexión (`02`) | S-I2b |
| V-10 | Privilegio de uso sin conexión (`04`) | S-I2b |
| V-13 | Cómo saber cuántos registros faltan sincronizar | S-I2b |
| V-14 | "Usuario por rol" en el perfil filtrada por `sanic_usuarioid eq-userid`: el filtro funciona sobre un lookup a `systemuser` y la app lee el código del rol | S-I2b |
| V-15 | Tiempo de la primera sincronización con unas 40 asignaciones abiertas y la configuración de Entrega de tarjeta | S-I2b |
| V-16 | GPS sin conexión: tiempo hasta la primera posición | S-GPS |
| V-30 | El perfil acepta en Asignación la condición "abierta **o** cerrada hace 14 días o menos" (pestaña Finalizadas) | S-I2b |
