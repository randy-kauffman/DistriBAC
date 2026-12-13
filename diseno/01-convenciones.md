# 01. Convenciones de nombres y estructura

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **aprobado por el dueño de la solución el 2026-12-08**

> Este documento instancia para este proyecto el estándar del estudio, que vive en `power-platform-practicas/references/convenciones-nombres.md` (reglas **BP-PP-181 a BP-PP-197**). Si algo de acá contradice al estándar y no figura como excepción en §0, manda el estándar.

## 0. Parámetros de este proyecto (BP-PP-181)

| Parámetro | Valor |
|---|---|
| Entorno de construcción | `https://org36e60d9d.crm.dynamics.com/`, el Dev del estudio (E-07). Credenciales en `~/projects/pp_secrets.env`, nunca impresas. **Todo comando `pac` pasa `--environment <url>` explícito**: el perfil activo es global de la máquina y otro proyecto puede cambiarlo. Al terminar, la solución se lleva al Dev de BAC Nicaragua (`09`) |
| Publisher | `Sistemas_Abiertos_Nicaragua` (verificado en Dev el 2026-12-08). **En Dev hay otro publisher con el mismo prefijo `sanic`: "Sanic Corp" (unique name `sanic`, opciones `10000`).** Todo componente se crea fijando el publisher por su unique name, nunca por el prefijo |
| Prefijo de publisher | `sanic` |
| Prefijo numérico de opciones | `15946` → los valores de choice son `159460001`, `159460002`… (verificado en Dev el 2026-12-08) |
| Abreviatura | `DBAC` / `dbac` (la misma de la PoC) |
| Nombre completo | **DistriBAC** |
| Idiomas | **`idiomas: [1033, 3082]`**. Dev tiene base 1033 y 3082 provisionado (verificado con `RetrieveProvisionedLanguages` el 2026-12-08). Toda etiqueta visible se escribe en los dos: traducción real al inglés en 1033 y español en 3082. La base de los entornos de BAC se comprueba en cada uno antes de importar (lección A-28) |
| Excepciones al estándar | **EX-01 (dueño de la solución, 2026-12-09):** BP-PP-192. En las 13 tablas de configuración la primaria es el código y no se valida ni se normaliza al guardar, porque no hay plugin sobre la configuración (D-25). La unicidad la da la clave alternativa. Ver `02` DD-01 |

## 1. Las reglas que gobiernan todo

1. **Display name**: `TIPO - DBAC - Nombre` (BP-PP-182). Las tablas llevan nombre limpio de negocio (BP-PP-186) y las vistas, texto de negocio.
2. **Nombre lógico**: `sanic_dbac_<tipo>_<nombre>`, un solo orden para todos los componentes (BP-PP-183).
3. **Todo nombre lógico en minúscula**, en español, sin tildes ni ñ, sin separadores dentro del nombre (BP-PP-184). **Ningún nombre visible lleva tildes ni ñ** (BP-PP-197): `Accion disponible`, `Telefono`, `Direccion`. Las descripciones sí llevan ortografía completa.
4. **Columnas**: `sanic_<nombre>`; lookups `sanic_<destino>id` (BP-PP-187).

## 2. Tabla de componentes

| Componente | Display name | Nombre lógico | Ejemplo |
|---|---|---|---|
| Solución | `SOL - DBAC - DistriBAC` | `sanic_dbac_sol_distribac` | Una sola solución (D-22) |
| Tabla | Nombre limpio | `sanic_dbac_tbl_<nombre>` | `Asignacion` · `sanic_dbac_tbl_asignacion` |
| Columna | Texto de negocio | `sanic_<nombre>` | `En etapa desde` · `sanic_enetapadesde` |
| Lookup | Texto de negocio | `sanic_<destino>id` | `sanic_rolcolaid` (E-01) |
| Choice global | `CH - DBAC - Nombre` | `sanic_dbac_ch_<nombre>` | `sanic_dbac_ch_estadovalidacion` |
| Clave alternativa | `KEY - DBAC - Tabla - Campos` | `sanic_dbac_key_<tabla>_<campos>` | `sanic_dbac_key_cliente_cif` |
| Relación 1:N | no tiene | `sanic_dbac_<padre>_<hijo>` | `sanic_dbac_cliente_telefono` |
| Relación N:N | no tiene | `sanic_dbac_<tabla1>_<tabla2>` | `sanic_dbac_tipo_rolfuncional` |
| Custom API | `CAPI - DBAC - Nombre` | `sanic_dbac_capi_<nombre>` | `CAPI - DBAC - Conciliar` · `sanic_dbac_capi_conciliar` |
| Parámetro de Custom API | `CAPI_IP` / `CAPI_OP - DBAC - Nombre` | `uniquename` corto; `name` `sanic_dbac_capiip_<api>_<nombre>` | `loteid` |
| Environment variable | `EV - DBAC - Nombre` | `sanic_dbac_ev_<nombre>` | `sanic_dbac_ev_umbralalertahoras` |
| Connection reference | `CONR - DBAC - Nombre` | `sanic_dbac_conr_<nombre>` | `sanic_dbac_conr_dataverse`, `sanic_dbac_conr_teams` |
| Cloud flow | `Cloud Flow - DBAC - COD - Nombre` (BP-PP-196) | no tiene | `Cloud Flow - DBAC - CON - Conciliar evidencias` (F1), `Cloud Flow - DBAC - AVI - Avisar a back office y TI` (F2) |
| Security role | `SR - DBAC - Nombre` | no tiene | `SR - DBAC - Oficial`, `Supervisor`, `Back office`, `Administrador funcional`, `Auditoria`, `Sistema` |
| App canvas | `Canvas - DBAC - Nombre` (tipo nuevo, aprobado el 2026-12-08: solo la C en mayúscula, como `Cloud Flow`) | lo asigna la plataforma | `Canvas - DBAC - Campo` |
| App model-driven | `MDA - DBAC - Nombre` | `sanic_dbac_mda_<nombre>` | `MDA - DBAC - Gestion` · `sanic_dbac_mda_gestion` |
| Página personalizada (custom page) | `CPage - DBAC - Nombre` (tipo nuevo, aprobado el 2026-12-08: C y P en mayúscula) | lo asigna la plataforma | `CPage - DBAC - Carga de archivo`, `CPage - DBAC - Revision de asignacion` |
| Control PCF | no aplica | `sanic_Sanic.Dbac.CargaArchivo` (formato que impone `pac pcf`, BP-PP-184 §3) | Namespace `Sanic.Dbac`, control `CargaArchivo` |
| Perfil sin conexión (mobile offline profile) | `MOB - DBAC - Nombre` (tipo nuevo, aprobado el 2026-12-08) | no tiene | `MOB - DBAC - Oficial` |
| Paquete de plugins | no aplica | `sanic_dbac_pkg_plugins` | |
| Step de plugin | `STEP - DBAC - tabla - mensaje - etapa - Clase` (forma de 2026-002) | no tiene | `STEP - DBAC - historial - Create - PreOperation - ValidarHistorial` |
| Formulario | `FRM - DBAC - Tabla - Tipo` | no tiene | `FRM - DBAC - Asignacion - Main` |

Notas:

- **Tipos nuevos aprobados por el dueño del estudio el 2026-12-08**: `Canvas`, `CPage` y `MOB`. Quedan pendientes de llevar a la tabla de tipos de `convenciones-nombres.md`. Como `Cloud Flow`, `Canvas` y `CPage` van con mayúscula solo donde se indica; no se escriben todo en mayúscula.
- Los nombres del spike (`sanic_dbac_s1_*`) y de la PoC (`sanic_dbac_tbl_*`) se borran del entorno antes de construir (E-07).

## 3. Versionado

`MAYOR.MENOR.PARCHE.BUILD` (BP-PP-190). La solución arranca en `1.0.0.0`; BUILD sube en cada export desde Dev. Lo que llega a un entorno de BAC se etiqueta en git con su versión.

## 4. Forma de los datos

- Columna primaria `sanic_nombre`, nunca texto libre (BP-PP-192). El diccionario declara para cada tabla si es calculada, autonumérica o la clave de negocio.
- Toda fecha y hora en **Usuario local** (BP-PP-191). La fecha y hora del dispositivo se guarda en UTC con el mismo comportamiento (RNF-11).
- Fechas de auditoría propias: `sanic_fecha<evento>`; quién lo hizo: `sanic_<evento>por`, lookup a `systemuser`.
- Códigos de texto para el dispositivo (D-10): `sanic_<cosa>codigo`, en mayúscula, sin espacios. Son la copia que la app filtra sin conexión; el lookup es lo que usa el servidor.
- Valores de choice: `159460001`, `159460002`… correlativo estable (BP-PP-193). El código C# y la canvas nunca usan el literal: C# usa un `enum` generado desde el diccionario y la canvas usa el nombre de la opción.

## 5. Código

| Elemento | Valor |
|---|---|
| Solución .NET | `src/Sanic.Dbac.sln` |
| Paquete de plugins | `Sanic.Dbac.Plugins` (.NET Framework 4.6.2, sin firmar: un paquete de plugins no exige firma). En Dataverse, `sanic_dbac_pkg_plugins` |
| Namespace raíz | `Sanic.Dbac.Plugins`: **inmutable tras el primer registro** (los tipos se registran por nombre completo) |
| Ensamblados propios | `Sanic.Dbac.Nucleo` (dominio puro, sin Dataverse) y `Sanic.Dbac.Plugins` |
| Frameworks | Librerías `net462;net8.0` (net8.0 solo para correr las pruebas en Linux). Prohibido usar APIs que no existan en net462 |
| Pruebas | `Sanic.Dbac.Nucleo.Tests` y `Sanic.Dbac.Plugins.Tests` (`net8.0`, xUnit, **TDD estricto**). **Sin FakeXrmEasy** (licencia comercial, BP-PP-159): doble propio validado contra respuestas reales exportadas (`herramientas/pruebas.md` §2.1) |
| Idioma del código | Estándar BP-PP-194: identificadores técnicos en inglés, dominio en español como lo nombra el negocio (`Asignacion`, `Historial`, `Evidencia`, `Etapa`, `Accion`, `Lote`) |
| PCF | `pcf/CargaArchivo/` (TypeScript) |

## 6. Repositorio

Raíz: `/home/gmaker/projects/DistriBAC` (todavía sin git).

```
DistriBAC/
├── diseno/        ← este diseño detallado
├── playbooks/     ← un playbook por componente: playbooks/<tipo>/<nombre lógico>.md
├── herramientas/  ← reutilizadas de bscc-construccion/herramientas, sin rastro de ese proyecto, con sus pruebas
├── src/           ← C# (plugins, dominio y pruebas)
├── pcf/           ← control de carga
├── app/           ← canvas de campo (fuente .pa.yaml)
├── flujos/        ← definición de F1 y F2
├── solution/      ← solución desempaquetada, sin binarios (BP-PP-130)
├── despliegue/    ← build y configuración por entorno
├── pruebas/       ← aceptación y resultados
├── poc/           ← PoC y spike C-01 (histórico, no se toca)
└── local/         ← NO versionado: secretos y sesiones
```

## 7. Verificado y pendiente

| Hecho | Estado |
|---|---|
| Publisher, prefijo `sanic`, opciones `15946` y la existencia de "Sanic Corp" con el mismo prefijo | Verificado en Dev el 2026-12-08 |
| Idioma base 1033 y provisionados `[1033, 3082]` | Verificado en Dev el 2026-12-08 |
| Componentes `sanic_dbac_*` existentes en Dev: solución `sanic_dbac_sol_poc`, tablas `sanic_dbac_tbl_{accion,asignacion,etapa,evento,requisito,tipo}` y `sanic_dbac_s1_*` (8), Custom API `sanic_dbac_s1_Conciliar`, rol `SR - DBAC - Oficial PoC` | Verificado en Dev el 2026-12-08. Se borran antes de construir (E-07) |
| Unidades de negocio de Dev: la raíz y "Arreglos de Pago" (de otro proyecto). Por eso el rol de la PoC aparece dos veces: Dataverse copia cada rol en cada unidad | Verificado en Dev el 2026-12-08 |
| Idioma base de los entornos de BAC | Pendiente, antes de importar |
| Cuentas de prueba de este proyecto | **`user11@55xljh.onmicrosoft.com` y `user12@55xljh.onmicrosoft.com`**, exclusivas de DistriBAC (decisión del usuario, 2026-12-09). `User1` a `User6` las usa otro proyecto y `User7` a `User10` BSC+C: no se tocan |
