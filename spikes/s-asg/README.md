# Spike S-ASG DistriBAC (2026-006): qué dispara un cambio de propietario

Responde E-04, E-12 y E-13 de `diseno/00` y las verificaciones V-04 (`02`) y V-12 (`03`). Entorno: Dev `org36e60d9d`. Componentes `sanic_dbac_s2_*`, el ensamblado `Sanic.Dbac.SpikeAsg` y el rol `SR - DBAC - Spike S2`, todo dentro de la solución de la PoC: se borra con ella (E-07). Datos ficticios; dueños: user11 y user12.

| Archivo | Qué hace |
|---|---|
| `plugin/Sanic.Dbac.SpikeAsg/Sonda.cs` | Sonda en 6 pasos PreOperation (Assign y Update de `ownerid` sobre item, padre e hijo). Escribe un log por invocación y, según el modo del item, arrastra al hermano y al padre |
| `instalar.py` | Instala todo; idempotente, con `--solo-verificar` |
| `probar.py` | Escenarios E1 a E5. Resultado en `resultados-*.json` |

## Resultados del 2026-12-09 (`resultados-20261209-061236.json`)

| Escenario | Qué pasó |
|---|---|
| E1 `PATCH` de `ownerid` por la Web API | Se dispara **solo Update** (profundidad 1). **El paso sobre Assign no se dispara** |
| E2 `PATCH` de `ownerid` + otra columna | **Una sola** invocación de Update con las dos columnas. No se parte en dos (la partición de Learn es para tablas de propiedad de negocio) |
| E3 arrastre con `AssignRequest` anidado | Cada `AssignRequest` dispara Assign **y además** un Update hijo de ese Assign. El hermano y el padre cambian de dueño; los hijos del padre lo siguen por la cascada parental, que llega como **Update** de cada hijo |
| E4 arrastre con Update de `ownerid` anidado | Lo mismo con un solo Update por registro. La cascada también llega como Update |
| E5 la sonda arrastra y después lanza | HTTP 400 con el mensaje de la sonda. **Nada cambió de dueño y no quedó ni un log**: todo corre en una transacción |

La guarda contra la recursión (`SharedVariables` recorriendo `ParentContext`) funcionó: el arrastre anidado no volvió a arrastrar.

## Conclusiones para el diseño

1. **El paso `Reasignar` se registra sobre Update de Asignación con filtro `ownerid`, no sobre Assign.** Así lo ve igual por la Web API (que es lo que usa la model-driven) y por un `AssignRequest` del SDK. Registrarlo además en Assign lo haría correr dos veces con el SDK.
2. Dentro del plugin, el arrastre se hace con **Update de `ownerid`**: una invocación por registro, sin el par Assign + Update.
3. La cascada parental Cliente → Teléfono y Dirección funciona dentro de la misma transacción (V-12).
4. **Residual:** falta confirmar en la model-driven, con el diálogo Asignar de a una y en bloque, que también llega como Update. Se cierra en el primer set de aceptación de `Reasignar`, con una sesión de user11 en el navegador.
