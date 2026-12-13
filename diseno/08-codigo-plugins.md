# 08. Código de plugins y Custom API (Corte A)

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-13**

Implementa los contratos de `03` (5 API y 8 pasos) sobre el diccionario de `02`. Convenciones de código en `01` §5. Este documento fija **cómo se organiza y cómo se prueba el código**, no reescribe reglas: cada regla de negocio vive en `03`, y acá solo se dice qué pieza la implementa.

## 0. Decisiones

| ID | Decisión | Por qué |
|---|---|---|
| DP-01 | **Dos proyectos y un solo `.dll` en el sandbox.** `Sanic.Dbac.Nucleo` (dominio puro, **sin referencia al SDK de Dataverse**) y `Sanic.Dbac.Plugins` (adaptadores: API, pasos, acceso a datos), los dos `net462;net8.0`. Un tercer proyecto, `Sanic.Dbac.Paquete` (`net462`, sin código propio), compila **las fuentes de los dos** en un único `Sanic.Dbac.Plugins.dll` y arma el paquete `sanic_dbac_pkg_plugins` | Que el dominio no conozca Dataverse lo garantiza el **compilador**, no una prueba guardia. Y en el sandbox viaja un solo ensamblado. El proyecto de empaquetado es el patrón ya probado en 2026-003: con dos destinos, el paquete de plugins no arma bien el `.nupkg` |
| DP-02 | **Cero dependencias de terceros en el paquete.** El JSON se lee y se escribe con un lector y un escritor propios, chicos, en `Nucleo/Json/` | En `net462` del sandbox no está `System.Text.Json`, y `DataContractJsonSerializer` **ignora en silencio las claves desconocidas**, que DC-05 obliga a rechazar. Además la salida tiene que ser idéntica byte a byte en `net462` y `net8.0` (lección de 2026-003) |
| DP-03 | **Reusar el doble de Dataverse de 2026-003**, no escribir otro. Se copia `OrganizationServiceEnMemoria` y su familia a `Sanic.Dbac.Plugins.Tests/Dobles/`, sin rastro de aquel proyecto, se borra lo que no usamos (`email`, cola, buzón) y el esquema se carga de **nuestro** diccionario | Ese doble ya se midió en Dev en 15 puntos (tipos de lectura, `Guid` crudo en intersect, filtros con nulos, mayúsculas y acentos, aborto de la transacción, integridad referencial, cascadas). Escribirlo de nuevo costó ahí cuatro lotes. Lo que nuestro modelo necesita y aquel no midió se mide antes de usarlo (§5.3) |
| DP-04 | **Arquitectura hexagonal mínima.** El dominio recibe datos y devuelve **decisiones** (qué escribir, qué rechazar), nunca llama a Dataverse. Los adaptadores leen, llaman al dominio y escriben | La lógica cara de equivocarse (validación de filas, orden de `Conciliar`, efectos, marcas del Historial) se prueba en milisegundos y sin doble. El doble solo prueba el pegamento |
| DP-05 | **Una sola función de efectos** (`Nucleo/Conciliacion/Efectos`): toda transición de una asignación pasa por ella, venga de una Acción, una Etapa corregida, una Tomada o una Liberada | `03` §5 lo pide. Es el único lugar donde una asignación cambia de etapa: si hay un defecto de efectos, está ahí |
| DP-06 | **El reloj, la identidad y los parámetros entran por interfaz.** `IReloj`, `IIdentidad` (invocador, iniciador, ¿es la cuenta de servicio?, ¿es SYSTEM?) e `IParametros` (las variables de entorno de DC-07) | Para probar el vencimiento del plazo, el presupuesto de 90 s y la regla "solo la cuenta de servicio" sin esperar ni loguearse como nadie |
| DP-07 | **Sin estado estático mutable** y sin campos de instancia en las clases registradas | Dataverse reutiliza la instancia del plugin entre hilos. Una prueba guardia lo vigila en **todo** el código, no solo en `Plugins/` (lección de 2026-003: la guardia que miraba solo una carpeta dejó pasar siete) |

## 1. Solución

```
src/
├── Sanic.Dbac.sln
├── Sanic.Dbac.Nucleo/              net462;net8.0 · sin SDK de Dataverse
├── Sanic.Dbac.Plugins/             net462;net8.0 · referencia a Nucleo y al SDK
├── Sanic.Dbac.Paquete/             net462 · solo empaquetado, fuera del .sln
├── Sanic.Dbac.Nucleo.Tests/        net8.0 · xUnit, sin doble
└── Sanic.Dbac.Plugins.Tests/       net8.0 · xUnit, con el doble
```

| Proyecto | Paquetes NuGet |
|---|---|
| `Nucleo` | `Microsoft.NETFramework.ReferenceAssemblies` (compilar `net462` en Linux), privado |
| `Plugins` | `net462`: `Microsoft.CrmSdk.CoreAssemblies` 9.0.2.60, privado (ya está en el sandbox). `net8.0`: `Microsoft.PowerPlatform.Dataverse.Client` 1.2.26 (trae `Microsoft.Xrm.Sdk` para .NET moderno) |
| `Paquete` | Los de `Plugins` en `net462` más `Microsoft.PowerApps.MSBuild.Plugin` 1.\*. `PackageId` `sanic_dbac_pkg_plugins` |
| Pruebas | `xunit` 2.9.3, `Microsoft.NET.Test.Sdk`, `Dataverse.Client` 1.2.26 (solo `Plugins.Tests`) |

Comunes a todos: `LangVersion 10.0` (lo nuevo del lenguaje que necesita runtime, como `record` o `init`, no existe en `net462`), `Nullable disable`, `TreatWarningsAsErrors` con los avisos de auditoría NuGet `NU1901` a `NU1904` como aviso (vienen de dependencias del SDK que no controlamos). `InternalsVisibleTo` hacia su proyecto de pruebas.

**Versión.** `AssemblyVersion` y `FileVersion` arrancan en `1.0.0.0` y **suben el tercer número en cada despliegue**, igual en `Plugins` y en `Paquete`. Si no sube, Dataverse sigue ejecutando el binario anterior sin avisar. Major y minor no se tocan: cambiarlos hace que la plataforma lo trate como otro ensamblado y los pasos no se reapuntan (`alm.md`). El detalle del build está en `09`.

## 2. `Sanic.Dbac.Nucleo`: el dominio

Organizado por lo que hace el negocio (screaming architecture), no por tipo de clase:

| Carpeta | Piezas | Implementa |
|---|---|---|
| `Comun/` | `Error` (código + texto del catálogo de `03` §7, sin tildes), `ErrorDeNegocio` (excepción con un `Error`), `Codigos` (constantes `DBAC-…`), `Opciones` (constantes de los 16 choices globales, **una sola definición por valor**) | DC-03, `03` §7 |
| `Json/` | `LectorJson` (texto → árbol: objeto, arreglo, texto, número, booleano, nulo; rechaza lo que no es JSON estricto), `EscritorJson` (salida canónica: claves en orden de inserción, escape de `"`, `\` y controles, números en cultura invariante) | DP-02 |
| `Carga/` | `LectorCsv` (RFC 4180, delimitador por mayoría de encabezados conocidos), `Tarjeta` (limpia, valida de 13 a 19 dígitos, enmascara), `LlaveDeDuplicados` (mensaje con `U+001F` + HMAC-SHA256 en hex minúscula), `ValidadorDeArchivo` (CAR-001 a CAR-008 en orden), `ValidadorDeFila` (CAR-101 a CAR-106 y advertencias CAR-201 a CAR-206, a partir de lo ya leído), `PlanDeFila` (resultado: rechazo, o qué Cliente, Teléfono, Dirección y Asignación escribir y con qué advertencias) | `03` §1 y §2 |
| `Configuracion/` | `Requisitos` (lee y valida el esquema `v:1` de `sanic_requisitos`, rechaza claves desconocidas), `ValidadorDePublicacion` (PUB-001 a PUB-009, junta **todos** los errores), `GeneradorDeAccionDisponible` (el producto tipo × etapa × acción × rol) | `03` §3 |
| `Historial/` | `EvaluadorDeEvento` (rechazos duros HIS-001 a HIS-004 y las marcas: Cruce, Acción fuera de rol, Acción no vigente, Campo faltante, Foto faltante; evalúa las `condicion` de los requisitos) | `03` §6.1 |
| `Conciliacion/` | `OrdenDeEventos` (agrupa por asignación y ordena por propietario, secuencia, fecha del dispositivo), `PlanDeGrupo` (recorre un grupo: Resuelto por anulación, Depende, espera, Foto faltante por plazo, fuera de etapa, Validado; recupera Depende cuando vuelve una foto), `Efectos` (DP-05), `Presupuesto` (corta a los 90 s con `IReloj`), `Huella` (SHA-256 de bytes o del valor en UTF-8) | `03` §5 |
| `Reasignacion/` | `GrupoDeReasignacion` (esta asignación más las abiertas del mismo cliente; ASG-002 a ASG-004; qué Historial nace, Asignada o Reasignada, con qué secuencia) | `03` §6.3, E-13 |
| `Proteccion/` | `ReglasDeProteccion` (para cada paso de `03` §6.2, qué columnas puede tocar quién) | `03` §6.2 |
| `Puertos/` | `IReloj`, `IIdentidad`, `IParametros` | DP-06 |

**Regla de las firmas.** Toda entrada del dominio es un tipo propio, inmutable (clases con constructor y propiedades de solo lectura, porque `record` no existe en `net462`), nunca un `Entity`. Las colecciones expuestas son `IReadOnlyList` respaldadas por arreglos copiados, no por la lista que se recibió.

## 3. `Sanic.Dbac.Plugins`: los adaptadores

| Carpeta | Piezas |
|---|---|
| `Infraestructura/` | `BaseDeApi` y `BaseDeStep` (ver §3.1), `ContextoDeEjecucion` (servicio del invocador, servicio elevado **creado bajo pedido**, traza, identidad), `Identidad` (implementa `IIdentidad` desde `InitiatingUserId` y la variable de la cuenta de servicio), `Parametros` (implementa `IParametros` leyendo `environmentvariabledefinition` y `environmentvariablevalue`, una vez por ejecución), `Reloj`, `Traza` (solo ids, códigos y tipos de excepción: RNF-06) |
| `Datos/` | Un repositorio por agregado, con consultas `QueryExpression` y `ColumnSet` explícito (nunca todas las columnas): `Lotes`, `FilasDeCarga`, `Asignaciones`, `Clientes` (con Teléfono y Dirección), `Historiales`, `Evidencias` (incluye la descarga por bloques), `Configuracion` (tipo, etapa, acción, requisito, columna de plantilla, N:N), `Usuarios` (`systemuser`, Mapeo de identificador, Usuario por rol, `RetrieveUserPrivilegeByPrivilegeName`), `Secretos` |
| `Api/` | `ProcesarArchivo`, `ProcesarFilas`, `PublicarConfiguracion`, `ObtenerEvidencia`, `Conciliar`. Cada una: `<Nombre>Api` (la clase registrada: lee parámetros, delega, escribe salidas) y `<Nombre>Logica` (orquesta repositorios y dominio). La lógica de `ProcesarFilas` es la misma clase que usa `Conciliar` para los lotes colgados |
| `Pasos/` | `ValidarHistorial`, `ProtegerHistorialUpdate`, `ProtegerHistorialDelete`, `ProtegerEvidenciaUpdate`, `ProtegerEvidenciaDelete`, `ProtegerAsignacionUpdate`, `ProtegerAccesoCreate`, `Reasignar`. Ocho clases, una por paso de `03` §6 (E-04) |

**Nombres de tipo registrados: inmutables.** `Sanic.Dbac.Plugins.Api.ProcesarArchivoApi`, `Sanic.Dbac.Plugins.Pasos.ValidarHistorial`, etc. Dataverse registra por nombre completo: renombrar una clase o un namespace rompe el registro sin error. Una prueba guardia lista los 13 tipos registrables (5 API + 8 pasos) y falla si aparece uno que no está en la lista o falta uno.

### 3.1 Las bases

`BaseDeApi.Execute` y `BaseDeStep.Execute` hacen, en este orden, lo mismo para todos:

1. Arman el contexto. El servicio elevado **no existe** hasta que la lógica lo pide, y solo lo pueden pedir las piezas que `03` marca como elevadas: `ProcesarArchivo` (leer el Secreto), `ObtenerEvidencia` (leer y crear el acceso) y las marcas de `ValidarHistorial` (leer configuración y Usuario por rol). La identidad del invocador se captura **antes** (DC-04, E-06).
2. `BaseDeApi` valida los parámetros contra la lista declarada por la API: uno de más → `GEN-002` (DC-05).
3. Corren la lógica.
4. Traducen errores:
   - `ErrorDeNegocio` → `InvalidPluginExecutionException("DBAC-XXX-NNN: texto")`.
   - El rechazo de un paso **anidado** llega de dos formas: como `InvalidPluginExecutionException` o como `FaultException<OrganizationServiceFault>` con código `0x80040265`. Las dos se propagan tal cual, porque ya traen su `DBAC-…` (lección de 2026-003: tratar el segundo caso como error inesperado convertía un rechazo de negocio en "reintentá").
   - Cualquier otra excepción → se traza solo su tipo y sale `DBAC-GEN-001`. En `ProcesarFilas`, `DBAC-GEN-001|fila=<n>` (E-08).

### 3.2 Lo que la plataforma hace distinto de lo que parece (ya medido)

Reglas obligatorias para todo el código de `Plugins/`, cada una con su prueba:

| Regla | Origen |
|---|---|
| Las columnas de una tabla intersect (`sanic_..._rolfuncional`, `systemuserroles`) se leen como `Guid`, nunca como `EntityReference`: `GetAttributeValue<EntityReference>` sobre un `Guid` revienta | 2026-001, D-59 |
| `filafallida` (Integer opcional) llega como **0** cuando no se envía. Como las filas se numeran desde 1, `0` significa "no vino" y está escrito así en la lógica | 2026-001, D-61 |
| El actor sale de `InitiatingUserId` o `UserId` **antes de elevar**, nunca de una columna de negocio | A-23, E-06 |
| El Update anidado de `ownerid` en `Reasignar` se reconoce por una `SharedVariable` buscada en **toda la cadena** de `ParentContext`, no solo en el contexto actual | S-ASG E2 |
| `SharedVariables` no viajan a escrituras hechas con el servicio de SYSTEM. Por eso nada elevado depende de ellas | A-23 |
| Toda lectura de contenido externo (CSV, JSON, base64) usa `TryParse` y tiene pruebas con contenido roto **dentro de un contenedor válido** (base64 válido con UTF-8 roto, CSV válido con una comilla abierta en la fila 1.999, JSON válido con una clave de más) | A-17 |
| Un dato de precisión de prueba usa **todas** las cifras distintas de cero: tarjetas de 19 dígitos distintos, nunca `4000000000000000` | A-17 |

## 4. Mapa de contratos a código

| Contrato (`03`) | Clase registrada | Lógica | Dominio que decide |
|---|---|---|---|
| §1 `ProcesarArchivo` | `Api.ProcesarArchivoApi` | `ProcesarArchivoLogica` | `ValidadorDeArchivo`, `LectorCsv`, `Tarjeta`, `LlaveDeDuplicados` |
| §2 `ProcesarFilas` | `Api.ProcesarFilasApi` | `ProcesarFilasLogica` | `ValidadorDeFila` → `PlanDeFila` |
| §3 `PublicarConfiguracion` | `Api.PublicarConfiguracionApi` | `PublicarConfiguracionLogica` | `Requisitos`, `ValidadorDePublicacion`, `GeneradorDeAccionDisponible` |
| §4 `ObtenerEvidencia` | `Api.ObtenerEvidenciaApi` | `ObtenerEvidenciaLogica` | Las cuatro condiciones, en orden, en la lógica (son lecturas, no decisiones de dominio). Entrada por historial e índice (`03` §4, `07` C-1) |
| §5 `Conciliar` | `Api.ConciliarApi` | `ConciliarLogica` | `Huella`, `OrdenDeEventos`, `PlanDeGrupo`, `Efectos`, `Presupuesto`; lotes colgados con `ProcesarFilasLogica` |
| §6.1 | `Pasos.ValidarHistorial` | (en el paso) | `EvaluadorDeEvento` |
| §6.2 | `Pasos.Proteger*` (6) | (en el paso) | `ReglasDeProteccion` |
| §6.3 | `Pasos.Reasignar` | (en el paso) | `GrupoDeReasignacion` |

**Validar todo antes de escribir (E-08).** `ProcesarFilasLogica` lee todo lo que necesita el bloque de filas, pide al dominio un `PlanDeFila` por fila y **recién después** escribe. Ninguna escritura depende de una lectura hecha a mitad de la escritura, salvo los ids que devuelven los `Create`. Igual en `Reasignar`: el dominio decide el grupo entero, o ASG-002, antes del primer Update.

**Transacción.** Ninguna pieza usa `ExecuteTransaction` ni `ExecuteMultiple` (los prohíbe Learn dentro de un plugin). Un fallo dentro de una API o un paso síncrono revierte toda la llamada: eso es lo que hace atómica a `PublicarConfiguracion` y a `Reasignar`.

## 5. Pruebas

### 5.1 Tres niveles

| Nivel | Proyecto | Qué prueba | Con qué |
|---|---|---|---|
| Dominio | `Nucleo.Tests` | Toda regla de `03` con código (CAR, PUB, HIS, ASG, PRO, orden de `Conciliar`, efectos, JSON, CSV, HMAC) | Objetos de dominio. Sin doble |
| Adaptadores | `Plugins.Tests` | Que cada API y paso lee lo que debe, llama al dominio, escribe lo que el plan dice, traduce errores y respeta la elevación (§3.2) | El doble (DP-03) y un `PipelineSimulado` que arma el contexto, la cadena de `ParentContext` y las `SharedVariables` |
| Guardias | `Plugins.Tests` | Sin estado estático mutable en **todo** el código (DP-07); los 13 tipos registrables (§3); sin literales de choice sueltos (`Opciones`); sin `ExecuteTransaction` ni `ExecuteMultiple`; sin texto de negocio en las trazas | Escaneo de las fuentes con un recorrido que respeta literales y comentarios. **Cada guardia tiene su prueba por mutación**, incluidas las variantes como `159_460_001` (lección de 2026-003) |

La aceptación contra Dev (el entorno real) es de `10`.

**Vectores fijos.** La llave HMAC se prueba contra vectores calculados fuera del código (con Python `hmac`, guardados en `Fixtures/`) y con un mensaje que contiene `U+001F`, acentos y espacios a recortar. Así la prueba no repite la suposición del código.

### 5.2 TDD estricto

Cada lote se ordena así:

1. **El arquitecto** escribe las firmas (los cuerpos lanzan `NotImplementedException`) y las pruebas de aceptación de ese lote, citando el ID de regla de `03` en el nombre (`CAR_104_LlaveIgualAUnaAbierta_Rechaza`). Antes de entregarlas, comprueba que **se pueden satisfacer** con una implementación descartable, y la tira.
2. **El constructor** pega la última línea de `dotnet test --filter <lote>` **en rojo** antes de escribir código, y después la línea en verde. El orquestador compara las dos. Sin la línea roja el lote no se acepta.
3. **El revisor** audita contra `03`, este documento y los errores frecuentes. Como máximo dos vueltas por clase de defecto; si vuelve, la cierra el arquitecto.

Una prueba de aceptación solo exige lo que el código puede observar con el diseño vigente. Si dos reglas chocan, se escala al dueño de la solución; ni el arquitecto ni el constructor eligen en silencio (A-36).

### 5.3 El doble reusado

| Paso | Qué |
|---|---|
| 1 | Copiar `Dobles/` de 2026-003 sin rastro de aquel proyecto (namespace `Sanic.Dbac.Plugins.Tests.Dobles`, sin sus tablas ni sus fixtures) y borrar lo que no usamos |
| 2 | Cargar el esquema desde nuestro diccionario: tablas, columnas, tipos, largos, choices y relaciones de `02` |
| 3 | Lo que DistriBAC usa y aquel proyecto **no midió** se mide en Dev antes de que el doble lo emule. Mientras tanto, el doble lanza `NotSupportedException` nombrando el pendiente (principio heredado: lo no medido no se adivina). Pendientes conocidos: columna de imagen (`InitializeFileBlocksDownload`, `DownloadBlock`), `Upsert` por clave alternativa, cascada parental del `ownerid` (ya medida en S-ASG, falta llevarla al doble), `RetrieveUserPrivilegeByPrivilegeName` |
| 4 | Validar el doble contra respuestas reales exportadas de **nuestras** tablas en Dev, una por tipo de columna usado (`herramientas/pruebas.md` §2.1). Si el doble difiere, se corrige el doble antes que el código |

## 6. Lotes de construcción

Cada lote cierra con sus pruebas en verde y su revisión. Se construye en este orden porque cada uno solo depende de los anteriores:

| Lote | Contenido | Depende de |
|---|---|---|
| P1 | Solución, `Comun/`, `Json/`, guardias | — |
| P2 | `Carga/` (dominio de `ProcesarArchivo` y `ProcesarFilas`) | P1 |
| P3 | `Configuracion/` y `Historial/` | P1 |
| P4 | `Conciliacion/`, `Reasignacion/`, `Proteccion/` | P1, P3 (requisitos) |
| P5 | El doble (§5.3) e `Infraestructura/` | P1 y el modelo de datos ya construido en Dev, para exportar las respuestas reales |
| P6 | `Datos/` | P5 |
| P7 | Las 5 API y los 8 pasos | P2, P3, P4, P6 |
| P8 | Empaquetado, registro y aceptación en Dev | P7, `09` |

P2, P3 y P4 son dominio puro: se pueden construir en paralelo y **antes** de que exista el modelo de datos en Dev.

## 7. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-18 | El doble de 2026-003 cubre los tipos y operadores que usa DistriBAC; la lista exacta de lo que falta medir (§5.3, paso 3) | Al copiarlo, en P5 |
| V-19 | `RetrieveUserPrivilegeByPrivilegeName` devuelve el privilegio de un usuario que lo tiene solo por un rol asignado por usuario (E-14), con la profundidad esperada | Spike corto en Dev, antes de P6 |
