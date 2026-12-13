# S-A06: armar la página personalizada (pasos manuales)

Tiempo: 10 a 15 minutos. Todo lo demás (Custom API, PCF, permisos de user11 y la medición) ya está hecho o lo hace Claude.

Cuenta: entrá con una cuenta **maker** del estudio, no como user11.
Entorno: el Dev del estudio (`org36e60d9d`).

Las fórmulas están escritas con separadores en inglés (`,` entre argumentos y `;` para encadenar).
Si tu Studio está en español, el separador de argumentos es `;` y el de encadenar es `;;`. En ese caso, cambialos al pegar.

## 1. Crear la app model-driven

1. En [make.powerapps.com](https://make.powerapps.com), elegí el entorno Dev del estudio y abrí **Soluciones → DistriBAC PoC (2026-006)**.
2. **Nuevo → App → App basada en modelo**.
   - Nombre: `S6 Spike carga`.
   - **Crear**.

## 2. Crear la página personalizada

1. En el diseñador de la app: **+ Agregar página → Página personalizada → Siguiente**.
2. Elegí **Crear una nueva página personalizada**.
   - Nombre: `S6 Carga`.
   - Dejá marcado **Mostrar en la navegación**.
   - **Agregar**. Se abre Power Apps Studio.

## 3. Agregar el PCF

1. En Studio: **Insertar → Obtener más componentes**, abajo de todo. Pestaña **Código**.
2. Elegí **S6 Carga de archivo** y tocá **Importar**.
3. **Insertar → Componentes de código → S6 Carga de archivo**.
4. Renombrá el control a `Carga`.
   - Ancho: `600`.
   - Alto: `260`.
5. En las propiedades de `Carga`:

| Propiedad | Valor |
|---|---|
| `descarga` | `varB.respuesta` |
| `descargaNombre` | `"respuesta-b.txt"` |

Hasta que exista la variable, `varB.respuesta` puede mostrar un error: es normal, desaparece en el paso 5.

## 4. Agregar el objeto Environment

1. **Datos → Agregar datos**. Buscá `Environment` y agregalo.

## 5. Botón y etiqueta del camino B

1. **Insertar → Botón**.
   - Nombre: `BotonB`.
   - Texto: `"Enviar por camino B (Power Fx)"`.
   - Ubicalo debajo de `Carga`.
2. En `OnSelect` de `BotonB`, pegá:

```
Set(varInicioB, Now());
Set(varEstadoB, "enviando");
IfError(
    Set(varB, Environment.sanic_dbac_s6_Eco({contenido: Carga.contenido, bytesrespuesta: 2048}));
    Set(varEstadoB, "ok bytes=" & Text(varB.bytes) & " ms=" & Text(DateDiff(varInicioB, Now(), TimeUnit.Milliseconds))),
    Set(varEstadoB, "error ms=" & Text(DateDiff(varInicioB, Now(), TimeUnit.Milliseconds)) & " " & FirstError.Message)
)
```

3. **Insertar → Etiqueta**.
   - Nombre: `EtiquetaB`.
   - Texto: `varEstadoB`.
   - Ancho: `600`.
   - Debajo del botón.

## 6. Guardar y publicar

1. En Studio: **Guardar**, después **Publicar**. Cerrá Studio.
2. En el diseñador de la app: **Guardar**, después **Publicar**.

## 7. Avisarle a Claude

Escribí "listo". Claude:
1. Le da acceso a user11 a la app.
2. La abre sin ventana como user11.
3. Mide los dos caminos y la descarga con archivos de 100 KB a 30 MB.
