# 09. ALM y despliegue (Corte A)

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **v2 aprobada por el dueño de la solución el 2026-12-13** (la v1 con pipelines de Power Platform fue rechazada ese día), salvo la fila del secreto del HMAC de §2, pendiente de confirmar (D-27). Excepción a la definición: E-15

Fuentes: definición §6 "Entornos y despliegue" y D-22; E-07; `01` (nombres); `03` DC-07 (parámetros); `08` §1 (build y versión). Dirección del dueño de la solución (2026-12-13): **cada versión se entrega como un GitHub Release con la solución administrada y la no administrada; toda configuración que vive en tablas la aplica un script que usa la sesión de quien instala, sin app registration.** La instalación en BAC la hace la cuenta de servicio y la conduce el dueño de la solución.

Verificado en Microsoft Learn el 2026-12-13: al importar desde make.powerapps.com la acción por defecto es **Upgrade**, que **borra** en el destino lo que se sacó de la solución; el asistente pide las referencias de conexión y las variables de entorno **sin valor**; una administrada llega **publicada**. El JavaScript de un recurso web HTML llama a la Web API **con la sesión del usuario**, sin código de autenticación; una página fuera de Dataverse necesitaría MSAL y, por lo tanto, un app registration.

## 0. Decisiones

| ID | Decisión | Por qué | Alternativa descartada |
|---|---|---|---|
| AL-01 | **Dos tramos.** (1) **Construcción** en el Dev del estudio (`org36e60d9d`), con los playbooks y las herramientas. (2) **Entrega**: un GitHub Release en `randy-kauffman/DistriBAC` (público), que el dueño de la solución copia al GitHub corporativo de BAC e instala en cada entorno de BAC | Una sola forma de llevar una versión, sin depender de que BAC tenga host de pipelines ni service principal (I9) | Pipelines de Power Platform desde un Dev de BAC (v1): exigían importar la no administrada en BAC, una lista de borrados por versión y un host de pipelines |
| AL-02 | **Contenido de cada release** (tag `v<versión de la solución>`): `DistriBAC_<versión>_managed.zip`, `DistriBAC_<versión>_unmanaged.zip`, `configuracion-plantilla.json` y `NOTAS.md` (qué cambia, pasos manuales nuevos, comprobaciones). Los `.zip` **no** van en git (están en `.gitignore`), solo como assets del release. La fuente desempaquetada (`pac solution unpack`) sí va en git, en `solucion/` | Lo que se instala tiene que ser exactamente lo que se probó: el zip exportado, no un rearmado | Commitear los zips: binarios en el historial sin ganar nada |
| AL-03 | **Todos los entornos de BAC reciben la administrada**, importada desde make.powerapps.com con *Upgrade*. La no administrada es la fuente editable que queda en el repositorio de BAC, no se importa en ningún entorno de BAC | *Upgrade* sobre una administrada borra lo que se sacó: desaparece la lista de borrados de la v1. Y nadie puede personalizar a mano encima de una administrada, así que la única fuente de cambios es el Dev del estudio | No administrada en un Dev de BAC: vuelve la lista de borrados y la divergencia entre dos entornos editables |
| AL-04 | **Build y release desde el estudio**, con scripts en `despliegue/` (Python y bash, con pruebas, como `herramientas/`). El release se publica con `gh release create`. Nada depende de una plataforma de CI | BP-PP-130. Es lo mismo que la v1, sin el tramo hacia BAC | GitHub Actions: necesita credenciales de Dataverse guardadas en GitHub, que es justo lo que no queremos |
| AL-05 | **El código entra a la solución** igual que en la v1: el paquete de plugins con `paquete_plugins.py` (relee ensamblado y versión, A-40) y el PCF con `pac pcf push --solution-unique-name sanic_dbac_sol_distribac --environment <url>` | Sin cambios | — |
| AL-06 | **Versión** `1.<corte>.<versión>.<build>` (`1.1.x.x` Corte A, `1.2.x.x` Corte B), fijada antes de exportar; el tag del release es esa versión. El ensamblado sigue `08` §1 | Un número dice qué hay en cada entorno y qué release lo trajo | Versión por fecha |
| AL-07 | **La configuración en tablas la aplica un recurso web dentro de la solución**: `sanic_dbac_wr_instalador.html`. Quien instala lo abre ya logueado (`<url del entorno>/WebResources/sanic_dbac_wr_instalador.html`) y elige su archivo de configuración. Llama a la Web API con `fetch` relativo, con la sesión de esa persona. Detalle en §2 | Cumple "sin app registration" y viaja versionado con la solución: la versión del instalador es siempre la de lo instalado. Lo que no puede hacer la sesión de quien instala, lo informa como denegado, no lo saltea | Script de Node o Python en la máquina de quien instala: necesita un token, o sea MSAL y app registration, o instalar herramientas dentro de BAC. Fragmento para pegar en la consola: no se versiona ni se prueba |
| AL-08 | **Los valores de cada entorno de BAC no van al repositorio público.** El release trae `configuracion-plantilla.json` con los valores de negocio comunes y los campos propios de BAC vacíos; el dueño de la solución lo completa dentro de BAC. El estudio usa `despliegue/configuracion/estudio.json` | Object IDs, equipos y canales de Teams y usuarios de BAC son información interna; el repositorio es público | Un JSON por entorno de BAC en el release (v1, AL-07) |
| AL-09 | **Volver atrás es avanzar.** Una administrada no baja de versión: si una entrega falla, se arma otra con versión mayor desde el código anterior. Respaldo manual del entorno antes de instalar en Prod (BP-PP-131) | Lo que permite la plataforma; el respaldo cubre los datos | Restaurar el respaldo, que pierde lo cargado después |
| AL-10 | **Los flujos son de la cuenta de servicio porque instala la cuenta de servicio.** El instalador comprueba el dueño de F1 y F2 y, si no es la cuenta de servicio, lo informa como falla | F1 llama a `Conciliar`, que reconoce a la cuenta de servicio (E-06) | Reasignar por script (v1, V-21): innecesario si instala la cuenta correcta |

## 1. Repositorio

```
DistriBAC/
├── diseno/ poc/ spikes/       lo que ya existe
├── solucion/                  pac solution unpack de la no administrada, sin binarios
└── despliegue/
    ├── compilar.sh            limpia obj/ y bin/ a mano, dotnet test, dotnet build del paquete,
    │                          npm run build del PCF
    ├── actualizar_codigo.py   sube paquete de plugins y PCF al Dev del estudio y relee versión y fecha
    ├── exportar.py            fija la versión (AL-06), exporta no administrada y administrada,
    │                          desempaqueta en solucion/
    ├── publicar_release.sh    comprueba que el árbol está commiteado, crea tag y release con gh
    │                          y sube los assets de AL-02
    ├── instalador/            fuente de sanic_dbac_wr_instalador.html con sus pruebas
    └── configuracion/         estudio.json y configuracion-plantilla.json (AL-08)
```

Ningún script del estudio toca un entorno de BAC. La única herramienta que corre en BAC es el instalador, y corre adentro de Dataverse.

## 2. El instalador (`sanic_dbac_wr_instalador.html`)

Dos modos: **Verificar** (solo lee; el default) y **Aplicar** (escribe lo que falta o difiere, muestra la lista antes y pide confirmación). Es idempotente: aplicar dos veces el mismo archivo no cambia nada la segunda. Se niega a seguir si la URL del entorno del archivo no coincide con la del entorno donde está abierto, o si la versión de la solución instalada no es la que declara el archivo.

| Qué | Aplicar | Verificar (falta y sobra) |
|---|---|---|
| Variables de entorno (§3) | Escribe el valor actual de las que el archivo declara | Las 12 con valor válido; ninguna `sanic_dbac_ev_*` sin declarar |
| Configuración de Entrega de tarjeta (DC-07) | Carga las filas por clave de negocio y llama a `PublicarConfiguracion` | Versión publicada igual a la del archivo |
| Secreto del HMAC (D-27) | Si no hay fila vigente, la crea con un valor de `crypto.getRandomValues`, que **no se muestra ni se guarda en ningún otro lado** | Exactamente **una** fila vigente, **contada sin leer el valor** |
| Roles por usuario (E-14) | Asocia los roles a los usuarios que lista el archivo | Cada usuario con sus roles y ningún usuario con un rol de DistriBAC que el archivo no lista |
| Flujos F1 y F2 | Los enciende, F1 primero | Encendidos y con dueño la cuenta de servicio (AL-10) |
| Código y protección | — | Versión del ensamblado, los 8 pasos activos y ninguno de más, las 5 API con su gate, ningún rol de DistriBAC con `prvBypassCustomPlugins` |
| Perfil sin conexión | — | Publicado (V-20) |

Al final muestra un informe y ofrece descargarlo en JSON. Nunca muestra un valor de la tabla Secreto. En el estudio se usa el mismo instalador con `estudio.json`, así que cada release se prueba con el camino que va a correr en BAC.

## 3. Variables de entorno y referencias de conexión

Las de valor común llevan **valor por defecto** en la solución; las propias del entorno van **sin valor**, así que el asistente de importación las pide, y el instalador las verifica.

| Nombre lógico | Tipo | Valor por defecto | Propia del entorno | Lo usa |
|---|---|---|---|---|
| `sanic_dbac_ev_tamanolote` | Número | 50 | | `ProcesarFilas` |
| `sanic_dbac_ev_maximofilas` | Número | 2000 | | `ProcesarArchivo` |
| `sanic_dbac_ev_maximobytes` | Número | 5242880 (medido en S-A06, V-08 cerrada) | | `ProcesarArchivo` |
| `sanic_dbac_ev_plazoevidenciaminutos` | Número | 120 | | `Conciliar` |
| `sanic_dbac_ev_retencionfiladias` | Número | 30 | | `Conciliar` |
| `sanic_dbac_ev_cuentaservicio` | Texto | — | Object ID de Entra de la cuenta de servicio | La protección, `ProcesarFilas`, `ObtenerEvidencia` (E-06) |
| `sanic_dbac_ev_condicion4activa` | Sí/No | No | Sí cuando Auditoría Interna firme C-05 | `ObtenerEvidencia` (D-12) |
| `sanic_dbac_ev_umbralalertahoras` | Número | 4 | | F2 |
| `sanic_dbac_ev_diasavisofotos` | Número | 10 (I10) | | F2 |
| `sanic_dbac_ev_diasmaximofotos` | Número | 15 (I10) | | F2 |
| `sanic_dbac_ev_equipoteams` | Texto | — | lo da BAC | F2 |
| `sanic_dbac_ev_canalteams` | Texto | — | lo da BAC | F2 |

La cuenta de servicio va como Object ID de Entra, resuelto a `systemuserid` por ejecución: `DBAC-CFG-001` si no corresponde a exactamente un usuario activo, `DBAC-CFG-002` si una variable falta o no es válida (a sumar a `03` §7). Ninguna variable es secreta.

| Referencia | Conector | Conexión | La usa |
|---|---|---|---|
| `sanic_dbac_conr_dataverse` | Microsoft Dataverse | de la cuenta de servicio | F1, F2 |
| `sanic_dbac_conr_teams` | Microsoft Teams | de la cuenta de servicio | F2 |

## 4. Instalar una versión

| Momento | Qué | Quién |
|---|---|---|
| **Una vez por entorno** | Cuenta de servicio con licencia y rol `SR - DBAC - Sistema` · sus conexiones de Dataverse y Teams · idioma base (`01` §7) · auditoría encendida | Dueño de la solución con BAC |
| **Cada versión** | (1) Respaldo si es Prod. (2) Importar la administrada con *Upgrade*, eligiendo las conexiones y cargando las variables que pida. (3) Abrir el instalador, **Verificar**, revisar, **Aplicar**, **Verificar** otra vez hasta informe limpio | Cuenta de servicio |

En el estudio, cada release pasa antes por el mismo ciclo sobre un entorno limpio (V-23).

## 5. Antes del primer componente (E-07)

Sin cambios respecto de la v1: en el Dev del estudio, con un script de lista explícita que muestra lo que borra y pide confirmación, se borran flujos, app canvas, perfiles sin conexión, pasos, ensamblados, Custom API, roles, tablas y choices de la PoC y de los spikes (C-01, S-ASG, S-A06 con su app `S6 Spike carga` y su página), y la solución `sanic_dbac_sol_poc`; al final se comprueba que no queda ningún componente `sanic_dbac_` ni rol `SR - DBAC -`. La evidencia queda en `poc/resultados/` y `spikes/`.

## 6. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-20 | El perfil sin conexión viaja como dependencia de la app y llega publicado, o hay que publicarlo después | Primera exportación del Corte A, importada en un entorno limpio del estudio |
| V-23 | El ciclo completo de §4 funciona en un entorno limpio: importar la administrada por la interfaz y dejar el informe del instalador limpio | Ídem |
| V-24 | El recurso web abierto por URL directa llama a la Web API con la sesión (sin `Xrm`), y puede escribir el valor de una variable de entorno de una solución administrada | Spike corto en el Dev del estudio, antes de construir el instalador |

V-21 y V-22 de la v1 se cierran: no aplican.
