"""Solucion, tablas, columnas y relaciones de la PoC. Cada funcion devuelve una lista de hallazgos
[(componente, estado, detalle)] con estado en {creado, ya_existia, difiere, falta}. En modo solo_verificar no escribe nada."""
from modelo import *  # noqa: F401,F403


def asegurar_solucion(dv, escribir):
    r = []
    est, b, _ = dv.call("GET", f"publishers?$select=publisherid,customizationprefix&$filter=uniquename eq '{PUBLISHER}'")
    exigir(est, b, "leer publisher")
    if not b["value"]:
        raise RuntimeError(f"no existe el publisher {PUBLISHER}")
    pub = b["value"][0]
    if pub["customizationprefix"] != PREFIJO:
        raise RuntimeError("el publisher no tiene el prefijo esperado")
    est, b, _ = dv.call("GET", f"solutions?$select=solutionid,ismanaged,version,_publisherid_value&$filter=uniquename eq '{SOLUCION}'")
    exigir(est, b, "leer solucion")
    if b["value"]:
        s = b["value"][0]
        ok = s["_publisherid_value"] == pub["publisherid"] and not s["ismanaged"]
        r.append(("solucion " + SOLUCION, "ya_existia" if ok else "difiere", f"version {s['version']}, publisher correcto={ok}, unmanaged={not s['ismanaged']}"))
        return r
    if not escribir:
        return [("solucion " + SOLUCION, "falta", "no existe")]
    est, resp, _ = dv.call("POST", "solutions", {
        "uniquename": SOLUCION, "friendlyname": SOLUCION_NOMBRE, "version": SOLUCION_VERSION,
        "description": "Prueba de concepto tecnica DistriBAC (2026-006): canvas offline, fotos, perfil offline, plugin. Entorno de desarrollo.",
        "publisherid@odata.bind": f"/publishers({pub['publisherid']})"})
    exigir(est, resp, "crear solucion")
    return [("solucion " + SOLUCION, "creado", "unmanaged, publisher " + PUBLISHER)]


def leer_tabla(dv, t):
    est, b, _ = dv.call("GET", f"EntityDefinitions(LogicalName='{t}')?$select=LogicalName,MetadataId,EntitySetName,OwnershipType,IsAuditEnabled,"
                               "IsAvailableOffline,ChangeTrackingEnabled,PrimaryIdAttribute,PrimaryNameAttribute"
                               "&$expand=Attributes($select=LogicalName,AttributeType,AttributeTypeName,IsAuditEnabled,RequiredLevel)")
    if est == 404:
        return None
    exigir(est, b, f"leer tabla {t}")
    return b


def _poner_en_solucion(dv, t, md):
    # Las tablas creadas con el header MSCRM.SolutionUniqueName ya quedan en la solucion; se verifica igual.
    est, b, _ = dv.call("GET", f"solutioncomponents?$select=objectid&$filter=_solutionid_value eq {id_solucion(dv)} and objectid eq {md['MetadataId']}")
    exigir(est, b, "leer componentes")
    return bool(b["value"])


def asegurar_tablas(dv, escribir):
    r = []
    for t in TABLAS:
        md = leer_tabla(dv, t)
        if md is None:
            if not escribir:
                r.append((t, "falta", "la tabla no existe"))
                continue
            est, resp, _ = meta(dv, "POST", "EntityDefinitions", cuerpo_tabla(t))
            exigir(est, resp, f"crear tabla {t}")
            md = leer_tabla(dv, t)
            r.append((t, "creado", "tabla con sus columnas propias"))
        else:
            r.append((t, "ya_existia", "tabla presente"))
        # columnas
        existentes = {a["LogicalName"]: a for a in md["Attributes"]}
        for c in TABLAS_DEF[t]["columnas"]:
            n = c["SchemaName"]
            if n not in existentes:
                if not escribir:
                    r.append((f"{t}.{n}", "falta", "columna ausente"))
                    continue
                est, resp, _ = meta(dv, "POST", f"EntityDefinitions(LogicalName='{t}')/Attributes", c)
                exigir(est, resp, f"agregar columna {n}")
                r.append((f"{t}.{n}", "creado", "columna agregada a tabla existente"))
            else:
                esperado = c["AttributeType"]
                real = existentes[n]["AttributeType"]
                if esperado != real:
                    r.append((f"{t}.{n}", "difiere", f"tipo esperado {esperado}, real {real}"))
        # propiedades de tabla
        md = leer_tabla(dv, t) or md
        if md["OwnershipType"] != TABLAS_DEF[t]["propiedad"]:
            r.append((t, "difiere", f"propiedad {md['OwnershipType']}"))
        if not md.get("IsAvailableOffline") or not md.get("ChangeTrackingEnabled"):
            r.append((t, "difiere", f"offline={md.get('IsAvailableOffline')} changetracking={md.get('ChangeTrackingEnabled')}"))
        if not _poner_en_solucion(dv, t, md):
            if escribir:
                agregar_a_solucion(dv, md["MetadataId"], 1)
                r.append((t, "actualizado", "agregada a la solucion"))
            else:
                r.append((t, "falta", "la tabla no esta en la solucion"))
    return r


def asegurar_relaciones(dv, escribir):
    r = []
    for hija, col, padre, es, en, req in LOOKUPS:
        est, b, _ = dv.call("GET", f"EntityDefinitions(LogicalName='{hija}')/Attributes(LogicalName='{col}')?$select=LogicalName,AttributeType")
        if est == 200:
            r.append((f"{hija}.{col}", "ya_existia", f"lookup a {padre}"))
            continue
        if not escribir:
            r.append((f"{hija}.{col}", "falta", "lookup ausente"))
            continue
        est, resp, _ = meta(dv, "POST", "RelationshipDefinitions", cuerpo_lookup(hija, col, padre, es, en, req))
        exigir(est, resp, f"crear lookup {col}")
        r.append((f"{hija}.{col}", "creado", f"lookup a {padre}"))
    return r


def verificar_relaciones(dv):
    """Relee cada lookup: debe apuntar a la tabla correcta."""
    r = []
    for hija, col, padre, *_ in LOOKUPS:
        est, b, _ = dv.call("GET", f"EntityDefinitions(LogicalName='{hija}')/Attributes(LogicalName='{col}')/Microsoft.Dynamics.CRM.LookupAttributeMetadata?$select=Targets,LogicalName")
        if est != 200:
            r.append((f"{hija}.{col}", "falta", f"HTTP {est}"))
        elif b["Targets"] != [padre]:
            r.append((f"{hija}.{col}", "difiere", f"targets {b['Targets']}"))
        else:
            r.append((f"{hija}.{col}", "verificado", f"-> {padre}"))
    return r


def verificar_imagenes(dv):
    est, b, _ = dv.call("GET", f"EntityDefinitions(LogicalName='{T_EVENTO}')/Attributes/Microsoft.Dynamics.CRM.ImageAttributeMetadata?$select=LogicalName,MaxSizeInKB,CanStoreFullImage,IsPrimaryImage")
    if est == 404:
        return [(T_EVENTO, "falta", "la tabla no existe")]
    exigir(est, b, "leer imagenes")
    r = []
    for n in ("foto1", "foto2", "foto3"):
        a = [x for x in b["value"] if x["LogicalName"] == p("ev_" + n)]
        if not a:
            r.append((p("ev_" + n), "falta", "no es columna Image"))
        else:
            ok = a[0]["CanStoreFullImage"] and a[0]["MaxSizeInKB"] >= 10240
            r.append((p("ev_" + n), "verificado" if ok else "difiere", f"Image, CanStoreFullImage={a[0]['CanStoreFullImage']}, MaxSizeInKB={a[0]['MaxSizeInKB']}"))
    return r


def asegurar_imagenes(dv, escribir):
    """GOTCHA verificado (2026-12-08): al CREAR una columna Image por la Web API, `CanStoreFullImage` se ignora y queda en False
    (la columna guardaria solo la miniatura de 144x144). Hay que corregirla con un PUT de la definicion completa."""
    r = []
    for n in ("foto1", "foto2", "foto3"):
        col = p("ev_" + n)
        ruta = f"EntityDefinitions(LogicalName='{T_EVENTO}')/Attributes(LogicalName='{col}')/Microsoft.Dynamics.CRM.ImageAttributeMetadata"
        est, b, _ = dv.call("GET", ruta)
        if est == 404:
            continue
        exigir(est, b, "leer imagen")
        if b["CanStoreFullImage"]:
            continue
        if not escribir:
            r.append((col, "falta", "CanStoreFullImage=False"))
            continue
        mid = b["MetadataId"]
        b.pop("@odata.context", None)
        b["@odata.type"] = "Microsoft.Dynamics.CRM.ImageAttributeMetadata"
        b["CanStoreFullImage"] = True
        est, resp, _ = meta(dv, "PUT", f"EntityDefinitions(LogicalName='{T_EVENTO}')/Attributes({mid})", b, cabeceras={"MSCRM.MergeLabels": "true"})
        exigir(est, resp, f"corregir CanStoreFullImage de {col}")
        r.append((col, "actualizado", "CanStoreFullImage=True (la creacion lo deja en False)"))
    return r


def asegurar_nombres(dv, escribir):
    """El nombre visible plural (1033) es el nombre de la fuente de datos en Power Fx: se fija corto y sin signos ('DBAC Assignments')."""
    r = []
    for t in TABLAS:
        ruta = f"EntityDefinitions(LogicalName='{t}')"
        est, b, _ = dv.call("GET", ruta)
        if est != 200:
            continue
        actual = [l["Label"] for l in b["DisplayCollectionName"]["LocalizedLabels"] if l["LanguageCode"] == 1033]
        esperado = TABLAS_DEF[t]["plural_en"]
        if actual == [esperado]:
            continue
        if not escribir:
            r.append((t, "falta", f"nombre plural {actual} != {esperado}"))
            continue
        b.pop("@odata.context", None)
        b["DisplayCollectionName"] = etiqueta(TABLAS_DEF[t]["plural_es"], esperado)
        est, resp, _ = meta(dv, "PUT", ruta, b, cabeceras={"MSCRM.MergeLabels": "true"})
        exigir(est, resp, f"renombrar {t}")
        r.append((t, "actualizado", f"nombre plural -> {esperado}"))
    return r


def _en(label):
    return [l["Label"] for l in label["LocalizedLabels"] if l["LanguageCode"] == 1033]


def asegurar_etiquetas(dv, escribir):
    """El nombre visible (1033) de cada columna es el que Power Fx usa en la app: se fija igual a la definicion de modelo.py."""
    r = []
    esperados = []
    for t in TABLAS:
        d = TABLAS_DEF[t]
        for c in [d["primaria"]] + d["columnas"]:
            esperados.append((t, c["SchemaName"], c["DisplayName"]))
    for hija, col, padre, es, en, req in LOOKUPS:
        esperados.append((hija, col, etiqueta(es, en)))
    cambios = 0
    for t, col, label in esperados:
        ruta = f"EntityDefinitions(LogicalName='{t}')/Attributes(LogicalName='{col}')"
        est, b, _ = dv.call("GET", ruta)
        if est != 200:
            r.append((f"{t}.{col}", "falta", f"HTTP {est}"))
            continue
        if _en(b["DisplayName"]) == _en(label):
            continue
        if not escribir:
            r.append((f"{t}.{col}", "falta", f"nombre visible {_en(b['DisplayName'])} != {_en(label)}"))
            continue
        b.pop("@odata.context", None)
        b["DisplayName"] = label
        est, resp, _ = meta(dv, "PUT", f"EntityDefinitions(LogicalName='{t}')/Attributes({b['MetadataId']})", b, cabeceras={"MSCRM.MergeLabels": "true"})
        exigir(est, resp, f"nombre visible de {col}")
        cambios += 1
    if cambios:
        r.append(("nombres visibles de columnas", "actualizado", f"{cambios} columnas"))
    return r
