# 02. Diccionario de datos

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-09**

Convenciones en `01-convenciones.md`. Las excepciones a la definición (`00`, E-01 a E-07) mandan sobre `definicion.md` §6. Contratos de las APIs en `03`, privilegios en `04`, perfil sin conexión en `05`.

## Cómo se lee

| Símbolo | Significado |
|---|---|
| `T(n)` · `M(n)` | Texto de una línea de n caracteres · texto multilínea de n caracteres |
| `E (a a b)` | Entero con mínimo a y máximo b |
| `D (p; a a b)` | Decimal con p decimales, mínimo a y máximo b |
| `B` | Sí/No: `Si`/`No` en 3082 y `Yes`/`No` en 1033. El valor por defecto va en la nota |
| `F` | Fecha y hora, **Usuario local** (BP-PP-191) |
| `C` · `L` | Choice global (§1) · lookup a la tabla indicada (nace con su relación, §3) |
| `IMG` | Columna Image |
| **Req** | `S` = `ApplicationRequired`; `-` = opcional en la plataforma (la obligatoriedad la exige quien escribe) |
| **Aud** | `S` = columna auditada; `-` = no auditada (DD-07) |
| **Escribe** | Quién escribe la columna. `app` canvas de campo; `adm` Administrador funcional desde la model-driven; `PAR` `ProcesarArchivo`; `PFI` `ProcesarFilas`; `PUB` `PublicarConfiguracion`; `CON` `Conciliar`; `OBE` `ObtenerEvidencia`; `VAL` plugin de validación de Historial (Pre); `ASG` plugin de Assign (Corte B); `pag` página "Revisión de asignación"; `auto` autonumérico; `TI` dato de entorno que carga TI |

**Columnas de plataforma que no figuran:** `createdon`, `createdby`, `modifiedon`, `modifiedby`, `owninguser`, `owningteam`, `owningbusinessunit`, `versionnumber`, `statecode`, `statuscode`, etc. `ownerid` tampoco figura fila por fila: el propietario de cada tabla está en §2 Resumen.

Todas las tablas son **de propiedad de usuario** (D-26), **sin notas ni actividades**, sin seguridad por columna (§6 Seguridad).

## 0. Decisiones de este documento

| ID | Decisión | Motivo |
|---|---|---|
| DD-01 | **Primaria de la configuración = el código.** En las tablas de configuración, `sanic_nombre` es el **código** (`ENTREGA_TARJETA`, `ENTREGADA`, `FOTO_FRENTE`) y es la clave de negocio, parte de una clave alternativa. El texto que ve la gente va en `sanic_etiqueta`. Los códigos no se validan ni se normalizan al guardar, porque no hay plugin sobre la configuración (D-25 fija 8 pasos). La unicidad la da la clave alternativa. El único código que se compara con algo externo es el del tipo en el archivo de carga, y `PFI` lo compara recortado y sin distinguir mayúsculas. **Excepción EX-01 a BP-PP-192, aprobada el 2026-12-09 (`01` §0)** | Las copias de los códigos en las tablas operativas y en "Acción disponible" salen siempre de la misma fila, así que coinciden aunque el formato no se valide. Agregar un plugin por tabla de configuración suma pasos que la definición no tiene |
| DD-02 | **Primaria de lo operativo.** Cliente: el CIF (clave de negocio, lo valida `PFI`, único escritor). Teléfono y Dirección: el valor normalizado (lo escribe `PFI`). Asignación, Evidencia, Anulación, Acceso a evidencia, Incidencia, Lote y Error de carga: **autonuméricas**. Historial y Fila de carga: **calculadas** por quien las crea (`VAL` y `PAR`) | BP-PP-192. Evidencia e Incidencia nacen en el teléfono sin conexión: el autonumérico se asigna al sincronizar |
| DD-03 | **El estado nativo no se usa.** Lo que se desactiva lleva `sanic_activo`; los estados de negocio son choices propios. Nadie escribe `statecode` | Un solo mecanismo de estado; la configuración inactiva se excluye al publicar |
| DD-04 | **Códigos de texto en el dispositivo (D-10).** Asignación, Historial y "Acción disponible" llevan copias de texto de los códigos (`sanic_tipocodigo`, `sanic_etapacodigo`, `sanic_rolcolacodigo`, `sanic_accioncodigo`). El teléfono filtra por ellas; el servidor usa los lookups | Bajar las tablas de configuración rompe el tope del perfil (D-02) |
| DD-05 | **Lookups sin reglas de "filas relacionadas".** Las tablas del perfil tienen lookups entre sí y hacia tablas que no están en el perfil (configuración, `systemuser`). Ninguno se usa como regla de descarga: todo se baja por propietario. Así el perfil sigue en 1 de 15 relaciones (spike C-01) | Falta verificar en el teléfono que un lookup a una tabla fuera del perfil no rompe la sincronización: va en S-I2b |
| DD-06 | **Relación Asignación → Historial referencial, sin cascada.** Si fuera parental, un Assign de la asignación cambiaría el propietario de los eventos del oficial anterior y rompería el orden por oficial y secuencia (§6 Lógica F) | Historial es inmutable y conserva a su autor como propietario |
| DD-07 | **Auditoría (RNF-09).** Activa en las 13 tablas de configuración, "Acción disponible", Asignación, Historial, Evidencia y Anulación. **No se auditan:** coordenadas, comentario y JSON de Historial; imagen y valor de Evidencia; Secreto de sistema completo; Fila de carga (datos sensibles en staging, vida corta); Acceso a evidencia (ya es un registro de acceso); Incidencia. En Cliente, Teléfono y Dirección solo se auditan `sanic_valido` y el propietario | Definición §6 Seguridad, Auditoría |
| DD-08 | **Anular no mueve la etapa.** Una Anulación marca un evento como anulado para reportes y trazabilidad. Si el evento anulado ya movió la etapa, el supervisor la corrige con "Etapa corregida". `CON` ignora para efectos los eventos todavía Pendientes que tengan anulación | La definición no dice qué hace la anulación con la etapa. Así hay una sola vía para mover la etapa a mano |
| DD-09 | **Idiomas.** Toda tabla, columna, choice y opción trae su nombre en 3082 y en 1033, todo ASCII (BP-PP-197) | `01` §0 |
| DD-10 | **Número de tarjeta.** Solo se guardan los últimos 4 dígitos (`sanic_tarjetaultimos4`) y la llave de duplicados (HMAC, 64 hex) con su versión de secreto. El número completo no existe en ninguna columna (RNF-06, D-14) | |
| DD-11 | **Evidencia: una columna Image primaria**, `sanic_imagen`, con imagen completa y máximo de **1024 KB**. El spike midió 530 a 622 KB por foto | Una Image primaria nace con `CanStoreFullImage = true` (spike C-01) |

## 1. Choices globales

Valor = `15946` + correlativo de 4 dígitos. Nombre visible `CH - DBAC - <Nombre>`; nombre lógico `sanic_dbac_ch_<nombre>`. Ningún literal en el código (BP-PP-193).

### 1.1 `sanic_dbac_ch_modoatencion` · Modo de atencion · Service Mode

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Campo | Field | La atiende un oficial desde la app de campo |
| 159460002 | Back office | Back Office | La atiende el rol de cola desde la model-driven |
| 159460003 | Proceso automatico | Automatic Process | `PUB` lo rechaza en la fase 1 (§6 Lógica A) |

### 1.2 `sanic_dbac_ch_desenlace` · Desenlace · Outcome

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Exitoso | Successful | Ej.: entregada y activada |
| 159460002 | No exitoso | Unsuccessful | Ej.: devuelta y recibida |
| 159460003 | Anulado | Voided | La asignación se cerró sin gestión |

### 1.3 `sanic_dbac_ch_canal` · Canal · Channel

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Presencial | In Person | Pide la dirección visitada |
| 159460002 | Telefonica | Phone | Pide el teléfono marcado |
| 159460003 | Back office | Back Office | Sin dirección ni teléfono |

### 1.4 `sanic_dbac_ch_tiporequisito` · Tipo de requisito · Requirement Type

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Campo | Field | Un campo de captura. Si el campo es sensible, va a Evidencia; si no, al JSON del Historial |
| 159460002 | Foto | Photo | Fotos con Camera, con mínimo |
| 159460003 | Comentario | Comment | Comentario obligatorio |

Archivos que no sean fotos de cámara están fuera de alcance (definición §3).

### 1.5 `sanic_dbac_ch_tipodato` · Tipo de dato · Data Type

| Valor | es | en |
|---|---|---|
| 159460001 | Texto | Text |
| 159460002 | Entero | Whole Number |
| 159460003 | Decimal | Decimal |
| 159460004 | Fecha | Date |
| 159460005 | Si o no | Yes or No |
| 159460006 | Valor de catalogo | Catalog Value |

### 1.6 `sanic_dbac_ch_destinocolumna` · Destino de columna · Column Target

Qué hace `PFI` con cada columna del archivo.

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Tipo | Type | Código del tipo de asignación |
| 159460002 | CIF | CIF | 12 caracteres |
| 159460003 | Nombre del cliente | Customer Name | |
| 159460004 | Telefono | Phone | Puede haber varias columnas con este destino |
| 159460005 | Direccion | Address | Puede haber varias |
| 159460006 | Numero de tarjeta | Card Number | Se enmascara en memoria (D-14) |
| 159460007 | Usuario asignado | Assigned User | Se resuelve con el mapeo (RF-11) |
| 159460008 | Dato del tipo | Type Data | Va al JSON de la asignación (D-16) |

### 1.7 `sanic_dbac_ch_tipoevento` · Tipo de evento · Event Type

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Accion | Action | Acción configurada, de campo o de back office |
| 159460002 | Asignada | Assigned | Plugin de Assign (Corte B) |
| 159460003 | Reasignada | Reassigned | Plugin de Assign (Corte B) |
| 159460004 | Etapa corregida | Stage Corrected | Supervisor, con comentario obligatorio |
| 159460005 | Tomada | Taken | Back office toma la asignación (opcional) |
| 159460006 | Liberada | Released | Back office la libera (opcional) |

### 1.8 `sanic_dbac_ch_estadovalidacion` · Estado de validacion · Validation Status

| Valor | es | en |
|---|---|---|
| 159460001 | Pendiente | Pending |
| 159460002 | Validado | Validated |
| 159460003 | Para revision | For Review |
| 159460004 | Cruce | Crossing |
| 159460005 | Resuelto | Resolved |

### 1.9 `sanic_dbac_ch_motivorevision` · Motivo de revision · Review Reason

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Campo faltante | Missing Field | |
| 159460002 | Foto faltante | Missing Photo | Venció el plazo de evidencias (D-29) |
| 159460003 | Accion fuera de etapa | Action Out of Stage | La etapa de origen declarada no coincide con la del servidor |
| 159460004 | Accion fuera de rol | Action Out of Role | |
| 159460005 | Accion no vigente | Action Not Current | La acción ya no existe en la configuración vigente (D-02) |
| 159460006 | Depende de un evento en revision | Depends on Event Under Review | §6 Lógica F |
| 159460007 | Cruce por reasignacion | Reassignment Crossing | La asignación ya no es del oficial (D-09) |

### 1.10 `sanic_dbac_ch_tipoevidencia` · Tipo de evidencia · Evidence Type

| Valor | es | en |
|---|---|---|
| 159460001 | Foto | Photo |
| 159460002 | Dato sensible | Sensitive Data |

### 1.11 `sanic_dbac_ch_estadoevidencia` · Estado de evidencia · Evidence Status

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Pendiente | Pending | Recién creada; la imagen puede no haber llegado |
| 159460002 | Conciliada | Reconciled | Huella calculada |
| 159460003 | Borrada | Cleared | Imagen y valor vaciados; quedan fila y huella (D-20) |

### 1.12 `sanic_dbac_ch_estadolote` · Estado de lote · Batch Status

| Valor | es | en | Nota |
|---|---|---|---|
| 159460001 | Recibido | Received | Filas en staging |
| 159460002 | Procesando | Processing | |
| 159460003 | Procesado | Processed | |
| 159460004 | Rechazado | Rejected | Archivo entero rechazado (columna obligatoria faltante o demasiadas filas) |

### 1.13 `sanic_dbac_ch_resultadofila` · Resultado de fila · Row Result

| Valor | es | en |
|---|---|---|
| 159460001 | Pendiente | Pending |
| 159460002 | Cargada | Loaded |
| 159460003 | Cargada con advertencia | Loaded with Warning |
| 159460004 | Rechazada | Rejected |

### 1.14 `sanic_dbac_ch_severidad` · Severidad · Severity

| Valor | es | en |
|---|---|---|
| 159460001 | Error | Error |
| 159460002 | Advertencia | Warning |

### 1.15 `sanic_dbac_ch_accionanteerror` · Accion ante error · On Error Action (Corte B)

| Valor | es | en |
|---|---|---|
| 159460001 | Reintentar | Retry |
| 159460002 | Enviar a revision | Send to Review |

### 1.16 `sanic_dbac_ch_condicionacceso` · Condicion de acceso · Access Condition

Las cuatro condiciones de `ObtenerEvidencia` (§6 Seguridad).

| Valor | es | en |
|---|---|---|
| 159460001 | Capturo la evidencia | Captured the Evidence |
| 159460002 | Supervisor de la unidad | Unit Supervisor |
| 159460003 | Administrador funcional | Functional Administrator |
| 159460004 | Rol de cola | Queue Role |

## 2. Tablas

### Resumen

| # | Tabla | Visible (es · en) | Propietario | Primaria | Aud | Perfil | Corte |
|---|---|---|---|---|---|---|---|
| 2.1 | `sanic_dbac_tbl_tipo` | Tipo de asignacion · Assignment Type | Administrador | código | S | - | A |
| 2.2 | `sanic_dbac_tbl_rolfuncional` | Rol funcional · Functional Role | Administrador | código | S | - | A |
| 2.3 | `sanic_dbac_tbl_etapa` | Etapa · Stage | Administrador | código | S | - | A |
| 2.4 | `sanic_dbac_tbl_accion` | Accion · Action | Administrador | código | S | - | A |
| 2.5 | `sanic_dbac_tbl_campocaptura` | Campo de captura · Capture Field | Administrador | código | S | - | A |
| 2.6 | `sanic_dbac_tbl_requisito` | Requisito de accion · Action Requirement | Administrador | código | S | - | A |
| 2.7 | `sanic_dbac_tbl_procesoautomatico` | Proceso automatico · Automatic Process | Administrador | código | S | - | B |
| 2.8 | `sanic_dbac_tbl_columnaplantilla` | Columna de plantilla · Template Column | Administrador | código | S | - | A |
| 2.9 | `sanic_dbac_tbl_columnatipo` | Columna por tipo · Type Column | Administrador | autonumérica | S | - | A |
| 2.10 | `sanic_dbac_tbl_usuariorol` | Usuario por rol · User Role | Administrador | autonumérica | S | del usuario | A |
| 2.11 | `sanic_dbac_tbl_mapeoidentificador` | Mapeo de identificador · Identifier Mapping | Administrador | identificador | S | - | A |
| 2.12 | `sanic_dbac_tbl_catalogo` | Catalogo · Catalog | Administrador | código | S | - | A |
| 2.13 | `sanic_dbac_tbl_valorcatalogo` | Valor de catalogo · Catalog Value | Administrador | código | S | - | A |
| 2.14 | `sanic_dbac_tbl_acciondisponible` | Accion disponible · Available Action | Administrador (E-02) | calculada (`PUB`) | S | todas las filas | A |
| 2.15 | `sanic_dbac_tbl_cliente` | Cliente · Customer | oficial o supervisor | CIF | parcial | por propietario | A |
| 2.16 | `sanic_dbac_tbl_telefono` | Telefono · Phone | hereda de Cliente | número normalizado | parcial | por propietario | A |
| 2.17 | `sanic_dbac_tbl_direccion` | Direccion · Address | hereda de Cliente | dirección normalizada | parcial | por propietario | A |
| 2.18 | `sanic_dbac_tbl_lote` | Lote de carga · Upload Batch | supervisor | autonumérica `LOT-` | - | - | A |
| 2.19 | `sanic_dbac_tbl_filacarga` | Fila de carga · Upload Row | hereda de Lote | calculada (`PAR`) | - | - | A |
| 2.20 | `sanic_dbac_tbl_errorcarga` | Error de carga · Upload Error | hereda de Lote | autonumérica `ERR-` | - | - | A |
| 2.21 | `sanic_dbac_tbl_asignacion` | Asignacion · Assignment | oficial o supervisor | autonumérica `ASG-` | S | abiertas, por propietario | A |
| 2.22 | `sanic_dbac_tbl_historial` | Historial · History | autor | calculada (`VAL`) | parcial | por propietario, 14 días | A |
| 2.23 | `sanic_dbac_tbl_evidencia` | Evidencia · Evidence | hereda de Historial | autonumérica `EVI-` | parcial | solo subida | A |
| 2.24 | `sanic_dbac_tbl_anulacion` | Anulacion · Void | supervisor | autonumérica `ANU-` | S | - | A |
| 2.25 | `sanic_dbac_tbl_accesoevidencia` | Acceso a evidencia · Evidence Access | cuenta de servicio | autonumérica `ACC-` | - | - | A |
| 2.26 | `sanic_dbac_tbl_incidencia` | Incidencia de sincronizacion · Sync Incident | oficial | autonumérica `INC-` | - | por propietario, 7 días | B |
| 2.27 | `sanic_dbac_tbl_secreto` | Secreto de sistema · System Secret | cuenta de servicio | versión | - | - | A |

Autonuméricos: `<PREFIJO>-{SEQNUM:8}`. Los 13 primeros son la configuración, el 14 la aplanada y del 15 al 27 la operación (E-03).

### 2.1 Tipo de asignacion

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | Primaria (DD-01). Es el código que trae el archivo |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | "Entrega de tarjeta" |
| `sanic_descripcion` | Descripcion · Description | M(2000) | - | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_tipo_nombre` (`sanic_nombre`). N:N con Rol funcional: los roles habilitados para el tipo (RF-01).

### 2.2 Rol funcional

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | `OFICIAL`, `ACTIVACION`, `RECEPTOR`… |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | |
| `sanic_descripcion` | Descripcion · Description | M(2000) | - | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_rolfuncional_nombre`. Es configuración, no seguridad (§6 Seguridad, dos planos).

### 2.3 Etapa

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | Único dentro del tipo |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | Lo que ve el oficial |
| `sanic_tipoid` | Tipo · Type | L Tipo | S | S | adm | |
| `sanic_orden` | Orden · Order | E (1 a 999) | S | S | adm | |
| `sanic_esinicial` | Es inicial · Is Initial | B | S | S | adm | Defecto No. Una por tipo (validación 1 de `PUB`) |
| `sanic_esfinal` | Es final · Is Final | B | S | S | adm | Defecto No. Cierra la asignación |
| `sanic_desenlace` | Desenlace · Outcome | C 1.2 | - | S | adm | Solo en finales |
| `sanic_modoatencion` | Modo de atencion · Service Mode | C 1.1 | S | S | adm | |
| `sanic_rolcolaid` | Rol de cola · Queue Role | L Rol funcional | - | S | adm | Obligatorio si el modo es Back office (E-01) |
| `sanic_procesoautomaticoid` | Proceso automatico · Automatic Process | L Proceso automatico | - | S | adm | Corte B |
| `sanic_accionanteerror` | Accion ante error · On Error Action | C 1.15 | - | S | adm | Corte B |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_etapa_tipoid_nombre`.

### 2.4 Accion

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | Único dentro de la etapa |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | "Entregar", "Activar tarjeta" |
| `sanic_etapaid` | Etapa · Stage | L Etapa | S | S | adm | Etapa en la que se ofrece |
| `sanic_etapadestinoid` | Etapa destino · Target Stage | L Etapa | S | S | adm | Del mismo tipo |
| `sanic_canal` | Canal · Channel | C 1.3 | S | S | adm | |
| `sanic_orden` | Orden · Order | E (1 a 999) | S | S | adm | |
| `sanic_invalidatelefono` | Invalida telefono · Invalidates Phone | B | S | S | adm | Defecto No (RF-26) |
| `sanic_invalidadireccion` | Invalida direccion · Invalidates Address | B | S | S | adm | Defecto No (RF-26) |
| `sanic_borraevidencia` | Borra evidencia · Clears Evidence | B | S | S | adm | Defecto No (D-20) |
| `sanic_permitebloque` | Permite bloque · Allows Bulk | B | S | S | adm | Defecto No. Solo si la acción pide nada más que comentario (D-31) |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_accion_etapaid_nombre`. N:N con Rol funcional: los roles que pueden ejecutarla (RF-03).

### 2.5 Campo de captura

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | `NUMERO_ID`, `NOMBRE_RECEPTOR` |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | |
| `sanic_tipodato` | Tipo de dato · Data Type | C 1.5 | S | S | adm | |
| `sanic_sensible` | Sensible · Sensitive | B | S | S | adm | Defecto No. Si es Sí, el valor va a Evidencia (Dato sensible) y no al JSON del Historial |
| `sanic_largomaximo` | Largo maximo · Max Length | E (1 a 200) | - | S | adm | Texto |
| `sanic_minimo` | Minimo · Minimum | D (4; ±10^9) | - | S | adm | Números |
| `sanic_maximo` | Maximo · Maximum | D (4; ±10^9) | - | S | adm | Números |
| `sanic_patron` | Patron · Pattern | T(200) | - | S | adm | Expresión regular que la app aplica con `IsMatch` |
| `sanic_catalogoid` | Catalogo · Catalog | L Catalogo | - | S | adm | Obligatorio si el tipo es Valor de catálogo |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_campocaptura_nombre`.

### 2.6 Requisito de accion

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | `FOTO_FRENTE`, `FOTO_REVERSO` (I1b exige las dos caras) |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | Lo que ve el oficial; en fotos sirve de guía de encuadre |
| `sanic_accionid` | Accion · Action | L Accion | S | S | adm | |
| `sanic_tiporequisito` | Tipo · Type | C 1.4 | S | S | adm | |
| `sanic_campocapturaid` | Campo · Field | L Campo de captura | - | S | adm | Obligatorio si el tipo es Campo |
| `sanic_obligatorio` | Obligatorio · Required | B | S | S | adm | Defecto Sí |
| `sanic_minimo` | Minimo de fotos · Min Photos | E (0 a 20) | - | S | adm | Solo Foto. Sin máximo (RF-18) |
| `sanic_orden` | Orden · Order | E (1 a 999) | S | S | adm | |
| `sanic_condicioncampoid` | Condicion: campo · Condition Field | L Campo de captura | - | S | adm | Condición simple: el requisito aplica si este campo… |
| `sanic_condicionvalor` | Condicion: valor · Condition Value | T(100) | - | S | adm | …es igual a este valor (§6 Datos) |

Clave: `sanic_dbac_key_requisito_accionid_nombre`.

### 2.7 Proceso automatico (Corte B)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | TI | Solo TI (RF-08) |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | TI | |
| `sanic_descripcion` | Descripcion · Description | M(2000) | - | S | TI | |
| `sanic_activo` | Activo · Active | B | S | S | TI | Defecto Sí |

Clave: `sanic_dbac_key_procesoautomatico_nombre`. Sin ejecución en la fase 1 (D-01).

### 2.8 Columna de plantilla

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | |
| `sanic_encabezado` | Encabezado · Header | T(100) | S | S | adm | Texto exacto del encabezado; `PAR` compara recortado y sin distinguir mayúsculas |
| `sanic_destino` | Destino · Target | C 1.6 | S | S | adm | |
| `sanic_tipodato` | Tipo de dato · Data Type | C 1.5 | S | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Claves: `sanic_dbac_key_columnaplantilla_nombre` y `sanic_dbac_key_columnaplantilla_encabezado`.

### 2.9 Columna por tipo

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | S | auto | `COL-{SEQNUM:8}` |
| `sanic_tipoid` | Tipo · Type | L Tipo | S | S | adm | |
| `sanic_columnaplantillaid` | Columna · Column | L Columna de plantilla | S | S | adm | |
| `sanic_obligatoria` | Obligatoria · Required | B | S | S | adm | Defecto No |
| `sanic_enllave` | Forma la llave · In Duplicate Key | B | S | S | adm | Defecto No. Tarjeta, tipo y cliente en Entrega de tarjeta |

Clave: `sanic_dbac_key_columnatipo_tipoid_columnaplantillaid`.

### 2.10 Usuario por rol

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | S | auto | `URO-{SEQNUM:8}` |
| `sanic_rolfuncionalid` | Rol funcional · Functional Role | L Rol funcional | S | S | adm | |
| `sanic_rolcodigo` | Codigo del rol · Role Code | T(40) | S | S | adm | Copia del código para el teléfono (DD-04). `PUB` rechaza publicar si no coincide con el del rol (`PUB-009`) |
| `sanic_usuarioid` | Usuario · User | L systemuser | S | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_usuariorol_rolfuncionalid_usuarioid`.

### 2.11 Mapeo de identificador

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Identificador · Identifier | T(100) | S | S | adm | El valor que trae el archivo. Un correo no necesita fila: `PFI` lo resuelve directo contra `systemuser` |
| `sanic_usuarioid` | Usuario · User | L systemuser | S | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_mapeoidentificador_nombre`.

### 2.12 Catalogo

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | `TIPO_ID`, `MOTIVO_ANULACION`, `CATEGORIA_RESULTADO` |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_catalogo_nombre`.

### 2.13 Valor de catalogo

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Codigo · Code | T(40) | S | S | adm | |
| `sanic_etiqueta` | Nombre · Name | T(100) | S | S | adm | |
| `sanic_catalogoid` | Catalogo · Catalog | L Catalogo | S | S | adm | |
| `sanic_orden` | Orden · Order | E (1 a 999) | S | S | adm | |
| `sanic_activo` | Activo · Active | B | S | S | adm | Defecto Sí |

Clave: `sanic_dbac_key_valorcatalogo_catalogoid_nombre`.

### 2.14 Accion disponible

Una fila por tipo, etapa, acción y rol, con una sola versión vigente (D-02). La reemplaza `PUB` completa.

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Clave · Key | T(170) | S | S | PUB | `TIPO/ETAPA/ACCION/ROL` |
| `sanic_tipocodigo` | Codigo del tipo · Type Code | T(40) | S | S | PUB | |
| `sanic_etapacodigo` | Codigo de la etapa · Stage Code | T(40) | S | S | PUB | |
| `sanic_accioncodigo` | Codigo de la accion · Action Code | T(40) | S | S | PUB | |
| `sanic_accionetiqueta` | Accion · Action | T(100) | S | S | PUB | |
| `sanic_rolcodigo` | Codigo del rol · Role Code | T(40) | S | S | PUB | |
| `sanic_destinocodigo` | Codigo de la etapa destino · Target Stage Code | T(40) | S | S | PUB | |
| `sanic_destinoetiqueta` | Etapa destino · Target Stage | T(100) | S | S | PUB | Para mostrar el estado efectivo |
| `sanic_destinoesfinal` | Destino final · Target Is Final | B | S | S | PUB | Si es Sí, la app saca la asignación de las abiertas |
| `sanic_canal` | Canal · Channel | C 1.3 | S | S | PUB | |
| `sanic_permitebloque` | Permite bloque · Allows Bulk | B | S | S | PUB | |
| `sanic_orden` | Orden · Order | E (1 a 999) | S | S | PUB | |
| `sanic_requisitos` | Requisitos (JSON) · Requirements (JSON) | M(20000) | S | - | PUB | Requisitos con campos, validaciones, fotos con mínimo, condiciones y valores de catálogo serializados. El esquema va en `03` |
| `sanic_version` | Version · Version | E (1 a 2^31) | S | S | PUB | La misma en todas las filas vigentes |

Clave: `sanic_dbac_key_acciondisponible_nombre`. Las marcas que solo usa el servidor (invalida, borra) no se copian: `CON` las lee de Acción.

### 2.15 Cliente (Sensible)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | CIF · CIF | T(12) | S | - | PFI | Primaria, clave de negocio, 12 caracteres validados por `PFI` |
| `sanic_nombrecliente` | Nombre del cliente · Customer Name | T(200) | S | - | PFI | |

Clave: `sanic_dbac_key_cliente_nombre`. El propietario lo cambia `PFI` al crear y `ASG` al reasignar (cascada a Teléfono y Dirección).

### 2.16 Telefono (Sensible)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | - | PFI | Solo dígitos y `+` |
| `sanic_clienteid` | Cliente · Customer | L Cliente | S | - | PFI | Parental |
| `sanic_valido` | Valido · Valid | B | S | S | CON | Defecto Sí. `PFI` no lo reactiva (RF-26) |
| `sanic_fechainvalido` | Fecha de invalidacion · Invalidated On | F | - | S | CON | |

Clave: `sanic_dbac_key_telefono_clienteid_nombre`.

### 2.17 Direccion (Sensible)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Direccion · Address | T(400) | S | - | PFI | Normalizada: recortada, espacios colapsados |
| `sanic_huella` | Huella · Fingerprint | T(64) | S | - | PFI | SHA-256 en hex de la dirección normalizada en minúscula. Va en la clave en lugar del texto, para no pasar los 900 bytes (A-32) |
| `sanic_clienteid` | Cliente · Customer | L Cliente | S | - | PFI | Parental |
| `sanic_valido` | Valida · Valid | B | S | S | CON | Defecto Sí |
| `sanic_fechainvalido` | Fecha de invalidacion · Invalidated On | F | - | S | CON | |

Clave: `sanic_dbac_key_direccion_clienteid_huella`.

### 2.18 Lote de carga

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | - | auto | `LOT-{SEQNUM:8}` |
| `sanic_nombrearchivo` | Archivo · File | T(260) | S | - | PAR | Solo el nombre; el archivo no se guarda |
| `sanic_estado` | Estado · Status | C 1.12 | S | - | PAR, PFI, CON | |
| `sanic_motivorechazo` | Motivo de rechazo · Rejection Reason | T(500) | - | - | PAR | Si se rechazó entero |
| `sanic_filastotal` | Filas · Rows | E (0 a 100000) | S | - | PAR | |
| `sanic_filascargadas` | Cargadas · Loaded | E (0 a 100000) | S | - | PFI | |
| `sanic_filasadvertencia` | Con advertencia · With Warning | E (0 a 100000) | S | - | PFI | |
| `sanic_filasrechazadas` | Rechazadas · Rejected | E (0 a 100000) | S | - | PFI | |
| `sanic_fechaultimoavance` | Ultimo avance · Last Progress | F | - | - | PAR, PFI, CON | `CON` retoma un lote sin avance (lote colgado) |
| `sanic_fechafin` | Fin · Finished On | F | - | - | PFI, CON | |
| `sanic_versionsecreto` | Version del secreto · Secret Version | E (1 a 999) | S | - | PAR | |

### 2.19 Fila de carga (Sensible, staging)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Fila · Row | T(30) | S | - | PAR | `LOT-00000001/0001` |
| `sanic_loteid` | Lote · Batch | L Lote | S | - | PAR | Parental (se borra con el lote) |
| `sanic_numerofila` | Numero de fila · Row Number | E (1 a 100000) | S | - | PAR | La del archivo |
| `sanic_tipocodigo` | Codigo del tipo · Type Code | T(40) | - | - | PAR | |
| `sanic_datos` | Datos (JSON) · Data (JSON) | M(20000) | S | - | PAR | La fila por encabezado, con la tarjeta ya enmascarada |
| `sanic_tarjetaultimos4` | Tarjeta (ultimos 4) · Card (Last 4) | T(4) | - | - | PAR | |
| `sanic_llaveduplicados` | Llave de duplicados · Duplicate Key | T(64) | - | - | PAR | HMAC en hex |
| `sanic_resultado` | Resultado · Result | C 1.13 | S | - | PAR, PFI | |
| `sanic_asignacionid` | Asignacion · Assignment | L Asignacion | - | - | PFI | Referencial, quitar vínculo al borrar |

Clave: `sanic_dbac_key_filacarga_loteid_numerofila`. Retención: las Cargadas se borran al cerrar el lote; las demás, a los 30 días (variable de entorno).

### 2.20 Error de carga

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | - | auto | `ERR-{SEQNUM:8}` |
| `sanic_loteid` | Lote · Batch | L Lote | S | - | PAR, PFI | Parental |
| `sanic_numerofila` | Numero de fila · Row Number | E (0 a 100000) | S | - | PAR, PFI | 0 = el archivo entero |
| `sanic_tipocodigo` | Codigo del tipo · Type Code | T(40) | - | - | PFI | |
| `sanic_tarjetaultimos4` | Tarjeta (ultimos 4) · Card (Last 4) | T(4) | - | - | PFI | |
| `sanic_cifultimos4` | CIF (ultimos 4) · CIF (Last 4) | T(4) | - | - | PFI | |
| `sanic_codigo` | Codigo de error · Error Code | T(20) | S | - | PAR, PFI | Catálogo de códigos en `03` |
| `sanic_columna` | Columna · Column | T(100) | - | - | PAR, PFI | |
| `sanic_motivo` | Motivo · Reason | T(500) | S | - | PAR, PFI | Sin nombres, teléfonos ni direcciones (RF-12) |
| `sanic_severidad` | Severidad · Severity | C 1.14 | S | - | PAR, PFI | |

### 2.21 Asignacion

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | S | auto | `ASG-{SEQNUM:8}`. Es el código que muestra el teléfono y que guarda la Incidencia |
| `sanic_clienteid` | Cliente · Customer | L Cliente | S | S | PFI | Referencial, restringir borrado |
| `sanic_tipoid` | Tipo · Type | L Tipo | S | S | PFI | |
| `sanic_tipocodigo` | Codigo del tipo · Type Code | T(40) | S | S | PFI | DD-04 |
| `sanic_etapaid` | Etapa · Stage | L Etapa | S | S | PFI, CON | |
| `sanic_etapacodigo` | Codigo de la etapa · Stage Code | T(40) | S | S | PFI, CON | |
| `sanic_etapaetiqueta` | Etapa · Stage Name | T(100) | S | S | PFI, CON | |
| `sanic_rolcolaid` | Rol de cola · Queue Role | L Rol funcional | - | S | PFI, CON | E-01. Lo copia de la etapa |
| `sanic_rolcolacodigo` | Codigo del rol de cola · Queue Role Code | T(40) | - | S | PFI, CON | |
| `sanic_abierta` | Abierta · Open | B | S | S | PFI, CON | Defecto Sí. `CON` la cierra al llegar a una etapa final |
| `sanic_enetapadesde` | En etapa desde · In Stage Since | F | S | S | PFI, CON | |
| `sanic_tomadaporid` | Tomada por · Taken By | L systemuser | - | S | CON | Por el evento Tomada o Liberada |
| `sanic_tarjetaultimos4` | Tarjeta (ultimos 4) · Card (Last 4) | T(4) | - | S | PFI | DD-10 |
| `sanic_llaveduplicados` | Llave de duplicados · Duplicate Key | T(64) | - | - | PFI | HMAC; `PFI` la compara contra las abiertas |
| `sanic_versionsecreto` | Version del secreto · Secret Version | E (1 a 999) | - | - | PFI | |
| `sanic_loteid` | Lote · Batch | L Lote | - | S | PFI | Referencial, quitar vínculo |
| `sanic_numerofila` | Fila de origen · Source Row | E (1 a 100000) | - | S | PFI | |
| `sanic_deeplink` | Deep link · Deep Link | T(1000) | - | S | CON | Formato URL. Lo copia del Historial (RF-23) |
| `sanic_datos` | Datos del tipo (JSON) · Type Data (JSON) | M(4000) | - | - | PFI | D-16 |

Sin clave alternativa: la llave de duplicados se repite en las cerradas. El plugin de protección rechaza cambios de `etapa*`, `rolcola*`, `enetapadesde` y `abierta` que no vengan de la cuenta de servicio ni de SYSTEM (E-06).

### 2.22 Historial

El id (`sanic_historialid`) lo genera el dispositivo: es la idempotencia del reintento.

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Nombre · Name | T(100) | S | S | VAL | `ASG-00000001/<secuencia>/<código de acción o evento>` |
| `sanic_asignacionid` | Asignacion · Assignment | L Asignacion | S | S | app, pag, ASG | DD-06 |
| `sanic_tipoevento` | Tipo de evento · Event Type | C 1.7 | S | S | app, pag, ASG | |
| `sanic_accioncodigo` | Codigo de la accion · Action Code | T(40) | - | S | app, pag | Solo tipo Acción |
| `sanic_accionid` | Accion · Action | L Accion | - | S | VAL | Resuelta contra la configuración vigente |
| `sanic_etapaorigencodigo` | Etapa de origen declarada · Declared Source Stage | T(40) | S | S | app, pag | La que usó el cliente (D-29) |
| `sanic_etapadestinocodigo` | Etapa destino aplicada · Applied Target Stage | T(40) | - | S | CON | Al aplicar los efectos |
| `sanic_etapacorregidaid` | Etapa corregida · Corrected Stage | L Etapa | - | S | pag | Solo "Etapa corregida" |
| `sanic_usuariodestinoid` | Usuario destino · Target User | L systemuser | - | S | ASG | Asignada o Reasignada |
| `sanic_secuencia` | Secuencia local · Local Sequence | E (1 a 2^31) | S | S | app, pag | Por oficial y asignación |
| `sanic_evidenciasdeclaradas` | Evidencias declaradas · Declared Evidence | E (0 a 200) | S | S | app, pag | Fotos más datos sensibles |
| `sanic_fechadispositivo` | Fecha del dispositivo · Device Time | F | S | S | app, pag | UTC (RNF-11) |
| `sanic_fechasincronizacion` | Fecha de sincronizacion · Sync Time | F | S | S | VAL | La pone el servidor |
| `sanic_latitud` | Latitud · Latitude | D (6; -90 a 90) | - | - | app | Sensible (DD-07) |
| `sanic_longitud` | Longitud · Longitude | D (6; -180 a 180) | - | - | app | Sensible |
| `sanic_telefonoid` | Telefono marcado · Dialed Phone | L Telefono | - | S | app | Canal Telefónica |
| `sanic_direccionid` | Direccion visitada · Visited Address | L Direccion | - | S | app | Canal Presencial |
| `sanic_comentario` | Comentario · Comment | M(2000) | - | - | app, pag | |
| `sanic_datos` | Datos (JSON) · Data (JSON) | M(4000) | - | - | app, pag | Solo campos no sensibles |
| `sanic_deeplink` | Deep link · Deep Link | T(1000) | - | S | pag | Acción de back office (RF-23) |
| `sanic_versionconfiguracion` | Version de configuracion · Config Version | E (0 a 2^31) | - | S | app, pag | Solo como dato (D-02) |
| `sanic_estadovalidacion` | Estado de validacion · Validation Status | C 1.8 | S | S | VAL, CON | `VAL` pone Pendiente o Cruce |
| `sanic_motivorevision` | Motivo de revision · Review Reason | C 1.9 | - | S | VAL, CON | |
| `sanic_detallerevision` | Detalle · Detail | T(500) | - | S | VAL, CON | Qué campo o cuántas fotos faltan |
| `sanic_fechavalidacion` | Fecha de validacion · Validated On | F | - | S | CON | |

Nadie la edita ni la borra (RNF-10): solo `VAL` en Pre y `CON` en las columnas de validación.

### 2.23 Evidencia (Sensible)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | S | auto | `EVI-{SEQNUM:8}` |
| `sanic_historialid` | Historial · History | L Historial | S | S | app, pag | Parental |
| `sanic_tipoevidencia` | Tipo · Type | C 1.10 | S | S | app, pag | |
| `sanic_requisitocodigo` | Codigo del requisito · Requirement Code | T(40) | S | S | app, pag | `FOTO_FRENTE` o el código del campo |
| `sanic_imagen` | Imagen · Image | IMG, máx. 1024 KB, primaria, completa | - | - | app | DD-11. Sube después del Create |
| `sanic_valor` | Valor · Value | T(200) | - | - | app, pag | Dato sensible: número de ID, fechas del documento, receptor |
| `sanic_huella` | Huella SHA-256 · SHA-256 | T(64) | - | S | CON | Sobre los bytes de la imagen completa o el valor UTF-8 |
| `sanic_bytes` | Bytes · Bytes | E (0 a 2^31) | - | S | CON | |
| `sanic_estado` | Estado · Status | C 1.11 | S | S | app, CON | Nace Pendiente |
| `sanic_fechaborrado` | Fecha de borrado · Cleared On | F | - | S | CON | D-20 |

### 2.24 Anulacion

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | S | auto | `ANU-{SEQNUM:8}` |
| `sanic_historialid` | Historial · History | L Historial | S | S | pag | |
| `sanic_motivoid` | Motivo · Reason | L Valor de catalogo | S | S | pag | Del catálogo `MOTIVO_ANULACION` |
| `sanic_comentario` | Comentario · Comment | M(2000) | S | S | pag | |

DD-08: anular no mueve la etapa.

### 2.25 Acceso a evidencia

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | - | auto | `ACC-{SEQNUM:8}` |
| `sanic_evidenciaid` | Evidencia · Evidence | L Evidencia | S | - | OBE | |
| `sanic_asignacionid` | Asignacion · Assignment | L Asignacion | S | - | OBE | |
| `sanic_accedidopor` | Accedido por · Accessed By | L systemuser | S | - | OBE | Capturado antes de elevar (E-06) |
| `sanic_fechaacceso` | Fecha de acceso · Accessed On | F | S | - | OBE | |
| `sanic_condicion` | Condicion · Condition | C 1.16 | S | - | OBE | Cuál de las cuatro autorizó |

Propietaria: la cuenta de servicio, fijada explícita en el Create (una fila creada elevada sin `ownerid` queda de SYSTEM).

### 2.26 Incidencia de sincronizacion (Corte B)

Solo texto, sin lookups (§6 Datos, D-30).

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Numero · Number | T(20) | S | - | auto | `INC-{SEQNUM:8}` |
| `sanic_asignacioncodigo` | Asignacion · Assignment | T(20) | S | - | app | `ASG-…` |
| `sanic_accioncodigo` | Codigo de la accion · Action Code | T(40) | - | - | app | |
| `sanic_mensaje` | Mensaje · Message | T(500) | S | - | app | El que vio el oficial, en español |
| `sanic_fechadispositivo` | Fecha del dispositivo · Device Time | F | S | - | app | |

### 2.27 Secreto de sistema (Sensible)

| Columna | Visible es · en | Tipo | Req | Aud | Escribe | Nota |
|---|---|---|---|---|---|---|
| `sanic_nombre` | Version · Version | T(10) | S | - | Instalador | `V1`. Clave de negocio |
| `sanic_version` | Version (numero) · Version Number | E (1 a 999) | S | - | Instalador | |
| `sanic_valor` | Valor · Value | T(100) | S | - | Instalador | 32 bytes aleatorios en base64. Nunca se devuelve ni se registra |
| `sanic_vigente` | Vigente · Current | B | S | - | Instalador | Una sola vigente (D-27). Generado por el instalador, sin copia (E-16) |

Clave: `sanic_dbac_key_secreto_nombre`. Tabla sin auditoría.

## 3. Relaciones

### 3.1 Uno a muchos

Comportamiento: **P** parental (todo en cascada); **R** referencial, restringir borrado, sin cascada de Assign; **Q** referencial, quitar vínculo al borrar.

| Nombre lógico | Padre → hija | Lookup | Comp. |
|---|---|---|---|
| `sanic_dbac_tipo_etapa` | Tipo → Etapa | `sanic_tipoid` | R |
| `sanic_dbac_etapa_accion_etapaid` | Etapa → Accion | `sanic_etapaid` | R |
| `sanic_dbac_etapa_accion_etapadestinoid` | Etapa → Accion | `sanic_etapadestinoid` | R |
| `sanic_dbac_rolfuncional_etapa` | Rol funcional → Etapa | `sanic_rolcolaid` | R |
| `sanic_dbac_procesoautomatico_etapa` | Proceso automatico → Etapa | `sanic_procesoautomaticoid` | R (Corte B) |
| `sanic_dbac_accion_requisito` | Accion → Requisito | `sanic_accionid` | P |
| `sanic_dbac_campocaptura_requisito_campocapturaid` | Campo de captura → Requisito | `sanic_campocapturaid` | R |
| `sanic_dbac_campocaptura_requisito_condicioncampoid` | Campo de captura → Requisito | `sanic_condicioncampoid` | R |
| `sanic_dbac_catalogo_campocaptura` | Catalogo → Campo de captura | `sanic_catalogoid` | R |
| `sanic_dbac_catalogo_valorcatalogo` | Catalogo → Valor de catalogo | `sanic_catalogoid` | P |
| `sanic_dbac_tipo_columnatipo` | Tipo → Columna por tipo | `sanic_tipoid` | P |
| `sanic_dbac_columnaplantilla_columnatipo` | Columna de plantilla → Columna por tipo | `sanic_columnaplantillaid` | R |
| `sanic_dbac_rolfuncional_usuariorol` | Rol funcional → Usuario por rol | `sanic_rolfuncionalid` | P |
| `sanic_dbac_systemuser_usuariorol` | systemuser → Usuario por rol | `sanic_usuarioid` | R |
| `sanic_dbac_systemuser_mapeoidentificador` | systemuser → Mapeo de identificador | `sanic_usuarioid` | R |
| `sanic_dbac_cliente_telefono` | Cliente → Telefono | `sanic_clienteid` | P |
| `sanic_dbac_cliente_direccion` | Cliente → Direccion | `sanic_clienteid` | P |
| `sanic_dbac_cliente_asignacion` | Cliente → Asignacion | `sanic_clienteid` | R |
| `sanic_dbac_tipo_asignacion` | Tipo → Asignacion | `sanic_tipoid` | R |
| `sanic_dbac_etapa_asignacion` | Etapa → Asignacion | `sanic_etapaid` | R |
| `sanic_dbac_rolfuncional_asignacion` | Rol funcional → Asignacion | `sanic_rolcolaid` | R |
| `sanic_dbac_systemuser_asignacion_tomadaporid` | systemuser → Asignacion | `sanic_tomadaporid` | Q |
| `sanic_dbac_lote_asignacion` | Lote → Asignacion | `sanic_loteid` | Q |
| `sanic_dbac_lote_filacarga` | Lote → Fila de carga | `sanic_loteid` | P |
| `sanic_dbac_asignacion_filacarga` | Asignacion → Fila de carga | `sanic_asignacionid` | Q |
| `sanic_dbac_lote_errorcarga` | Lote → Error de carga | `sanic_loteid` | P |
| `sanic_dbac_asignacion_historial` | Asignacion → Historial | `sanic_asignacionid` | R (DD-06) |
| `sanic_dbac_accion_historial` | Accion → Historial | `sanic_accionid` | R |
| `sanic_dbac_etapa_historial` | Etapa → Historial | `sanic_etapacorregidaid` | R |
| `sanic_dbac_systemuser_historial` | systemuser → Historial | `sanic_usuariodestinoid` | R |
| `sanic_dbac_telefono_historial` | Telefono → Historial | `sanic_telefonoid` | R |
| `sanic_dbac_direccion_historial` | Direccion → Historial | `sanic_direccionid` | R |
| `sanic_dbac_historial_evidencia` | Historial → Evidencia | `sanic_historialid` | P |
| `sanic_dbac_historial_anulacion` | Historial → Anulacion | `sanic_historialid` | R |
| `sanic_dbac_valorcatalogo_anulacion` | Valor de catalogo → Anulacion | `sanic_motivoid` | R |
| `sanic_dbac_evidencia_accesoevidencia` | Evidencia → Acceso a evidencia | `sanic_evidenciaid` | R |
| `sanic_dbac_asignacion_accesoevidencia` | Asignacion → Acceso a evidencia | `sanic_asignacionid` | R |
| `sanic_dbac_systemuser_accesoevidencia` | systemuser → Acceso a evidencia | `sanic_accedidopor` | R |

Teléfono y Dirección son parentales de Cliente: un Assign del cliente los arrastra (D-17). La cascada de borrado de Cliente queda inerte, porque nadie tiene Delete sobre Cliente.

### 3.2 Muchos a muchos (nativas, D-01)

| Nombre lógico | Tablas | Para qué |
|---|---|---|
| `sanic_dbac_tipo_rolfuncional` | Tipo ↔ Rol funcional | Roles habilitados para recibir el tipo (RF-01, RF-11) |
| `sanic_dbac_accion_rolfuncional` | Accion ↔ Rol funcional | Roles que ejecutan la acción (RF-03) |

## 4. Verificaciones abiertas

| # | Qué | Dónde se cierra |
|---|---|---|
| V-01 | Un lookup de una tabla del perfil hacia una tabla fuera del perfil (configuración, `systemuser`) no rompe la sincronización y no suma relaciones (DD-05) | S-I2b |
| V-02 | El autonumérico de Evidencia nace bien cuando la fila se crea sin conexión | S-I2b |
| V-03 | Una clave alternativa con lookup y texto (`etapa`, `accion`, `requisito`) se crea y se activa por Web API | Al construir la primera |
| V-04 | ✅ Cerrada por S-ASG (2026-12-09): `PATCH` de `ownerid` dispara solo Update; `AssignRequest` dispara Assign y Update. `Reasignar` va sobre Update (`03` §6.3) | — |
| V-05 | `M(20000)` en `sanic_requisitos` alcanza para la acción más grande de Entrega de tarjeta | Al escribir el esquema del JSON en `03` |
