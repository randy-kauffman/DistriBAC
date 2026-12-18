# 07. App model-driven (Corte A)

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-13**, con C-1, C-2, C-3, O-4 aplicados en `03` y O-3 aceptado como riesgo declarado. Mockup HTML en `mockups/07-gestion.html` (BP-PP-102), pendiente de revisión

Fuentes: definición §6 "Componentes" (app única con áreas por rol, 3 páginas, 1 PCF, comandos), §6 Lógica B, C, H, I; D-04, D-18, D-19, D-25, D-31; `01` (nombres); `02` (tablas y columnas); `03` (contratos); `04` (privilegios); S-A06 (`spikes/s-a06/README.md`). Verificado en Microsoft Learn el 2026-12-13: un comando con Power Fx abre una página con `Navigate(<página>)` o `Navigate(<registro>, { Page: <página> })`, y la página lee el registro con `Param("id")`; el `recordId` que recibe una página **tiene que ser un GUID**, así que **una página no puede recibir una selección múltiple**; las acciones de Dataverse "no están del todo soportadas en comandos Power Fx cuando llevan parámetros"; una app model-driven oculta del mapa del sitio las tablas que el usuario no puede leer.

Lo del Corte B (página "Copiar acción", vistas de cruces e incidencias, mapa del GPS) se diseña en el Corte B (`PLAN-ETAPA3.md` §E). Este documento deja el lugar previsto.

## 0. Decisiones

| ID | Decisión | Por qué | Alternativa descartada |
|---|---|---|---|
| AM-01 | **Una app**, `MDA - DBAC - Gestion` (`sanic_dbac_mda_gestion`), asociada a los roles Supervisor, Back office, Administrador funcional y Auditoria. Oficial y Sistema no la abren | D-04. El oficial trabaja en la canvas; la cuenta de servicio no usa interfaz | Una app por rol: cuatro sitemaps y cuatro listas de comandos para mantener |
| AM-02 | **El menú no es seguridad.** El mapa del sitio tiene cuatro áreas y cada usuario ve lo que su rol puede leer, porque la plataforma oculta las tablas sin lectura. Las dos páginas llevan además privilegio en el sitemap (§1) | Definición §6: "el acceso real lo da el rol de seguridad, no el menú" | Un sitemap por rol |
| AM-03 | **Camino Power Fx para las Custom API** desde las páginas (`Environment.<api>`), el elegido en S-A06. El PCF solo lee el archivo y genera la descarga | Es el soportado; el `context.webAPI` del PCF no ejecuta Custom API | `fetch` desde el PCF (camino A de S-A06): funciona, pero es la API web cruda sin contrato de la plataforma |
| AM-04 | **La confirmación en bloque elige la selección dentro de la página**, no en la vista: el usuario elige tipo, etapa y acción con "permite bloque", y la página lista las asignaciones abiertas de esa etapa y de su rol de cola, con casillas | Verificado: una página solo recibe un GUID. Así no hace falta JavaScript (BP-PP-091) ni una tabla temporal. Además, elegir la acción primero garantiza que todas las seleccionadas están en la misma etapa | Comando JavaScript que pase la selección (A-09, respaldo de la definición); tabla de selección temporal |
| AM-05 | **El reporte del lote lo genera el PCF**, leyendo Error de carga con `context.webAPI.retrieveMultiple` paginado, con un botón propio "Descargar reporte". CSV UTF-8 con BOM, separador `;` | Definición §6 Lógica B ("lo genera el PCF desde Error de carga"). Un `Concat` en Power Fx queda limitado por el límite de filas de datos (máximo 2.000) y un lote puede tener más errores que filas. El botón dentro del PCF resuelve además el disparo de la descarga que S-A06 tuvo que forzar con una clave por envío | Armar el CSV en Power Fx y pasárselo al PCF |
| AM-06 | **El reparto usa Assign nativo**, uno a uno o en bloque desde la vista. Lo valida `Reasignar` (`03` §6.3, E-12) | D-04, definición §6 Lógica C. Nada que construir | Página de reparto |
| AM-07 | **Nadie crea a mano** Asignación, Cliente, Teléfono, Dirección, Lote, Fila, Error, Historial, Evidencia, Anulación ni Acceso: el comando "Nuevo" se oculta en sus vistas, formularios y subgrids. Se crean por la carga, la app de campo o las páginas | Supervisor y back office tienen `C` sobre varias de esas tablas porque las API corren con sus privilegios (`04`), no para usarlo a mano. Ocultar el botón no es seguridad (ver §9, O-3) | Formularios de creación limitados |
| AM-08 | **La configuración se edita en formularios nativos** (definición §6 Lógica J, Corte A) y se publica con el comando "Publicar configuracion" | Sin páginas de administración propias | Página de configuración |

## 1. Mapa del sitio

| Área | Grupo | Entrada | Tipo | La ven (por lectura) |
|---|---|---|---|---|
| Operacion | Carga | Cargar archivo | Página `CPage - DBAC - Carga de archivo`. Privilegio en el sitemap: `Create` sobre `sanic_dbac_tbl_lote` | Sup |
| | | Lotes | Tabla Lote de carga | Sup, Adm, Aud |
| | Asignaciones | Asignaciones | Tabla Asignacion | Sup, BO, Adm, Aud |
| | | Clientes | Tabla Cliente | Sup, BO, Adm, Aud |
| | Seguimiento | Historial | Tabla Historial | Sup, BO, Adm, Aud |
| | | Anulaciones | Tabla Anulacion | Sup, BO, Adm, Aud |
| Back office | Cola | Mi cola | Tabla Asignacion, vista "Mi cola" | Sup, BO |
| | | Confirmar en bloque | Página `CPage - DBAC - Revision de asignacion`, sin registro (AM-04). Privilegio: `Create` sobre `sanic_dbac_tbl_historial` | Sup, BO |
| Configuracion | Flujo | Tipos, Etapas, Acciones, Requisitos, Campos de captura | Tablas | Sup, Adm, Aud (solo Adm edita). **No BO** (ver nota) |
| | Personas | Roles funcionales, Usuarios por rol, Mapeo de identificadores | Tablas | Sup, Adm, Aud |
| | Carga | Columnas de plantilla, Columnas por tipo | Tablas | Sup, Adm, Aud |
| | Catalogos | Catalogos, Valores de catalogo | Tablas | Sup, Adm, Aud |
| | Publicado | Acciones disponibles | Tabla, solo lectura | Sup, Adm, Aud |
| Auditoria | Accesos | Accesos a evidencia | Tabla | Adm, Aud |

Etiquetas del sitemap en 3082 y 1033 (DD-09). La app arranca en "Asignaciones".

**El área Configuración no se muestra a back office** (decisión del dueño de la solución, 2026-12-17). Back office **sigue leyendo** esas tablas, porque la página de Revisión las necesita (acciones disponibles, acciones, etapas, usuarios por rol, catálogos), así que no se le pueden quitar privilegios. Se oculta en el sitemap: cada entrada del área exige el privilegio `Read` sobre `sanic_dbac_tbl_lote`, que tienen Supervisor, Administrador y Auditoría y back office no (`04`). Es un indicador indirecto: si algún día back office recibe lectura de Lote, vuelve a ver el área. Lo verifica V-28.

## 2. Vistas

Todas son vistas públicas del sistema, con texto de negocio (`01`). La primera de cada tabla es la predeterminada. Ninguna muestra columnas sensibles de más: Cliente solo con nombre y CIF, Historial sin coordenadas.

| Tabla | Vista | Filtro | Columnas | Orden |
|---|---|---|---|---|
| Asignacion | Asignaciones abiertas | `abierta = Sí` | Número, Cliente, Tipo, Etapa, Propietario, Tomada por, En etapa desde, Tarjeta (últimos 4) | En etapa desde ↑ |
| | Sin asignar | `abierta = Sí` y propietario = usuario actual | ídem | ídem |
| | Mi cola (D-18) | `abierta = Sí` y el rol de cola tiene una fila activa de Usuario por rol del usuario actual (FetchXML abajo) | Número, Tipo, Etapa, Tomada por, En etapa desde, Propietario | En etapa desde ↑ |
| | Tomadas por mí | `abierta = Sí` y Tomada por = usuario actual | como Mi cola | ídem |
| | Vencidas (D-19, RF-24) | `abierta = Sí`, con rol de cola, y `enetapadesde` con más de 4 horas (`olderthan-x-hours`) | como Mi cola | En etapa desde ↑ |
| | Cerradas | `abierta = No` | Número, Cliente, Tipo, Etapa, Propietario, Modificado | Modificado ↓ |
| Historial | Para revision (RF-25) | Estado de validación = Para revisión | Nombre, Asignación, Tipo de evento, Motivo, Detalle, Propietario, Fecha del dispositivo | Fecha del dispositivo ↑ |
| | Pendientes de evidencia | Estado = Pendiente y Evidencias declaradas > 0 | Nombre, Asignación, Propietario, Fecha de sincronización | Fecha de sincronización ↑ |
| | Todo el historial | sin filtro | Nombre, Asignación, Tipo de evento, Estado, Propietario, Fecha del dispositivo | Fecha del dispositivo ↓ |
| Lote de carga | Mis lotes | propietario = usuario actual | Número, Archivo, Estado, Filas, Cargadas, Con advertencia, Rechazadas, Creado | Creado ↓ |
| | Lotes colgados (D-23) | Estado Recibido o Procesando y Último avance con más de 15 minutos (`03` §5) | Número, Archivo, Estado, Último avance, Propietario | Último avance ↑ |
| | Todos los lotes | sin filtro | como Mis lotes más Propietario | Creado ↓ |
| Error de carga | Errores del lote (subgrid) | lote del formulario | Fila, Tipo, Tarjeta (últimos 4), CIF (últimos 4), Código, Columna, Motivo, Severidad | Fila ↑ |
| Anulacion | Anulaciones | sin filtro | Número, Historial, Motivo, Comentario, Propietario, Creado | Creado ↓ |
| Acceso a evidencia | Accesos | sin filtro | Número, Evidencia, Asignación, Accedido por, Fecha, Condición | Fecha ↓ |
| Configuración (13) | Activos · Inactivos | `activo = Sí` · `= No` | Código, Nombre y las columnas propias de `02` | Orden si la tabla lo tiene; si no, Código |
| Accion disponible | Vigentes | sin filtro | Clave, Acción, Rol, Etapa destino, Permite bloque, Versión | Clave |

**Mi cola**, FetchXML (la plataforma lo acepta en una vista aunque el diseñador no lo edite; V-26):

```xml
<fetch>
  <entity name="sanic_dbac_tbl_asignacion">
    <filter><condition attribute="sanic_abierta" operator="eq" value="1"/></filter>
    <link-entity name="sanic_dbac_tbl_rolfuncional" from="sanic_dbac_tbl_rolfuncionalid" to="sanic_rolcolaid" link-type="inner">
      <link-entity name="sanic_dbac_tbl_usuariorol" from="sanic_rolfuncionalid" to="sanic_dbac_tbl_rolfuncionalid" link-type="inner">
        <filter>
          <condition attribute="sanic_usuarioid" operator="eq-userid"/>
          <condition attribute="sanic_activo" operator="eq" value="1"/>
        </filter>
      </link-entity>
    </link-entity>
  </entity>
</fetch>
```

**Vencidas lleva el umbral escrito en la vista (4 horas).** Una vista no lee variables de entorno: si BAC cambia `sanic_dbac_ev_umbralalertahoras`, la vista se cambia en una versión nueva, y el instalador compara los dos valores en Verificar (`09` §2).

## 3. Formularios

Un formulario principal por tabla, `FRM - DBAC - <Tabla> - Main`, en 3082 y 1033. Quien no tiene `W` lo ve de solo lectura sin configuración extra.

| Tabla | Contenido |
|---|---|
| Asignacion | Cabecera: Número, Etapa, En etapa desde, Propietario. Pestaña General: Cliente, Tipo, Rol de cola, Tomada por, Tarjeta (últimos 4), Lote y Fila de origen, Deep link. Subgrid **Historial** de la asignación (vista "Todo el historial", sin "Nuevo"). Sin el JSON ni la llave de duplicados |
| Cliente | CIF, Nombre. Subgrids Teléfonos, Direcciones y Asignaciones |
| Historial | Todo lo de `02` §2.22 menos coordenadas y JSON. Subgrid Anulaciones. **Sin Evidencias**: nadie salvo el oficial las lee (`04`); se ven en la página |
| Lote de carga | Número, Archivo, Estado, Motivo de rechazo, los cuatro contadores, Último avance, Fin. Subgrid Errores del lote |
| Configuración | Columnas de `02` por tabla. Subgrids: Tipo → Etapas, Columnas por tipo y **Roles habilitados** (N:N); Etapa → Acciones; Acción → Requisitos y **Roles que la ejecutan** (N:N); Catálogo → Valores; Rol funcional → Usuarios por rol |
| Accion disponible, Anulacion, Acceso a evidencia | Solo lectura, todas las columnas menos `sanic_requisitos` |

## 4. Comandos

Modernos, con Power Fx (definición §6, BP-PP-091). Ninguno con JavaScript.

| Comando | Dónde | Visible si | Acción |
|---|---|---|---|
| Revisar | Vista y formulario de Asignación | Una fila seleccionada y `DataSourceInfo(Historiales, DataSourceInfo.CreatePermission)` | `Navigate(Self.Selected.Item, { Page: 'CPage - DBAC - Revision de asignacion' })` |
| Ver reporte | Vista y formulario de Lote | Una fila seleccionada | `Navigate(Self.Selected.Item, { Page: 'CPage - DBAC - Carga de archivo' })` |
| Publicar configuracion | Vistas de Tipo y de Acción disponible | `DataSourceInfo('Acciones disponibles', DataSourceInfo.EditPermission)` | `Environment.sanic_dbac_capi_publicarconfiguracion()`; si `errores` no está vacío, `Notify` con los códigos; si no, `Notify("Publicada la version " & version)`. La API no tiene parámetros de entrada (V-27) |
| Nuevo (ocultar) | Las tablas de AM-07 | Nunca | — |

## 5. Página "Carga de archivo"

`CPage - DBAC - Carga de archivo`. La usa el supervisor (RF-09, RF-10, RF-12). Orígenes: `Environment`, Lotes de carga. Dos modos según `Param("id")`.

**Modo nuevo** (sin `id`):

1. El PCF `CargaArchivo` muestra el selector. Al elegir, lee el archivo en memoria y expone `nombre`, `bytes` y `contenido` (base64). No guarda nada.
2. Botón **Procesar**, habilitado con `contenido` no vacío:
   ```
   Set(varEstado, "Validando archivo");
   IfError(
     Set(varArchivo, Environment.sanic_dbac_capi_procesararchivo({ nombrearchivo: Carga.nombre, contenido: Carga.contenido }));
     Set(varLote, varArchivo.loteid);
     If(IsBlank(varArchivo.codigoerror), Set(varFalla, Blank()); Set(varSigue, true), Set(varEstado, "Rechazado: " & varArchivo.codigoerror)),
     Set(varEstado, "Error: " & FirstError.Message))
   ```
3. Un **Timer** (`Duration 500`, `Start = varSigue`, sin repetir) llama `ProcesarFilas` hasta `pendientes = 0`. Power Fx no tiene bucles; el timer es el bucle:
   ```
   OnTimerEnd:
   IfError(
     Set(varFilas, If(IsBlank(varFalla),
        Environment.sanic_dbac_capi_procesarfilas({ loteid: varLote }),
        Environment.sanic_dbac_capi_procesarfilas({ loteid: varLote, filafallida: varFalla })));
     Set(varFalla, Blank());
     Set(varSigue, varFilas.pendientes > 0);
     Set(varEstado, "Quedan " & varFilas.pendientes & " filas"),
     If(StartsWith(FirstError.Message, "DBAC-GEN-001|fila=") && varFalla <> Value(Mid(FirstError.Message, 19)),
        Set(varFalla, Value(Mid(FirstError.Message, 19))); Set(varSigue, true),
        Set(varSigue, false); Set(varEstado, "Detenido: " & FirstError.Message)))
   ```
   Para reiniciar el timer en cada vuelta, `varSigue` pasa por `false` antes de volver a `true` (detalle del playbook). Si la misma fila falla dos veces seguidas, se detiene: no hay bucle infinito. Si el supervisor cierra la página a la mitad, `Conciliar` retoma el lote a los 15 minutos.
4. Al terminar muestra el lote con `LookUp('Lotes de carga', ...)`: estado y los cuatro contadores. El PCF recibe `loteid` y habilita **Descargar reporte** (AM-05).

**Modo lote** (con `id`, desde "Ver reporte"): oculta el selector y Procesar, muestra el lote y la descarga.

**Mensajes:** los códigos `DBAC-CAR-*` se muestran con su texto de `03` §7, en una tabla local de la página.

## 6. PCF `CargaArchivo`

`sanic_Sanic.Dbac.CargaArchivo` (`01`), plantilla field, solo navegador. Usa `context.webAPI` (solo lectura de Error de carga) y `<feature-usage><uses-feature name="WebAPI" required="true"/>`.

| Propiedad | Uso | Tipo | Nota |
|---|---|---|---|
| `contenido` | bound (salida) | Multiple | Base64 del archivo |
| `nombre` | bound (salida) | SingleLine.Text | |
| `bytes` | bound (salida) | Whole.None | |
| `loteid` | input | SingleLine.Text | GUID del lote; habilita la descarga |
| `modolote` | input | TwoOptions | Oculta el selector |

**Descarga:** lee `sanic_dbac_tbl_errorcarga` filtrado por lote, de a 500 con `nextLink`, ordenado por fila; escribe `fila;tipo;tarjeta_ultimos4;cif_ultimos4;codigo;columna;motivo;severidad`, con comillas RFC 4180; nombre `<número de lote>-reporte.csv`; Blob y anclaje, como S-A06. Ninguna otra columna existe en Error de carga, así que el CSV no puede llevar datos personales (RF-12).

**No hace:** no llama a ninguna Custom API, no guarda el archivo, no valida el tamaño (lo valida `ProcesarArchivo`, `CAR-001`).

## 7. Página "Revision de asignacion"

`CPage - DBAC - Revision de asignacion`. La usan back office y supervisor (RF-14, RF-21, RF-22, RF-23, RF-25). Orígenes: `Environment`, Asignaciones, Historiales, Anulaciones, Acciones disponibles, Acciones, Usuarios por rol, Etapas, Valores de catálogo, Usuarios.

Al abrir: `varYo` = el usuario actual; `colRoles` = sus filas activas de Usuario por rol (códigos e ids); `esSupervisor` = `DataSourceInfo(Anulaciones, DataSourceInfo.CreatePermission)`.

### 7.1 Modo asignación (con `id`)

| Zona | Contenido |
|---|---|
| Cabecera | Número, Cliente (nombre), Tipo, Etapa, **tiempo en la etapa** (`Now() - enetapadesde`, RF-22), Tomada por, Tarjeta (últimos 4), Propietario |
| Historial | Galería ordenada por fecha del dispositivo: tipo de evento, acción, autor, estado de validación, motivo, comentario, fechas, anulado sí/no |
| Evidencia | Al elegir un evento con evidencias declaradas, botón **Ver evidencia**: llama `ObtenerEvidencia` por índice (`ForAll(Sequence(total), ...)`, ver C-1 en §9) y muestra cada foto en un control Image (`"data:image/jpeg;base64," & imagen`) y cada dato sensible como texto. **Sin botón de descarga** (RF-22); cada lectura deja su Acceso. Si la API responde `SEG-002`, muestra "No tiene acceso a esta evidencia" |
| Acciones | Desplegable de "Acción disponible" con `tipocodigo` y `etapacodigo` de la asignación (filtro delegable) y `rolcodigo` en `colRoles` (en memoria: son decenas de filas). La página **solo ofrece acciones ejecutables desde back office**: las que no piden fotos ni campos sensibles, porque back office no crea Evidencia (`04`). Las demás aparecen deshabilitadas con "Se registra desde la app de campo" |
| Requisitos | Del JSON `sanic_requisitos` (`ParseJSON`): comentario, y campos no sensibles con su validación (largo, mínimo, máximo, patrón con `IsMatch`, desplegable para catálogo). Si la acción tiene `borraevidencia = Sí` (leída de Acción), pide **Deep link**, obligatorio y con formato URL (RF-23) |
| Tomar · Liberar | Visibles si el rol de cola de la asignación está en `colRoles`. Crean el evento Tomada o Liberada (opcionales, §6 Lógica H) |
| Supervisor | Visibles con `esSupervisor`: **Corregir etapa** (etapas activas del tipo, comentario obligatorio) y **Anular** el evento elegido (motivo del catálogo `MOTIVO_ANULACION`, comentario obligatorio) |

**El evento que crea la página** (acción, Tomada, Liberada, Etapa corregida), con `Patch(Historiales, Defaults(Historiales), {...})`:

| Columna | Valor |
|---|---|
| Asignación | la de la página |
| Tipo de evento | Acción · Tomada · Liberada · Etapa corregida |
| Código de la acción | el de la Acción disponible elegida (solo Acción) |
| Etapa de origen declarada | `etapacodigo` de la asignación **releída justo antes** del Patch |
| Etapa corregida | la elegida (solo Etapa corregida) |
| Secuencia | la mayor del usuario en esa asignación + 1: `First(SortByColumns(Filter(Historiales, Asignacion.<id> = <id> && Propietario.<id> = varYo.<id>), "sanic_secuencia", SortOrder.Descending)).secuencia + 1` (1 si no hay) |
| Evidencias declaradas | 0 |
| Fecha del dispositivo | `Now()` |
| Comentario, Datos (JSON de los campos no sensibles), Deep link | los capturados |
| Versión de configuración | la de la Acción disponible |

El id lo pone la plataforma: en línea no hay reintento de sincronización que proteger. Después del Patch, la página dice **"Registrado. La etapa se actualiza en unos minutos"**: el efecto lo aplica `Conciliar` (§6 Lógica E). La **Anulación** es `Patch(Anulaciones, ...)` con historial, motivo y comentario.

### 7.2 Modo bloque (sin `id`, AM-04)

1. El usuario elige **Tipo**, después **Etapa** (las que tienen rol de cola en `colRoles`) y después **Acción**, solo entre las que tienen "permite bloque" (D-31).
2. La galería lista las asignaciones abiertas de esa etapa con ese rol de cola (`Filter` delegable por etapa y rol de cola), con casilla y "Seleccionar todas".
3. Comentario (único requisito de una acción en bloque, D-31).
4. **Confirmar** crea un evento por asignación seleccionada con `ForAll` e `IfError`, y al final informa cuántas se registraron y cuáles fallaron, con su código.

## 8. Gestos por transición

| Transición | Quién | Gesto |
|---|---|---|
| Cargar archivo | Sup | Operación › Cargar archivo › elegir › Procesar |
| Ver o bajar el reporte de un lote | Sup | Lotes › fila › Ver reporte › Descargar reporte |
| Asignar o reasignar (una o varias) | Sup | Asignaciones › seleccionar › **Asignar** nativo |
| Acción de back office, en este orden (flujo de ejemplo, 2026-12-17): **Activar tarjeta** o **Devolver al oficial** por requisitos no cumplidos (fotos u otros), indicando en el comentario cuáles (rol Activación, etapa Entregada); después **Documentos cargados** con deep link (rol Documentación, etapa Activada) | BO | Mi cola › fila › Revisar › acción › requisitos › Registrar |
| Tomar · Liberar | BO | Mi cola › Revisar › Tomar · Liberar |
| Confirmar recepción en bloque (RF-21) | BO receptor | Back office › Confirmar en bloque › tipo, etapa, acción › casillas › comentario › Confirmar |
| Resolver un evento en revisión (RF-25) | Sup | Historial › Para revision › Asignación › Revisar › Corregir etapa |
| Anular un evento (RF-14) | Sup | Asignación › Revisar › evento › Anular |
| Ver la evidencia (RF-22, RNF-07) | Sup, BO (con el rol de cola de la asignación, E-17), Adm | Revisar › evento › Ver evidencia |
| Publicar la configuración | Adm | Configuración › Tipos › Publicar configuracion |
| Ver vencidas (RF-24) | BO, Sup | Asignaciones › vista Vencidas, o el enlace del aviso de Teams |

## 9. Cambios y observaciones sobre documentos aprobados

Salieron al diseñar las páginas. **Aprobados el 2026-12-13 con la recomendación de cada fila; aplicados en `03` §1, §4, §6.1 y §6.2.**

| # | Documento | Problema | Propuesta |
|---|---|---|---|
| C-1 | `03` §4 `ObtenerEvidencia` | Recibe `evidenciaid`, pero **nadie salvo el oficial puede leer Evidencia** (`04`): la página no tiene de dónde sacar los ids | Entrada `historialid` + `indice` (desde 0) en lugar de `evidenciaid`; salida nueva `total`. Devuelve la evidencia en esa posición (orden: código de requisito, creado) con el mismo orden de autorización, que ya mira el historial y la asignación. Un Acceso por evidencia leída. No suma API (D-25). Toca `08` (la clase de la API) |
| C-2 | `03` §6.1 `ValidarHistorial` | "Si el propietario de la asignación ya no es el autor → Cruce". La asignación es del oficial, así que **toda acción de back office, Tomada, Liberada y Etapa corregida saldría Cruce** | La marca de Cruce aplica solo a eventos tipo Acción cuya acción es de una etapa en modo Campo |
| C-3 | `03` §6.1 | Una acción con `borraevidencia = Sí` sin deep link borraría las fotos sin dejar dónde quedaron (RNF-16) | `ValidarHistorial` la marca Para revisión, Campo faltante, con detalle "deep link". La página ya lo exige; el servidor manda (RNF-02) |
| O-3 | `04` y `03` §6.2 | Supervisor y back office tienen `C` sobre Asignación e Historial para que las API corran con sus privilegios. Por Web API, el supervisor podría crear una Asignación con cualquier etapa: la protección cubre el Update, no el Create. Ocultar "Nuevo" (AM-07) no lo impide | **Aceptarlo como riesgo declarado** (un solo supervisor, auditoría activa en Asignación) o sumar un noveno paso (Create de Asignación solo desde `ProcesarFilas`), que cambia D-25. Recomiendo aceptarlo |
| O-4 | `03` §1 | El gate de `ProcesarArchivo` dice "Supervisor, Administrador y Sistema"; desde E-11 el Administrador ya no tiene `Create` sobre Lote | Corrección editorial: "Supervisor y Sistema" |

## 10. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-25 | El camino Power Fx devuelve una imagen de ~1 MB en base64 (S-A06 solo midió respuestas de 2 KB) | Repetir S-A06 con `bytesrespuesta` de 1.048.576 en la página del spike |
| V-26 | La vista "Mi cola" con `link-entity` y `eq-userid` se guarda y filtra bien | Al construir la vista, con un usuario de back office |
| V-27 | Un comando Power Fx ejecuta `PublicarConfiguracion` (acción sin parámetros de entrada). Respaldo: comando JavaScript que llame a la API, justificado por escrito (BP-PP-091) | Al construir el comando |
| V-28 | El privilegio en las entradas del sitemap oculta las páginas a quien no lo tiene | Al construir la app |
| V-29 | Accessibility checker sobre las dos páginas (BP-PP-100) | Al construirlas |
| — | Mockup HTML de la app (BP-PP-102): `mockups/07-gestion.html`, con selector de rol | Revisión del dueño de la solución |
