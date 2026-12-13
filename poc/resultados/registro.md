# Registro de resultados — PoC DistriBAC (2026-006)

Completar durante las pruebas (`guia/paso-a-paso.md`). Marcar con [x]. "Camera" = control Camera (máx. 640x480). "Add picture" = control Add picture (resolución completa, diálogo del sistema).

## 0. Dispositivos

| | Android | iOS |
|---|---|---|
| Modelo | | |
| Versión del SO | | |
| Versión de Power Apps Mobile | | |
| Usuario (UPN) | user6@55xljh.onmicrosoft.com | user1 (prueba omitida: producción es solo Android, decisión del usuario 2026-12-08) |
| Nombre puesto en la app (Estado) | | |
| Copia de seguridad de fotos activa (Google Fotos / iCloud Fotos) antes de empezar | [ ] sí [ ] no | [ ] sí [ ] no |
| Fecha y hora de las pruebas | 2026-12-08, 15:00–15:40 (hora local) | omitida |

## 1. Línea base (ANTES de cualquier foto)

Cantidad de archivos/fotos en cada lugar.

| Lugar | Android | iOS |
|---|---|---|
| Galería / Fotos: Cámara o Recientes | | |
| Galería: Capturas de pantalla / Importados | | |
| Galería: Papelera / Eliminados recientemente | | |
| Archivos: Imágenes / DCIM / Pictures | | |
| Archivos: Descargas / Download | | |
| Google Fotos / iCloud Fotos (nube, desde la PC) | | |
| Almacenamiento de la app (Power Apps) — iOS: Documentos y datos | n/a | |

## 2. Prueba I1 — rastros de la foto

| Comprobación | Android | iOS |
|---|---|---|
| Camera sin conexión: ¿aparece foto nueva en galería? | [x] no [ ] sí → dónde: | [ ] no [ ] sí → dónde: |
| Camera: ¿aparece en Archivos / descargas / capturas? | [x] no [ ] sí: | [ ] no [ ] sí: |
| Camera: ¿Google Fotos / iCloud la respaldó? | [ ] no [ ] sí | [ ] no [ ] sí |
| Add picture sin conexión: ¿foto nueva en galería? | [x] no [ ] sí → dónde: | [ ] no [ ] sí → dónde: |
| Add picture: ¿ofreció elegir fotos existentes de la galería? | [ ] no [x] sí | [ ] no [ ] sí |
| Add picture: ¿aparece en Archivos / descargas? | [x] no [ ] sí: | [ ] no [ ] sí: |
| Add picture: ¿Google Fotos / iCloud la respaldó? | [ ] no [ ] sí | [ ] no [ ] sí |
| Tras sincronizar: ¿aparece algo nuevo en algún lugar? | [x] no [ ] sí: | [ ] no [ ] sí: |
| Tras sincronizar: ¿se purgó lo que había? | [ ] n/a [ ] sí [ ] no | [ ] n/a [ ] sí [ ] no |
| **"0 fotos en el celular" con Camera** | [x] cumple [ ] no cumple | [ ] cumple [ ] no cumple |
| **"0 fotos en el celular" con Add picture** | [x] cumple (no deja copia) [ ] no cumple — pero permite elegir una foto existente de la galería | [ ] cumple [ ] no cumple |

Legibilidad (documento de PRUEBA impreso al 100%):

| | Android | iOS |
|---|---|---|
| Camera: línea más pequeña legible (pt) | | |
| Camera: ¿se lee la línea de 6 pt completa? | [x] sí (cuesta: pantalla chica) [ ] no | [ ] sí [ ] no |
| Add picture: línea más pequeña legible (pt) | | |
| Add picture: ¿se lee la línea de 6 pt completa? | [x] sí [ ] no | [ ] sí [ ] no |
| **Veredicto: Camera alcanza para leer una cédula** | [x] sí, al límite (observado en pantalla Comparar; las fotos guardadas no eran del documento) [ ] no | [ ] sí [ ] no |

Medidas del servidor (`reporte.py`): dimensiones y KB de las fotos

| Método | Ancho x alto (px) | KB | Android/iOS |
|---|---|---|---|
| Camera | 480x640 (vertical) | 521–583 | Android |
| Add picture | 1382x1843 (y 1280x2772) | 160–314 | Android |

Retención (`retencion.py`): [x] fotos borradas y verificadas vacías · Observaciones: 6 eventos aceptados procesados, 0 fotos remanentes; el evento `DBAC-C67E-0001 · ENTREGAR` no se tocó porque quedó Pendiente (ver H3). Nota: en esta prueba el usuario invirtió los métodos (0001 con Add picture, 0002 con Camera), lo confirman las resoluciones.

**Conclusión I1 (Android):** ningún control deja foto en galería, archivos ni papelera, ni antes ni después de sincronizar. Camera respeta el tope de 640x480 y es legible al límite. Add picture da resolución completa pero **ofrece elegir fotos existentes de la galería**: un oficial podría subir una foto vieja en vez de una captura en vivo (riesgo de integridad de la evidencia). Recomendación para el diseño: Camera como control de captura.

## 3. Prueba I2 — perfil sin conexión y sincronización

Datos ya medidos en el servidor: perfil con 6 tablas; relaciones 3 de 15 (0 explícitas + 3 implícitas por columnas Image); 1:N/M:N 0 de 1; autorreferencias 0; columnas Image 3 de 14.

| Medición | Android | iOS |
|---|---|---|
| ¿La configuración completa llegó al teléfono (5 requisitos en Entregar tarjeta)? | [x] sí [ ] no | [ ] sí [ ] no |
| Sincronización inicial (reinstalación, Wi-Fi normal), segundos | no medida (PoC acotada) | omitida |
| Filas/tablas que informa el mensaje inicial | | |
| Delta: eventos creados offline / fotos totales | 12 eventos (6 Iniciar ruta + 6 Entregar, refs 0020–0025) / 18 fotos Camera | omitida |
| Velocidad/forma de la conexión lenta usada | Datos móviles LTE normales; señal débil no simulable, reemplazada por corte de conexión a mitad de la subida + cálculo | omitida |
| Segundos hasta `En línea · todo sincronizado` | servidor: 91–170 s desde la hora del dispositivo hasta la creación (incluye tiempo en modo avión); el usuario no cronometró | omitida |
| KB totales subidos (de `reporte.py`) | ~11.0 MB (18 fotos, 485–678 KB c/u, mediana 623 KB) ≈ 1,85 MB por entrega | omitida |
| ¿Se retomó tras cortar a mitad? ¿Duplicados? | Sí, retomó solo. 0 duplicados por Client Id, 18/18 fotos completas | omitida |
| Cambio de requisito en el servidor: minutos hasta verlo en el teléfono | no medido (PoC acotada) | omitida |
| Observaciones | Los 6 Entregar quedaron Pendientes por H3 y se conciliaron a mano (Update JSON de foto1): 8/8 Aceptados, 9 tarjetas ENTREGADAS. Ver H5 | |

## 4. Prueba I3 — rechazo del servidor

| Caso | Android | iOS |
|---|---|---|
| 4.1 Reasignación, modo `rechazar`: ¿qué mostró Estado de envíos? | Sin confirmar 2 (por H3), aceptados 8, rechazados 0, revertidos 0 (el contador de la app no detectó la reversión); el evento de 0005 desapareció del teléfono | omitida |
| 4.1 ¿Apareció el error en "estado del dispositivo"? Texto: | Sí, aviso emergente al sincronizar: "Local offline change(s) couldn't be applied to Dataverse. user with id 8b7e… does not have AppendToAccess right(s) for record with id 2186… of entity Assignment (card)…" (en inglés, con GUIDs, sin la referencia DBAC) | omitida |
| 4.1 ¿Apareció en Sync Error (`reporte.py`)? | [x] sí [ ] no (1 Sync Error, 22:14:05 UTC, acción Create) | [ ] sí [ ] no |
| 4.1 ¿Se destrabó la cola? ¿se perdió algún evento sin aviso? | Sí: `0012 · INICIAR_RUTA` se aceptó en la misma sincronización. Nada se perdió sin aviso. La tarjeta 0005 siguió en la lista (sin etapa ni acciones) hasta el siguiente ciclo de descarga | omitida |
| 4.2 Modo `marcar`: ¿llegó como Rechazado con motivo? ¿lo mostró la app? | No ejecutada: en la reasignación el rechazo es de la plataforma (seguridad), antes del plugin; el modo del plugin no cambia nada (ver H4) | omitida |
| 4.3 Requisito incumplido (config cambiada offline): resultado | No ejecutada (PoC acotada) | omitida |
| Patrón recomendado (rechazar vs marcar) y por qué | Ver H4 | |

## 5. Bonus I7 — auditoría de lectura de la columna Image

Corrido por el agente (`auditoria_lectura.py`): ninguna lectura generó registro en la tabla Audit de Dataverse en 8 min. Pendiente: buscar en Microsoft Purview (Audit) las lecturas hechas en las pruebas. Resultado Purview: ______

## 6. Errores de Studio (si los hubo al abrir la app por primera vez)

Pegar el texto completo de cada error del Comprobador:

Registrado por el agente (2026-12-08). Todos corregidos en `app/generar_src.py` y redesplegados:

| # | Síntoma | Causa raíz | Corrección |
|---|---|---|---|
| 1 | `desplegar_app.py`: KeyError `References/DataSources.json` | El .msapp de Studio usa `\` en las rutas internas | Lector que normaliza rutas |
| 2 | Comprobador: JSON no serializa binarios (scrComparar) | `JSON(..., IncludeBinaryData)` en `Label.Text` (solo se permite en comportamiento) | Tamaño calculado en OnSelect/OnChange |
| 3 | Comprobador: Patch inválido, `foto1` tipo Text, se esperaba Record | `colFotos` sembrada con `foto: ""` (texto) y columna Image de Dataverse = record `{Full, Value}` | Sin siembra; `{Full: f, Value: f}` |
| 4 | Teléfono: lista vacía | TextInput clásico sin `Default` muestra "Text input" y filtraba por eso | `Default: ""` |
| 5 | Teléfono: tocar la tarjeta no hace nada | Hijos de la galería sin `OnSelect = Select(Parent)` | Se agrega a todo hijo de galería |
| 6 | Teléfono: Camera "isn't set up properly" | Falta `Camera: 0` (Studio la pone siempre) | Se agrega a todo control Camera |
| 7 | Teléfono: sin conexión no aparece "Entregar tarjeta" tras "Iniciar ruta" | La etapa la mueve el plugin en el servidor; la asignación actualizada baja un ciclo de sincronización después | Etapa efectiva calculada en el teléfono (último evento no rechazado más reciente que la asignación) |
| 8 | "en el servidor, esperando fotos" en eventos que no subieron | `Created On` se llena localmente sin conexión | Estado basado solo en `Validation` |

Lección para el diseño: generar la canvas sin Studio funciona, pero cada propiedad que Studio pone por defecto (Camera, Default, Select(Parent)) hay que replicarla a mano. Costo real, no bloqueante.

### Hallazgos de diseño (no se corrigen en la PoC, decisión del usuario 2026-12-08)

- **H1. `ValidarEvento` no valida la etapa de origen.** El servidor aceptó dos `INICIAR_RUTA` seguidos sobre `DBAC-C67E-0001` y `DBAC-C67E-0002`. En el diseño final el servidor debe rechazar una acción que no corresponde a la etapa actual (y eso exige que los eventos encadenados sin conexión lleguen en orden; verificar en etapa 2).
- **H2. La etapa avanza solo en el servidor.** La app sin conexión necesita calcular la etapa efectiva localmente para encadenar acciones sin señal; depende del reloj del teléfono (comparación `Device Time` vs `Modified On`). En etapa 2: definir si la etapa la escribe el cliente o se mantiene derivada.
- **H3. El reproductor sin conexión sube las fotos por el endpoint de columna (bytes), que NO dispara el mensaje Update.** El plugin `CompletarFotos` (Update, filtro foto1..3) nunca se ejecutó con las subidas del teléfono: `DBAC-C67E-0001 · ENTREGAR` quedó Pendiente con las 3 fotos en el servidor. Prueba controlada (2026-12-08, evento `DBAC-C67E-0002 · ENTREGAR · 153534`): subir foto3 por `PATCH .../sanic_dbac_ev_foto3` (octet-stream) → foto guardada, estado sigue Pendiente; la misma foto por `PATCH` JSON (Update) → Aceptado y asignación ENTREGADA. Nota: la foto3 de ese evento es la imagen sintética `documento-prueba.png`, no una captura del teléfono. Consecuencia para el diseño: la validación en dos fases no puede depender de un plugin en Update de columnas Image; alternativas a evaluar en etapa 2: conciliación programada de eventos Pendiente, o columna File/registro hijo por foto (creación = mensaje Create, que sí dispara plugins).
- **H4. En la reasignación, el rechazo lo hace la seguridad de Dataverse, no el plugin.** Al perder la propiedad, el oficial pierde `AppendTo` sobre la asignación y el Create del evento falla antes de `ValidarEvento`. El reproductor revierte el registro local y muestra el error de plataforma en inglés con GUIDs: diagnosticable para TI, opaco para el oficial. La cola no se traba. Para el diseño: (a) el mensaje al oficial hay que construirlo en la app (cruzar Sync Errors con la referencia); (b) el patrón "marcar" no aplica a este caso porque el registro nunca llega al plugin; (c) para que el evento llegue y quede marcado, el oficial necesitaría AppendTo con alcance de unidad de negocio, lo que amplía su acceso: decisión de seguridad para la etapa 2.
- **H5. El control Camera entrega PNG RGBA: ~620 KB por foto de 0,31 MP.** La misma foto en JPEG al 85 % pesa ~71 KB (9 veces menos). Por entrega (3 fotos) se suben ~1,85 MB. Estimación: con 3G a ~1 Mbit/s, ~15 s por entrega; con 4G débil a ~2 Mbit/s, ~8 s. Volumen: ~300 entregas por día (1.500 por semana) ≈ 555 MB/día de subida en total, ~17 MB por oficial y por día (≈9 entregas). Es manejable, pero en etapa 2 conviene evaluar reducir el tamaño antes de subir; la canvas sin conexión no puede recomprimir, así que es una decisión de diseño (aceptar el costo, o recomprimir en el servidor solo para el almacenamiento, que no reduce la subida).
- **Incidente de herramienta (2026-12-08):** `reasignar.py --revertir` (sin probar) devolvió a user6 las 120 asignaciones DBAC del entorno, incluidas las de user1 y user2. Se restauraron por sello de referencia (977F → user1, 7122 → user2) y se verificaron releyendo; el script quedó limitado al sello del UPN de `--desde`. Ningún dato de la prueba se perdió.

## 7. Evidencia para Auditoría Interna

| Evidencia | Dónde está | Adjunta |
|---|---|---|
| Capturas de la galería/Fotos/Archivos ANTES (línea base) en cada teléfono | | [ ] |
| Capturas DESPUÉS de capturar sin conexión (Camera y Add picture) | | [ ] |
| Capturas DESPUÉS de sincronizar | | [ ] |
| Salida de `reporte.py --guardar` (`resultados/reporte-*.json`) | | [ ] |
| Salida de `retencion.py` (fotos borradas y verificadas vacías) | | [ ] |
| Rol `SR - DBAC - Oficial PoC` (privilegios) y quién lo tiene | `instalar.py --solo-verificar`, `cargar_datos.py` | [ ] |
| Resultado I7 (Purview o registro a medida) | | [ ] |
| Conclusión: ¿"0 fotos en el celular" se cumple con Camera? ¿con Add picture? | | [ ] |
| ¿Auditoría acepta el almacén transitorio privado de la app como "0 fotos en el celular"? | Pendiente de validar con Auditoría Interna | [ ] |
| Controles complementarios a evaluar (MDM/Intune, bloqueo de copia de seguridad) | | [ ] |

Firmado por: ______________  Fecha: ______________
