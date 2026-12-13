# 04. Matriz de privilegios

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-09, con E-11**

Parte de la matriz de `definicion.md` §6 Seguridad. Le aplica `02` (diccionario) y `03` (contratos). Cada lookup que escribe cada actor exige **Append** sobre la tabla que lo tiene y **AppendTo** sobre la tabla destino. Ese cruce, hecho lookup por lookup en §3, es lo que agrega privilegios a la definición. Las diferencias con la definición están en §4 y se proponen como **E-11**.

## 0. Cómo se lee

`C` crear · `R` leer · `W` escribir · `D` borrar · `Ap` append · `ApT` append to · `As` asignar · `Sh` compartir.
Profundidad: `U` usuario · `O` organización. No se usa `UN`: sin unidades de negocio propias (E-14). `—` sin acceso. **Nadie tiene `Sh`** (D-11: sin sharing).

Roles: **Of** Oficial · **Sup** Supervisor · **BO** Back office (incluye receptor) · **Adm** Administrador funcional · **Aud** Auditoria · **Sis** Sistema (cuenta de servicio).

## 1. Privilegios por tabla

### 1.1 Configuración (13 tablas)

| Tabla | Of | Sup | BO | Adm | Aud | Sis |
|---|---|---|---|---|---|---|
| Tipo de asignacion | — | R·ApT O | R O | C·R·W·D·Ap·ApT O | R O | R·ApT O |
| Rol funcional | — | R·ApT O | R O | C·R·W·D·Ap·ApT O | R O | R·ApT O |
| Etapa | — | R·ApT O | R O | C·R·W·D·Ap·ApT O | R O | R·ApT O |
| Accion | — | R O | R O | C·R·W·D·Ap·ApT O | R O | R O |
| Valor de catalogo | — | R·ApT O | R O | C·R·W·D·Ap·ApT O | R O | R O |
| Usuario por rol | R O | R O | R O | C·R·W·D·Ap·ApT O | R O | R O |
| Las 7 restantes (Campo de captura, Requisito, Proceso automatico, Columna de plantilla, Columna por tipo, Mapeo de identificador, Catalogo) | — | R O | R O | C·R·W·D·Ap·ApT O | R O | R O |

### 1.2 Configuración aplanada

| Tabla | Of | Sup | BO | Adm | Aud | Sis |
|---|---|---|---|---|---|---|
| Accion disponible | R O | R O | R O | C·R·W·D O | R O | R O |

### 1.3 Operación

| Tabla | Of | Sup | BO | Adm | Aud | Sis |
|---|---|---|---|---|---|---|
| Cliente | R·ApT U | C·R·W·As·ApT O | R O | R O | R O | C·R·W·As·ApT O |
| Telefono | R·ApT U | C·R·W·Ap O | R O | R O | R O | C·R·W·Ap·ApT O |
| Direccion | R·ApT U | C·R·W·Ap O | R O | R O | R O | C·R·W·Ap·ApT O |
| Lote de carga | — | C·R·W·ApT U | — | R O | R O | C·R·W·ApT O |
| Fila de carga | — | C·R·W·D·Ap U | — | — | — | C·R·W·D·Ap O |
| Error de carga | — | C·R·Ap U | — | R O | R O | C·R·Ap O |
| Asignacion | R U · ApT O | C·R·As·Ap·ApT O | R·ApT O | R O | R O | C·R·W·As·Ap·ApT O |
| Historial | C·R·Ap U · ApT U | C·R·Ap·ApT O | C·R·Ap·ApT O | R O | R O | R·W O |
| Evidencia | C·R·W·Ap U | — | — | — | — | R·W O |
| Anulacion | — | C·R·Ap O | R O | R O | R O | R O |
| Acceso a evidencia | — | C U | C U | C U · R O | R O | R O |
| Incidencia de sincronizacion | C·R U | R O | — | R O | R O | — |
| Secreto de sistema | — | — | — | — | — | C·R·W O |

Notas de la tabla:

- **Asignación, Supervisor, sin `W`.** La etapa solo cambia por eventos (§6 Seguridad). `As` alcanza para repartir. Crear con otro propietario exige `As`.
- **Historial: nadie tiene `D`. Solo Sis tiene `W`**, y la protección la limita a las columnas de validación (`03` §6.2).
- **Evidencia, Oficial `W U`.** Solo sirve para subir la imagen después del Create. Con huella, la protección la rechaza.
- **Acceso a evidencia, `C U` de Sup, BO y Adm.** Es solo el gate de `ObtenerEvidencia` (`03` §4). El Create directo lo rechaza la protección; la fila la crea SYSTEM.

### 1.4 Privilegios fuera de las tablas del proyecto

| Privilegio | Of | Sup | BO | Adm | Aud | Sis | Para qué |
|---|---|---|---|---|---|---|---|
| Base de plataforma | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | Los privilegios de "Basic User" leídos del entorno al construir (forma de `seguridad/patrones.md`: el rol base no se copia por API, se reconstruye) |
| `prvReadUser` | O | O | O | O | O | O | Resolver usuarios, mostrar propietarios |
| `prvAppendToUser` | — | O | — | O | — | O | Sup: `usuariodestinoid` del evento Reasignada (E-12). Adm: Usuario por rol y Mapeo. Sis: `tomadaporid` |
| `prvExportToExcel` | **—** | **—** | **—** | **—** | **—** | **—** | Se quita a todos (§6 Seguridad) |
| Uso sin conexión de la app canvas | ✓ | — | — | — | — | — | Privilegio exacto por verificar (V-10) |


## 2. Asignación de los roles

| Rol | Cómo se asigna | Unidad de negocio |
|---|---|---|
| `SR - DBAC - Oficial` | Por usuario | La que el usuario ya tenga en BAC: el oficial ve por propiedad, no por unidad (E-14) |
| `SR - DBAC - Supervisor` | Por usuario | Raíz: todo es `O` (E-14) |
| `SR - DBAC - Back office` | Por usuario o grupo, según TI | Raíz: todo es `O` |
| `SR - DBAC - Administrador funcional` | Por usuario | Raíz |
| `SR - DBAC - Auditoria` | Por usuario | Raíz |
| `SR - DBAC - Sistema` | A la cuenta de servicio | Raíz |

## 3. Chequeo cruzado

### 3.1 Gates de las Custom API (`03` DC-02)

| API | Privilegio del gate | Lo tienen | ¿Coincide con quien la invoca? |
|---|---|---|---|
| `ProcesarArchivo` | `prvCreatesanic_dbac_tbl_lote` | Sup, Sis | Sí (E-11: Adm sale) |
| `ProcesarFilas` | `prvCreatesanic_dbac_tbl_lote` | Sup, Sis | Sí. Sis la usa para lotes colgados |
| `PublicarConfiguracion` | `prvWritesanic_dbac_tbl_acciondisponible` | Adm | Sí (E-11: Sis sale) |
| `ObtenerEvidencia` | `prvCreatesanic_dbac_tbl_accesoevidencia` | Sup, BO, Adm | Sí. Of no |
| `Conciliar` | `prvReadsanic_dbac_tbl_secreto` | Sis | Sí |

Privilegios que usan las condiciones de autorización: `prvCreatesanic_dbac_tbl_anulacion` lo tiene solo Sup (condición 2 de `ObtenerEvidencia`, `HIS-003`), y `prvWritesanic_dbac_tbl_acciondisponible` solo Adm (condición 3). Si cualquiera de los dos se le diera a otro rol, se abriría la evidencia: hay una prueba que lo verifica (`10`).

### 3.2 Lookups por actor

| Actor y operación | Lookup | Ap sobre | ApT sobre |
|---|---|---|---|
| Of, Historial (app) | asignacion, telefono, direccion | Historial U | Asignacion O (D-09, E-14), Telefono U, Direccion U |
| Of, Evidencia (app) | historial | Evidencia U | Historial U |
| Sup, `ProcesarArchivo` | lote | Fila, Error U | Lote U |
| Sup, `ProcesarFilas` | cliente; tipo, etapa, rolcola, lote; asignacion en la fila | Telefono, Direccion, Asignacion O; Fila U | Cliente O; Tipo, Etapa, Rol funcional O; Lote U; Asignacion O |
| Sup, Historial "Etapa corregida" | asignacion, etapacorregida | Historial O | Asignacion O, Etapa O |
| Sup, Anulacion | historial, motivo | Anulacion O | Historial O, Valor de catalogo O |
| Sup, `Reasignar` (E-12) | asignacion, usuariodestino en el evento | Historial O | Asignacion O, User O. El cambio de propietario del Cliente y del grupo usa `As O` |
| BO, Historial (página) | asignacion | Historial O | Asignacion O |
| Adm, configuración | entre tablas de configuración y `systemuser` | config O | config O, User O |
| Sis, `Conciliar` | etapa, rolcola, tomadapor | Asignacion O | Etapa, Rol funcional, User O |
| Sis, lotes colgados | como Sup en `ProcesarFilas` | O | O |

## 4. Diferencias con la definición (E-11, aprobada el 2026-12-09)

| # | Cambio | Motivo |
|---|---|---|
| 1 | Of recibe `ApT U` sobre Telefono y Direccion | El Historial guarda el teléfono marcado y la dirección visitada (RF-17). Sin `ApT`, el registro se rechaza al sincronizar |
| 2 | Sup recibe `ApT O` sobre Tipo, Etapa, Rol funcional y Valor de catalogo, y los `Ap` y `ApT` de §3.2 | `ProcesarFilas` corre con sus privilegios y escribe esos lookups. Lo mismo "Etapa corregida" y Anulación |
| 3 | Sup recibe `D U` sobre Fila de carga | `ProcesarFilas` borra las filas Cargadas al cerrar el lote, con los privilegios del invocador |
| 4 | **Adm deja de poder cargar archivos**: pierde `C·W` sobre Lote, Fila y Error, y queda con `R O` | La definición le daba los privilegios del lote pero no los de Cliente y Asignación, así que su carga habría fallado en la primera fila. Cargar es tarea del supervisor (RF-09). Aprobado así; se descartó darle a Adm todos los privilegios de carga con profundidad O |
| 5 | Sis baja a `R O` sobre "Acción disponible" y sobre Acceso a evidencia | Con E-02 no publica, y el acceso lo escribe SYSTEM. Le alcanza leer lo que posee |
| 6 | Sis recibe los `Ap` y `ApT` de §3.2 y `prvAppendToUser` | `Conciliar` y los lotes colgados escriben esos lookups |
| 7 | ~~Supervisor con herencia de rol de equipo~~ **Sin efecto por E-14**: el rol se asigna por usuario | — |
| 8 | Sup recibe `prvAppendToUser O` | El plugin de Assign entra al Corte A (E-12) y su evento lleva el usuario destino |
| 9 | Of recibe `R O` sobre Usuario por rol (V-17, aprobado el 2026-12-09). Las filas son del Administrador, así que `U` no alcanza; el perfil igual baja solo las del oficial. Los roles funcionales no son dato sensible | La app de campo filtra las acciones por los roles del oficial (`05` §3, aprobado el 2026-12-09) |

## 5. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-10 | Qué privilegio exige la app canvas para trabajar sin conexión con un perfil, más allá de las tablas | S-I2b |
| V-11 | Crear una fila con `ownerid` de otro usuario exige `C` y `As`, sin `W` | Primer set de aceptación de `ProcesarFilas` |
