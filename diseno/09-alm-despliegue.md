# 09. ALM y despliegue (Corte A)

Proyecto: 2026-006-distribac · Etapa 3 · Estado: **borrador, pendiente de aprobación**

Fuentes: definición §6 "Entornos y despliegue" y D-22; E-07 (construir en el Dev del estudio y llevar a BAC); `01` (nombres); `03` DC-07 (parámetros); `08` §1 (build y versión). Verificado en Microsoft Learn el 2026-12-12: las pipelines de Power Platform **no despliegan a otro tenant**, despliegan desde una solución **no administrada** de un entorno de desarrollo, y el dueño de lo desplegado es **la identidad que despliega**. Las pipelines importan siempre como **Upgrade** sin sobrescribir personalizaciones, y un Upgrade **borra** en el destino lo que ya no está en la solución. El perfil sin conexión es componente de solución y **dependencia** de la app canvas sin conexión.

## 0. Decisiones

| ID | Decisión | Por qué | Alternativa descartada |
|---|---|---|---|
| AL-01 | **Tres tramos.** (1) **Construcción** en el Dev del estudio (`org36e60d9d`), con los playbooks y las herramientas. (2) **Paso al tenant de BAC**: exportar la solución **no administrada** y importarla en el Dev de BAC, por script. (3) **Promoción** desde el Dev de BAC a Test y Prod con las **pipelines de Power Platform**, aprobación delegada (despliega el desarrollador, aprueba Yader López) | Es lo que dice la definición (D-22) más lo que exige la plataforma: las pipelines no cruzan de tenant, así que el tramo 2 no puede ser una pipeline. Y las pipelines solo despliegan desde una solución no administrada en un entorno de desarrollo, por eso el Dev de BAC recibe la no administrada | Desarrollar directo en el Dev de BAC: nuestras herramientas necesitan un service principal en ese tenant, que hoy no tenemos (I9). GitHub Actions o Azure DevOps entre tenants: suma una plataforma que BAC no confirmó |
| AL-02 | **Una sola fuente de cambios: el Dev del estudio.** Nadie personaliza a mano en el Dev de BAC. Cada versión llega ahí por la importación del tramo 2 | Dos entornos no administrados editables divergen en silencio, y la siguiente importación pisa o deja vivo lo que el otro cambió | Corregir en el Dev de BAC y copiar de vuelta |
| AL-03 | **Lo que se saca, se saca por script.** Importar una no administrada **no borra** en el destino lo que se quitó de la solución. Cada versión lleva en `despliegue/quitar-<versión>.json` lo que se eliminó del Dev del estudio, y el script del tramo 2 lo borra en el Dev de BAC antes de importar. La promoción administrada a Test y Prod sí lo elimina, porque las pipelines hacen *upgrade* | Lo que se saca casi siempre es algo que no debe seguir corriendo, como un paso de plugin | Revisar a mano el Dev de BAC en cada versión |
| AL-04 | **Build local desde el repositorio**, con scripts en `despliegue/` (Python y bash, con pruebas, como `herramientas/`). Nada depende de una plataforma de CI. Si BAC ofrece una (I9), sus archivos solo llaman a estos scripts | La definición lo prevé si BAC no tiene pipeline de build (BP-PP-130). Lo que se prueba acá es lo que correría allá | Esperar a que BAC defina su CI |
| AL-05 | **El código entra a la solución actualizando el contenido del paquete de plugins** (`sanic_dbac_pkg_plugins`) por Web API, con la herramienta `paquete_plugins.py` reusada, que relee ensamblado y versión después de subir. El PCF entra con `pac pcf push --solution-unique-name sanic_dbac_sol_distribac --environment <url>` | `paquete_plugins.py` ya verifica lo que `pac plugin push` no verifica: que el binario cambió de verdad (A-40). Para el PCF no hay alternativa medida a `pac pcf push` | `pac plugin push` sin verificación posterior |
| AL-06 | **Versión de la solución** `1.<corte>.<versión>.<build>`: `1.1.x.x` el Corte A y `1.2.x.x` el Corte B. Se fija en el Dev del estudio antes de exportar. El ensamblado sigue su propia regla (`08` §1: sube el tercer número en cada despliegue) | Las pipelines exigen una versión nueva para cada despliegue y despliegan siempre el mismo artefacto en orden: un número dice qué hay en cada entorno | Versión por fecha |
| AL-07 | **Configuración por entorno en archivos de *deployment settings*** con el formato de `pac solution create-settings`: `despliegue/configuracion/<entorno>.json` (`estudio`, `bac-dev`, `bac-test`, `bac-prod`) con los valores de las variables de entorno y las conexiones. **Sin secretos.** Las pipelines piden los mismos valores al desplegar, y el archivo es la fuente de lo que se escribe ahí | Un solo lugar versionado por entorno. El mismo formato sirve para la importación del tramo 2 | Cargar los valores a mano en cada entorno, de memoria |
| AL-08 | **Volver atrás es avanzar.** Una administrada no baja de versión. Si una entrega falla, se arma otra con versión mayor desde el código anterior. Antes de cada despliegue a Prod hay un respaldo manual (BP-PP-131), que el aprobador confirma | Es lo que permite la plataforma. El respaldo cubre los datos, que la solución no trae | Restaurar el respaldo, que pierde los datos cargados después |
| AL-09 | **Los flujos son de la cuenta de servicio.** Las pipelines dejan como dueño a la identidad que despliega. Se propone a BAC el **despliegue delegado con la cuenta de servicio como identidad delegada**, para que los flujos nazcan suyos. Si BAC no lo acepta, el script posterior reasigna flujos y referencias de conexión a la cuenta de servicio (V-21) | F1 llama a `Conciliar`, que reconoce a la cuenta de servicio (E-06). Un F1 a nombre del desarrollador falla, o peor, corre con otra identidad | Dejar los flujos a nombre de quien despliega |

## 1. Repositorio (`despliegue/`)

```
despliegue/
├── compilar.sh            limpia obj/ y bin/ a mano, dotnet test, dotnet build de Sanic.Dbac.Paquete
│                          (build, no pack: el pack estándar falla con NU5128) y npm run build del PCF
├── actualizar_codigo.py   sube el paquete de plugins (paquete_plugins.py) y el PCF (pac pcf push) al Dev
│                          del estudio, y relee versión y fecha de modificación
├── exportar.py            fija la versión (AL-06) y exporta la solución no administrada y la administrada
├── desempaquetar.sh       pac solution unpack de la no administrada en solution/, sin binarios
├── pasar_a_bac.py         tramo 2: aplica quitar-<versión>.json en el Dev de BAC, importa la no administrada
│                          con la configuración de bac-dev y espera la operación asíncrona
├── posdespliegue.py       verificaciones de §3, en cualquier entorno
├── quitar-<versión>.json  componentes eliminados en esa versión (AL-03)
└── configuracion/         estudio.json, bac-dev.json, bac-test.json, bac-prod.json (AL-07)
```

`compilar.sh` y `exportar.py` no tocan ningún entorno de BAC. `pasar_a_bac.py` y `posdespliegue.py` reciben el entorno por parámetro y **se niegan a seguir** si la URL del archivo de configuración no coincide con la del entorno conectado.

## 2. Variables de entorno y referencias de conexión

| Nombre lógico | Tipo | Estudio | BAC (propuesta) | Lo usa |
|---|---|---|---|---|
| `sanic_dbac_ev_tamanolote` | Número | 50 | 50 | `ProcesarFilas` |
| `sanic_dbac_ev_maximofilas` | Número | 2000 | 2000 | `ProcesarArchivo` |
| `sanic_dbac_ev_maximobytes` | Número | 5242880 | lo que mida S-A06 (V-08) | `ProcesarArchivo` |
| `sanic_dbac_ev_plazoevidenciaminutos` | Número | 120 | 120 | `Conciliar` |
| `sanic_dbac_ev_retencionfiladias` | Número | 30 | 30 | `Conciliar` |
| `sanic_dbac_ev_cuentaservicio` | Texto | Object ID de Entra de la cuenta de servicio del estudio | el de la de BAC | La protección, `ProcesarFilas`, `ObtenerEvidencia` (E-06) |
| `sanic_dbac_ev_condicion4activa` | Sí/No | Sí | **No** hasta que Auditoría Interna firme C-05 | `ObtenerEvidencia` (D-12) |
| `sanic_dbac_ev_umbralalertahoras` | Número | 4 | 4 | F2 |
| `sanic_dbac_ev_diasavisofotos` | Número | 10 | 10 (I10) | F2 |
| `sanic_dbac_ev_diasmaximofotos` | Número | 15 | 15 (I10) | F2 |
| `sanic_dbac_ev_equipoteams` | Texto | equipo de prueba | lo da BAC | F2 |
| `sanic_dbac_ev_canalteams` | Texto | canal de prueba | lo da BAC | F2 |

**La cuenta de servicio va como Object ID de Entra**, no como `systemuserid`: el Object ID es el mismo en los tres entornos de BAC y se puede leer sin entrar al entorno. Los plugins lo resuelven a `systemuserid` con una lectura por ejecución. Si no corresponde a **exactamente un** usuario activo, la llamada falla con `DBAC-CFG-001`. Si una variable falta, no tiene valor o el valor no es válido, falla con `DBAC-CFG-002`. Los dos códigos se suman al catálogo de `03` §7.

**Ninguna variable es secreta.** El secreto del HMAC es una fila de la tabla Secreto que crea TI en cada entorno (D-27). No viaja en la solución ni en estos archivos.

| Referencia | Conector | Conexión en BAC | La usa |
|---|---|---|---|
| `sanic_dbac_conr_dataverse` | Microsoft Dataverse | de la cuenta de servicio | F1, F2 |
| `sanic_dbac_conr_teams` | Microsoft Teams | de la cuenta de servicio | F2 |

## 3. Por entorno

| Momento | Qué | Cómo |
|---|---|---|
| **Una vez, antes del primer despliegue** | Cuenta de servicio con licencia y el rol `SR - DBAC - Sistema` · conexiones de Dataverse y Teams de esa cuenta · el host de pipelines con Dev de BAC como origen y Test y Prod como destino, con aprobación delegada (AL-09) · idioma base de cada entorno (`01` §7, pendiente) · auditoría encendida en el entorno | Lista de preparación que se le entrega a BAC, con casillas |
| **Una vez, después de la primera importación** | Fila de Secreto vigente, creada por TI con custodia dual (D-27) · roles asignados por usuario (E-14) · configuración de Entrega de tarjeta cargada y publicada con `PublicarConfiguracion` · perfil sin conexión publicado | Lista humana. La configuración, con el playbook de datos |
| **Automático después de cada importación** (`posdespliegue.py`) | Versión del ensamblado igual a la esperada · los 8 pasos registrados y activos, y ninguno de más · las 5 API presentes con su gate · las 12 variables con valor · exactamente **una** fila de Secreto vigente, **contándola sin leer el valor** · flujos activos y de la cuenta de servicio · ningún rol de DistriBAC con `prvBypassCustomPlugins` | Script. Cada comprobación compara en los dos sentidos: lo que falta y lo que sobra |
| **Humano después de cada importación que trae flujos nuevos o cambiados** | Encender F1 y después F2 · respaldo manual antes de Prod (AL-08) | Lista en el resumen del despliegue |

## 4. Antes del primer componente (E-07)

En el Dev del estudio, en este orden, y verificando cada borrado releyendo el entorno:

1. Apagar y borrar los flujos de la PoC, si quedó alguno.
2. Borrar la app canvas de la PoC y los perfiles sin conexión `DistriBAC PoC - Oficial` y los del spike.
3. Borrar los pasos y los ensamblados de la PoC, del spike C-01 y de S-ASG, y la Custom API `sanic_dbac_s1_Conciliar`.
4. Borrar los roles `SR - DBAC - Oficial PoC` y `SR - DBAC - Spike S2` (S-ASG).
5. Borrar las tablas `sanic_dbac_tbl_*`, `sanic_dbac_s1_*` y `sanic_dbac_s2_*`, y sus choices.
6. Borrar la solución `sanic_dbac_sol_poc`.
7. Comprobar que no queda **ningún** componente con prefijo `sanic_dbac_` ni rol `SR - DBAC -`.

Lo hace un script con lista explícita de lo que borra (no "todo lo que empiece con…"), que primero muestra la lista y pide confirmación. La evidencia de la PoC ya está en `poc/resultados/`.

## 5. Verificaciones abiertas

| # | Qué | Dónde |
|---|---|---|
| V-20 | El perfil sin conexión viaja en la solución como dependencia de la app y llega **publicado** al destino, o hay que publicarlo después de importar | Primera exportación del Corte A, importándola en un entorno de prueba del estudio |
| V-21 | BAC acepta el despliegue delegado con la cuenta de servicio como identidad (AL-09). Si no, `posdespliegue.py` reasigna flujos y referencias | Con BAC, antes del primer despliegue a Test |
| V-22 | Dónde corre el build y si hay host de pipelines (I9) | Con BAC |
