# Guía paso a paso — PoC DistriBAC (2026-006)

Para vos, que vas a hacer las pruebas con un celular Android y un iPhone. Todo lo demás (tablas, perfil sin conexión, rol, plugin, datos, la app y las herramientas) lo opera el agente: vos no corrés comandos.

> **Regla de oro de las pruebas:** usá SOLO el documento de prueba (`datos/documento-prueba.pdf`). **Nunca fotografíes una cédula real ni una tarjeta real.**

Qué resuelve cada prueba (incógnitas de `factibilidad-tecnica.md` §7):

| Prueba | Incógnita | Pregunta |
|---|---|---|
| 2 | I1 | ¿La foto queda en el teléfono (galería, Archivos, backup)? ¿Alcanza el control Camera (640x480) para leer un documento? |
| 3 | I2 | ¿El modelo configurable cabe en el perfil sin conexión y cuánto tarda en sincronizar con fotos? |
| 4 | I3 | ¿Qué pasa cuando el servidor rechaza lo que el teléfono creó sin conexión? |
| bonus | I7 | ¿La auditoría registra la lectura de una foto? (ya corrido, ver sección 6) |

---

## 0. Cómo se trabaja

**Vos no corrés ningún comando.** Vos hacés lo que exige tus manos (Studio, los dos celulares, mirar la galería) y me avisás con la frase que indica cada paso. Yo corro las herramientas de Python, te digo qué salió y lo anoto en `resultados/registro.md`.

Usuarios de la prueba: **Android = `user6@55xljh.onmicrosoft.com`**, **iPhone = `user1@55xljh.onmicrosoft.com`**.

## 1. Preparación

### 1.1 a 1.6 Ya hechos (2026-12-08)

| Paso | Estado |
|---|---|
| Entorno verificado (88 componentes) | ✅ |
| Rol y 40 asignaciones para cada usuario | ✅ releído |
| Cascarón `DistriBAC PoC` creado en Studio | ✅ (lo hiciste vos) |
| App inyectada e importada (perfil sin conexión, 7 pantallas, 0 problemas) | ✅ releída |
| App compartida con los dos usuarios | ✅ releído |

### 1.6b Primera apertura en Studio (vos, 5 minutos)

Es la primera vez que Studio lee la fuente generada.

1. https://make.powerapps.com → entorno **Dev** → **Aplicaciones** → `DistriBAC PoC` → **Editar**.
2. Mirá el **Comprobador de aplicaciones** (ícono del estetoscopio, arriba a la derecha).
3. **Si hay errores en rojo:** sacá captura o copiá el texto y pasámelo. No sigas con los celulares; lo corrijo y lo vuelvo a desplegar.
4. **Si no hay errores:** **Publicar** → **Publicar esta versión** (aunque no hayas cambiado nada) y **cerrá la pestaña de Studio** (abierta bloquea mis despliegues).

Avisame: **"Studio ok"** o pegame los errores.

### 1.7 Preparar cada celular

Con **Wi-Fi** (no datos móviles) y batería > 50%:

1. Power Apps Mobile → tocá el menú/perfil y confirmá que estás en la cuenta correcta y en el entorno **Dev**.
2. Abrí **DistriBAC PoC**. La primera vez hace la **sincronización inicial** (mensaje con filas/tablas descargadas). Esperá a que termine. Aceptá los permisos de **Cámara** y **Ubicación** (Ubicación: "mientras se usa la app", precisa).
3. Tocá **Estado de envíos** y escribí en el campo de arriba el nombre del teléfono (ej. `Android-Pixel7` / `iPhone-12`). Queda guardado (solo texto).
4. Verificá en **Mis asignaciones** que ves ~40 filas y arriba `● En línea · todo sincronizado`.

### 1.8 Línea base de cada teléfono (antes de cualquier foto)

Anotá (en papel o en el celular, después me lo pasás) **cuántas** fotos/archivos hay HOY en cada lugar de la lista de la sección 2.3 (Android) o 2.4 (iOS). Sin esto no se puede decir "0 fotos nuevas".

Durante todas las pruebas, cuando quieras saber qué ve el servidor, avisame **"reporte"**.

---

## 2. Prueba I1 — ¿la foto queda en el teléfono? (cada dispositivo)

Objetivo: capturar con **Camera** y con **Add picture** sin conexión, buscar rastros de la foto y comparar con la línea base.

### 2.1 Capturas sin conexión (igual en Android e iOS)

1. Activá **modo avión** y comprobá que Wi-Fi y datos móviles están apagados. (El GPS funciona sin red; puede tardar un minuto en fijarse: a cielo abierto o junto a una ventana.)
2. Abrí la app. Arriba tiene que decir `● Sin conexión (modo avión)`.
3. Elegí una asignación **ENT_TARJETA · ASIGNADA** (la primera de la lista, anotá su referencia `DBAC-XXXX-NNNN`).
4. Tocá la asignación → **Iniciar ruta** → **Guardar acción**. (Pide GPS; si dice "Falta: Ubicación de salida", esperá a que el GPS fije y reintentá.) Vuelve a la lista con `✓ Guardado en el teléfono`.
5. Volvé a entrar a la misma asignación (ahora en `EN_RUTA`) → **Entregar tarjeta**. Sacá las 3 fotos del **documento de prueba** (impreso o en pantalla de la PC):
   - **foto1** → botón **Camera** → tocá la imagen de la cámara para disparar.
   - **foto2** → botón **Add picture** → se abre el diálogo del sistema. Elegí **tomar foto con la cámara** (no una existente). Anotá si el sistema te ofrece también la galería.
   - **foto3** → botón **Camera**.
   - Escribí un comentario (opcional) → **Guardar acción**.
6. Repetí 4 y 5 con **otra** asignación, pero las 3 fotos con **Add picture**.
7. Entrá a **Estado de envíos**: tiene que aparecer `▲ Sin confirmar por el servidor: 4` (2 + 2 eventos). En el detalle, la etapa muestra `(en el teléfono, sin confirmar)` mientras no sincronice, y el resumen `Estado del dispositivo`.

### 2.2 Prueba de legibilidad (en el mismo modo avión)

1. Imprimí `datos/documento-prueba.pdf` en A4 **al 100%** (sin "ajustar a la página").
2. En la pantalla **Comparar captura** (botón de abajo en la lista): sacá la misma foto del documento con **Camera** (1) y con **Add picture** (2). La pantalla muestra el tamaño aproximado de cada una. Nada de esto se guarda ni se sube.
3. Mirando la foto en pantalla, anotá en el registro, para cada método, **la línea más pequeña que se lee sin dudar** (hay líneas de 14 a 3 pt con una clave `CLAVE-NN-K7P`).
4. **Criterio:** *legible* = se lee completa la línea de **6 pt** (incluida la clave) y el texto "TARJETA-PRUEBA-0007" de la tarjeta (4 pt) se distingue aunque sea con esfuerzo. *No legible* = la línea de 6 pt no se lee. (Una cédula típica tiene texto de 6–8 pt: si Camera falla a 6 pt, Camera no alcanza.)
5. Más adelante, con las fotos ya subidas, puedo exportarte la foto REAL guardada para revisarla a ojo: avisame **"exportá las fotos"**.

### 2.3 Dónde buscar rastros — ANDROID (hacerlo en modo avión, después reconectado y después de sincronizar)

Para cada lugar anotá la cantidad de archivos nuevos respecto de la línea base:

1. App **Fotos / Galería** → pestaña **Álbumes**: `Cámara` (DCIM/Camera), `Recientes`, `Capturas de pantalla`, y cualquier álbum nuevo. Mirá también **Papelera**.
2. App **Archivos** (Files by Google o "Mis archivos" de Samsung) → **Imágenes** → `Recientes`; carpetas `DCIM`, `Pictures`, `Download` (Descargas).
3. **Google Fotos** (si está): toca tu foto de perfil → **Configuración de Fotos** → **Copia de seguridad**: ¿está activada? Si está activada, mirá en https://photos.google.com desde la PC si aparecieron fotos del documento de prueba. Anotá el estado de la copia de seguridad ANTES de la prueba (si estaba activa, la prueba también mide si Google Fotos subió algo).
4. Carpeta de la app (puede estar bloqueada): en **Archivos** → `Android/data/com.microsoft.msapps` — en Android 11+ no se puede abrir; anotá "no accesible" (es un dato válido: no es "almacenamiento accesible").
5. Si usás Samsung: **Mis archivos** → **Imágenes** → categorías por álbum.

### 2.4 Dónde buscar rastros — iOS

1. App **Fotos** → **Álbumes** → `Recientes`, `Todas las fotos`, `Importados`, **Eliminados recientemente**. Contá las del documento de prueba.
2. App **Archivos** → **En mi iPhone** y **iCloud Drive** → carpetas `Descargas`, y la carpeta **Power Apps** si existe.
3. **iCloud Fotos**: Ajustes → [tu nombre] → iCloud → Fotos: ¿"Sincronizar este iPhone" está activo? Si sí, mirá https://www.icloud.com/photos desde la PC.
4. Ajustes → General → **Almacenamiento del iPhone** → **Power Apps**: anotá el tamaño de "Documentos y datos" antes y después (es el almacén privado de la app: no es galería, pero mide cuánto pesa lo pendiente).

### 2.5 Reconectar, sincronizar, verificar en el servidor, volver a mirar

1. Desactivá el modo avión y activá Wi-Fi. Dejá la **app abierta en primer plano con la pantalla desbloqueada** (la sincronización solo corre así).
2. En **Estado de envíos** esperá a `● En línea · todo sincronizado`. Anotá cuántos segundos tardó (cronómetro desde que apagás el modo avión).
3. Avisame **"sincronizó I1"**. Yo corro el reporte. Esperado: 4 eventos `Aceptado`; las fotos de **Camera** miden ≤ 640x480; las de **Add picture** miden bastante más (resolución completa del teléfono). Yo anoto dimensiones, KB y tiempos en el registro.
4. **Volvé a revisar** TODOS los lugares de 2.3 / 2.4 y comparalos con la línea base. Anotá si se creó alguna foto nueva:
   - ¿Con **Camera**? ¿Con **Add picture**? ¿Dónde?
   - ¿Siguen ahí después de sincronizar?
5. Pregunta clave para Auditoría: **¿"0 fotos en el celular" se cumple?** Si Add picture dejó copia en la galería, el criterio no se cumple con ese control.
6. Retención (simula "ya cargué a Content Manager"): lo corro yo junto con el reporte del paso 3 (marca los aceptados, borra sus fotos y verifica que quedaron vacías).

---

## 3. Prueba I2 — configuración en el perfil sin conexión, sincronización inicial y delta

Hechos ya medidos en el servidor (sin teléfono): el perfil `DistriBAC PoC - Oficial` tiene 6 tablas, **0 relaciones explícitas + 3 implícitas por las 3 columnas Image = 3 de 15**, 0 relaciones 1:N/M:N, 0 autorreferencias y 3 de 14 columnas Image. Lo que falta medir es el comportamiento real en el teléfono.

### 3.1 Sincronización inicial (por dispositivo)

1. Desinstalá **Power Apps** del teléfono y volvé a instalarlo (esto borra la base local). Iniciá sesión con la cuenta de la prueba.
2. Con Wi-Fi normal: cronómetro desde que tocás **DistriBAC PoC** hasta que la lista muestra ~40 asignaciones y `● En línea`. Sacá captura del mensaje de sincronización inicial (muestra filas/tablas). Anotá segundos.
3. Verificá que **la configuración llegó completa**: entrá a una asignación ENT_TARJETA en `EN_RUTA` → **Entregar tarjeta**: tienen que verse 5 requisitos (foto1 y foto2 obligatorios, foto3 opcional, GPS, comentario). Si algo falta, es un hallazgo de I2: anotalo.

### 3.2 Delta con ~3 fotos por evento

1. Modo avión. Con las asignaciones ENT_TARJETA: hacé **Iniciar ruta** y luego **Entregar tarjeta** (3 fotos con Camera) en el mayor número que aguantes, **mínimo 10 asignaciones** (objetivo ~40 si querés el caso completo). Cada evento de entrega lleva 3 fotos.
2. **Conexión lenta.** Datos móviles en una zona de mala señal (anotá barras y tecnología: 4G/3G/H+). Alternativa: hacé una prueba de velocidad (fast.com) en el lugar y anotá el resultado.
3. Cronómetro desde que el teléfono se conecta (app en primer plano, pantalla desbloqueada) hasta `● En línea · todo sincronizado`. Anotá: velocidad usada, cantidad de eventos, cantidad de fotos, segundos.
4. Avisame **"sincronizó I2"** con tus segundos y velocidad. Yo saco KB totales y calculo la velocidad efectiva.
5. Cortá la conexión a mitad (apagá el Wi-Fi mientras sube) y reconectá: ¿se retoma? ¿se duplican eventos? (Avisame **"reporte"** y te digo si hay duplicados.)
6. **Delta de configuración:** con el teléfono en línea, avisame **"foto3 obligatoria"** y yo cambio el requisito en el servidor. Esperá ~5 min (o forzá en **Estado de envíos** → **Abrir estado del dispositivo** → sincronizar) y abrí **Entregar tarjeta** en otra asignación: foto3 debe decir `(obligatorio)`. Anotá cuánto tardó en llegar y avisame **"listo delta"** (lo revierto).

---

## 4. Prueba I3 — el servidor rechaza lo que se creó sin conexión

### 4.1 Reasignación concurrente (rechazo por dueño)

1. (Yo dejo el plugin en `modo=rechazar` antes de que empieces.)
2. En el teléfono: modo avión; **Iniciar ruta** en 2 asignaciones (anotá sus referencias `DBAC-XXXX-000N`). Las dos quedan `▲ pendientes`.
3. Avisame **"reasigná DBAC-XXXX-000N de Android"** (o de iPhone). Yo la paso al equipo de pruebas, simulando al supervisor, y te confirmo.
4. Cuando te confirme, reconectá (app en primer plano). Observá y anotá:
   - En **Estado de envíos**: ¿qué cuentas muestra? (`▲ pendientes`, `✓ aceptados`, `✖ revertidos en el teléfono`.) El contador de revertidos se confirma ~2 min después de que termine la sincronización.
   - Botón **Abrir estado del dispositivo / errores de sincronización**: ¿aparece el error con el mensaje "La tarjeta ya no esta asignada a usted…"?
   - ¿La asignación reasignada sigue en la lista? (Debería desaparecer del teléfono, porque ya no es suya.)
   - ¿El otro evento (no reasignado) se aceptó? ¿Quedó la cola destrabada o atascada?
5. Avisame **"sincronizó I3"**. Yo miro los Sync Error del servidor (¿el rechazo es opaco o diagnosticable?) y restauro la reasignación.

### 4.2 Mismo caso con el patrón "marcar" (comparación)

1. Avisame **"modo marcar"** y espera mi confirmación.
2. Repetí 4.1 pasos 2–4 con otra asignación.
3. Esperado (hipótesis a comprobar): el evento **llega** al servidor con estado `Rechazado` y el motivo, y la app lo muestra en **Estado de envíos** (`✖ Rechazados (marcados por el servidor)`) con el motivo, sin pérdida silenciosa. Anotá si es así.
4. Avisame **"sincronizó 4.2"**: reviso, vuelvo a `rechazar` y restauro.

### 4.3 Requisito incumplido (configuración cambia mientras el teléfono está sin conexión)

1. Teléfono en línea, sincronizado. Modo avión.
2. **Entregar tarjeta** en una asignación `EN_RUTA` con **solo 2 fotos** (foto3 es opcional hoy). Guardá. Queda pendiente.
3. Avisame **"foto3 obligatoria"** y esperá mi confirmación.
4. Reconectá. El servidor ve que ahora la acción exige 3 fotos y el evento declara 2 → debe rechazarlo (`Falta lo obligatorio de la accion…`). Observá lo mismo que en 4.1 (Estado, error del dispositivo) y avisame **"sincronizó 4.3"**: miro el Sync Error y restauro.

### 4.4 Qué anotar siempre

Tiempo hasta que la cola quedó vacía; si hubo que reiniciar la app; si algún evento se perdió sin aviso; texto exacto de cada mensaje.

---

## 5. Cerrar la prueba

1. Pasame tus anotaciones (conteos de galería antes/después, segundos, textos de los mensajes) y las capturas de los teléfonos. Yo completo `resultados/registro.md`, incluida la sección "Evidencia para Auditoría Interna", y guardo el reporte final.
2. Si querés dejar el entorno limpio de datos de prueba: los registros `DBAC-*` son solo de esta PoC; avisá y el agente los borra (no hay script de borrado masivo a propósito).

## 6. Resultado ya medido del bonus I7 (auditoría)

Corrido con `python3 herramientas/auditoria_lectura.py`: la lectura de una foto por la Web API **no generó ningún registro** en la tabla Audit de Dataverse en 8 min (la tabla solo muestra Create/Update/Delete y los accesos de inicio de sesión). Según la documentación de Microsoft, las lecturas se registran en **Microsoft Purview**, que no se puede consultar con estas credenciales. **I7 queda sin confirmar**: hay que buscar en Purview (Audit → actividades de Dataverse) las lecturas hechas durante las pruebas 2 y 3, o construir un registro de acceso a medida. Detalle en `resultados/auditoria-lectura.json`.

## 7. Si algo falla

| Síntoma | Qué hacer |
|---|---|
| `No tiene permiso para descargar actualizaciones` en el teléfono | Avisame: reviso el rol del usuario. |
| La app no aparece en Power Apps Mobile | Confirmá que estás en el entorno **Dev** y con el usuario correcto; si sigue, avisame. |
| Lista vacía | Esperá que termine la sincronización inicial; si sigue vacía, avisame. |
| Errores rojos en Studio al abrir | Ver 1.6b. |
| `Falta: …` al guardar | Es la validación del cliente: falta una foto/GPS/comentario obligatorio. |
| Evento queda `esperando fotos` | Las fotos de un evento llegan en una segunda subida (Dataverse no permite subirlas en el Create); si pasan > 10 min con conexión, avisame **"reporte"**. |
