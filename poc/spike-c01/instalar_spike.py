#!/usr/bin/env python3
"""Instala el spike C-01 en el entorno Dev de la PoC (idempotente). Ultima linea: JSON {estado, componente, detalle}.

  1. Tablas sanic_dbac_s1_* (8, propiedad de usuario), columnas, lookups (3 parentales) y la columna Image de Evidencia
     (unica del modelo, primaria, con imagen completa).
  2. Ensamblado Sanic.DistriBac.Spike + tipo Conciliar + Custom API sanic_dbac_s1_Conciliar (parametros y respuestas).
  3. Perfil sin conexion "DistriBAC Spike C01 - Oficial" con las 8 tablas de D-10, publicado (prueba I2b).

Uso: python3 instalar_spike.py [--solo-verificar]
"""
import base64
import json
import os
import subprocess
import sys
import time

from spike_modelo import *  # noqa: F401,F403
from lib import (meta, exigir, salida, cliente, agregar_a_solucion, en_solucion, SOLUCION)  # noqa: E402
from generar_snk import RUTA as SNK, token_de_archivo  # noqa: E402

PROYECTO = os.path.join(AQUI, "plugin", "Sanic.DistriBac.Spike")
DLL = os.path.join(PROYECTO, "bin", "Release", "net462", "Sanic.DistriBac.Spike.dll")
ENSAMBLADO = "Sanic.DistriBac.Spike"
TIPO = ENSAMBLADO + ".Conciliar"
API = "sanic_dbac_s1_Conciliar"
PERFIL = "DistriBAC Spike C01 - Oficial"
ENTRADAS = [("PresupuestoSegundos", 7), ("PlazoMinutos", 7)]
SALIDAS = [("Asignaciones", 7), ("Eventos", 7), ("Validados", 7), ("Revision", 7), ("Esperando", 7), ("Huellas", 7),
           ("BytesLeidos", 7), ("Milisegundos", 7), ("Cortado", 0)]


def _fetch(t, cond):
    return f'<fetch version="1.0" mapping="logical"><entity name="{t}"><filter type="and">{cond}</filter></entity></fetch>'


MIAS = '<condition attribute="ownerid" operator="eq-userid" />'
# D-10: 8 tablas, sin reglas de "filas relacionadas" (todo por propietario), configuracion aplanada "todas las filas",
# Evidencia solo para subir (filtro que no baja nada).
ITEMS = {
    T_ASIGNACION: (3, _fetch(T_ASIGNACION, MIAS + f'<condition attribute="{p("as_abierta")}" operator="eq" value="1" />')),
    T_CLIENTE: (3, _fetch(T_CLIENTE, MIAS)),
    T_TELEFONO: (3, _fetch(T_TELEFONO, MIAS)),
    T_DIRECCION: (3, _fetch(T_DIRECCION, MIAS)),
    T_HISTORIAL: (3, _fetch(T_HISTORIAL, MIAS + '<condition attribute="createdon" operator="last-x-days" value="14" />')),
    T_EVIDENCIA: (3, _fetch(T_EVIDENCIA, '<condition attribute="createdon" operator="lt" value="2000-01-01" />')),
    T_ACCIONDISP: (1, None),
    T_INCIDENCIA: (3, _fetch(T_INCIDENCIA, MIAS + '<condition attribute="createdon" operator="last-x-days" value="7" />')),
}


def leer_tabla(dv, t):
    """Por MetadataId: recien creada, la tabla aparece en la coleccion pero el GET por LogicalName da 404 un buen rato."""
    est, b, _ = dv.call("GET", f"EntityDefinitions?$select=MetadataId&$filter=LogicalName eq '{t}'")
    exigir(est, b, f"buscar tabla {t}")
    if not b["value"]:
        return None
    mid = b["value"][0]["MetadataId"]
    est, b, _ = dv.call("GET", f"EntityDefinitions({mid})?$select=LogicalName,MetadataId,EntitySetName,OwnershipType"
                               "&$expand=Attributes($select=LogicalName,AttributeType)")
    exigir(est, b, f"leer tabla {t}")
    return b


def tablas(dv, escribir, r):
    for t in TABLAS:
        md = leer_tabla(dv, t)
        if md is None:
            if not escribir:
                r.append((t, "falta", "")); continue
            cuerpo = cuerpo_tabla(t)
            img = [a for a in cuerpo["Attributes"] if a.get("AttributeTypeName", {}).get("Value") == "ImageType"]
            cuerpo["Attributes"] = [a for a in cuerpo["Attributes"] if a not in img]
            est, resp, _ = meta(dv, "POST", "EntityDefinitions", cuerpo, solucion=SOLUCION)
            exigir(est, resp, f"crear {t}")
            for _ in range(30):
                md = leer_tabla(dv, t)
                if md is not None:
                    break
                time.sleep(5)
            if md is None:
                raise RuntimeError(f"la tabla {t} no aparece en la metadata despues de crearla")
            r.append((t, "creado", "tabla"))
        existentes = {a["LogicalName"] for a in md["Attributes"]}
        for c in TABLAS_DEF[t]["columnas"]:
            if c["SchemaName"] in existentes:
                continue
            if not escribir:
                r.append((f"{t}.{c['SchemaName']}", "falta", "")); continue
            if c.get("AttributeTypeName", {}).get("Value") == "ImageType":
                c = dict(c, IsPrimaryImage=True)
            est, resp, _ = meta(dv, "POST", f"EntityDefinitions(LogicalName='{t}')/Attributes", c, solucion=SOLUCION)
            exigir(est, resp, f"columna {c['SchemaName']}")
            r.append((f"{t}.{c['SchemaName']}", "creado", c["AttributeType"]))


def lookups(dv, escribir, r):
    for hija, col, padre, es, en, parental in LOOKUPS:
        est, _, _ = dv.call("GET", f"EntityDefinitions(LogicalName='{hija}')/Attributes(LogicalName='{col}')?$select=LogicalName")
        if est == 200:
            continue
        if not escribir:
            r.append((f"{hija}.{col}", "falta", "")); continue
        est, resp, _ = meta(dv, "POST", "RelationshipDefinitions", cuerpo_lookup(hija, col, padre, es, en, parental), solucion=SOLUCION)
        exigir(est, resp, f"lookup {col}")
        r.append((f"{hija}.{col}", "creado", f"-> {padre}{' (parental)' if parental else ''}"))


def imagen_completa(dv, escribir, r):
    ruta = f"EntityDefinitions(LogicalName='{T_EVIDENCIA}')/Attributes(LogicalName='{COL_IMAGEN}')/Microsoft.Dynamics.CRM.ImageAttributeMetadata"
    est, b, _ = dv.call("GET", ruta)
    exigir(est, b, "leer imagen")
    if b["CanStoreFullImage"] and b["IsPrimaryImage"]:
        r.append((COL_IMAGEN, "verificado", f"CanStoreFullImage, primaria, MaxSizeInKB={b['MaxSizeInKB']}"))
        return
    if not escribir:
        r.append((COL_IMAGEN, "difiere", f"full={b['CanStoreFullImage']} primaria={b['IsPrimaryImage']}")); return
    mid = b["MetadataId"]
    b.pop("@odata.context", None)
    b["@odata.type"] = "Microsoft.Dynamics.CRM.ImageAttributeMetadata"
    b["CanStoreFullImage"] = True
    b["IsPrimaryImage"] = True
    est, resp, _ = meta(dv, "PUT", f"EntityDefinitions(LogicalName='{T_EVIDENCIA}')/Attributes({mid})", b, cabeceras={"MSCRM.MergeLabels": "true"})
    exigir(est, resp, "corregir imagen")
    r.append((COL_IMAGEN, "actualizado", "CanStoreFullImage=True, IsPrimaryImage=True"))


def publicar_tablas(dv):
    ents = "".join(f"<entity>{t}</entity>" for t in TABLAS)
    for i in range(30):
        est, resp, _ = dv.call("POST", "PublishXml", {"ParameterXml": f"<importexportxml><entities>{ents}</entities></importexportxml>"})
        if est == 429 and i < 29:
            time.sleep(10); continue
        exigir(est, resp, "PublishXml"); return


def plugin(dv, escribir, r):
    if escribir:
        res = subprocess.run(["dotnet", "build", "-c", "Release", f"-p:AssemblyOriginatorKeyFile={SNK}", "-nologo", "-v", "q"],
                             cwd=PROYECTO, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError("compilacion:\n" + (res.stdout + res.stderr)[-1500:])
    contenido = base64.b64encode(open(DLL, "rb").read()).decode()
    est, b, _ = dv.call("GET", f"pluginassemblies?$select=pluginassemblyid&$filter=name eq '{ENSAMBLADO}'")
    exigir(est, b, "leer ensamblado")
    if b["value"]:
        aid = b["value"][0]["pluginassemblyid"]
        est, c, _ = dv.call("GET", f"pluginassemblies({aid})?$select=content")
        if c.get("content") != contenido and escribir:
            est, resp, _ = dv.call("PATCH", f"pluginassemblies({aid})", {"content": contenido})
            exigir(est, resp, "actualizar ensamblado")
            r.append((ENSAMBLADO, "actualizado", "contenido"))
        else:
            r.append((ENSAMBLADO, "ya_existia", ""))
    else:
        if not escribir:
            r.append((ENSAMBLADO, "falta", "")); return None
        est, resp, _ = dv.call("POST", "pluginassemblies", {"name": ENSAMBLADO, "content": contenido, "isolationmode": 2, "sourcetype": 0,
                               "version": "1.0.0.0", "culture": "neutral", "publickeytoken": token_de_archivo()},
                               solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "registrar ensamblado")
        aid = resp["pluginassemblyid"]
        r.append((ENSAMBLADO, "creado", "sandbox"))
    if not en_solucion(dv, aid) and escribir:
        agregar_a_solucion(dv, aid, 91)
    est, b, _ = dv.call("GET", f"plugintypes?$select=plugintypeid&$filter=typename eq '{TIPO}'")
    exigir(est, b, "leer tipo")
    if b["value"]:
        return b["value"][0]["plugintypeid"]
    if not escribir:
        r.append((TIPO, "falta", "")); return None
    est, resp, _ = dv.call("POST", "plugintypes", {"typename": TIPO, "name": TIPO, "friendlyname": "Conciliar",
                           "pluginassemblyid@odata.bind": f"/pluginassemblies({aid})"}, cabeceras={"Prefer": "return=representation"})
    exigir(est, resp, "registrar tipo")
    r.append((TIPO, "creado", "tipo de plugin"))
    return resp["plugintypeid"]


def custom_api(dv, escribir, r, tipo_id):
    est, b, _ = dv.call("GET", f"customapis?$select=customapiid,_plugintypeid_value&$filter=uniquename eq '{API}'")
    exigir(est, b, "leer custom api")
    if b["value"]:
        cid = b["value"][0]["customapiid"]
        r.append((API, "ya_existia", ""))
    else:
        if not escribir or not tipo_id:
            r.append((API, "falta", "")); return
        est, resp, _ = dv.call("POST", "customapis", {
            "uniquename": API, "name": API, "displayname": "S1 Conciliar",
            "description": "Spike C-01: conciliacion de evidencias y eventos (D-07, D-29).",
            "bindingtype": 0, "isfunction": False, "isprivate": False, "allowedcustomprocessingsteptype": 0,
            "PluginTypeId@odata.bind": f"/plugintypes({tipo_id})"}, solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear custom api")
        cid = resp["customapiid"]
        r.append((API, "creado", "global, accion"))
    for nombre, tipo in ENTRADAS:
        est, b, _ = dv.call("GET", f"customapirequestparameters?$select=uniquename&$filter=_customapiid_value eq {cid} and uniquename eq '{nombre}'")
        if b.get("value"):
            continue
        if escribir:
            est, resp, _ = dv.call("POST", "customapirequestparameters", {"uniquename": nombre, "name": f"{API}.{nombre}", "displayname": nombre,
                                   "type": tipo, "isoptional": True, "CustomAPIId@odata.bind": f"/customapis({cid})"}, solucion=SOLUCION)
            exigir(est, resp, "parametro " + nombre)
            r.append((f"{API}.{nombre}", "creado", "entrada"))
    for nombre, tipo in SALIDAS:
        est, b, _ = dv.call("GET", f"customapiresponseproperties?$select=uniquename&$filter=_customapiid_value eq {cid} and uniquename eq '{nombre}'")
        if b.get("value"):
            continue
        if escribir:
            est, resp, _ = dv.call("POST", "customapiresponseproperties", {"uniquename": nombre, "name": f"{API}.{nombre}", "displayname": nombre,
                                   "type": tipo, "CustomAPIId@odata.bind": f"/customapis({cid})"}, solucion=SOLUCION)
            exigir(est, resp, "respuesta " + nombre)
            r.append((f"{API}.{nombre}", "creado", "respuesta"))


def perfil(dv, escribir, r):
    est, b, _ = dv.call("GET", f"mobileofflineprofiles?$select=mobileofflineprofileid&$filter=name eq '{PERFIL}'")
    exigir(est, b, "leer perfil")
    if b["value"]:
        pid = b["value"][0]["mobileofflineprofileid"]
    elif escribir:
        est, resp, _ = dv.call("POST", "mobileofflineprofiles", {"name": PERFIL, "description": "Spike C-01 DistriBAC: perfil real de D-10 (8 tablas)."},
                               cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear perfil")
        pid = resp["mobileofflineprofileid"]
        r.append((PERFIL, "creado", pid))
    else:
        r.append((PERFIL, "falta", "")); return
    est, b, _ = dv.call("GET", "mobileofflineprofileitems?$select=mobileofflineprofileitemid,selectedentitytypecode,recorddistributioncriteria,"
                               f"profileitementityfilter&$filter=_regardingobjectid_value eq {pid}")
    exigir(est, b, "items")
    tiene = {i["selectedentitytypecode"]: i for i in b["value"]}
    cambio = False
    for t, (crit, fx) in ITEMS.items():
        act = tiene.get(t)
        if act and act["recorddistributioncriteria"] == crit and (act.get("profileitementityfilter") or None) == fx:
            continue
        if not escribir:
            r.append((f"item {t}", "falta", "")); continue
        cuerpo = {"recorddistributioncriteria": crit, "profileitementityfilter": fx}
        if act:
            est, resp, _ = dv.call("PATCH", f"mobileofflineprofileitems({act['mobileofflineprofileitemid']})", cuerpo)
        else:
            est, resp, _ = dv.call("POST", "mobileofflineprofileitems", {"name": t, "selectedentitytypecode": t, **cuerpo,
                                   "regardingobjectid@odata.bind": f"/mobileofflineprofiles({pid})"})
        exigir(est, resp, f"item {t}")
        cambio = True
        r.append((f"item {t}", "creado" if not act else "actualizado", f"criterio {crit}"))
    if escribir and cambio:
        est, resp, _ = dv.call("POST", "PublishXml", {"ParameterXml": f"<importexportxml><mobileofflineprofiles><mobileofflineprofile>{pid}"
                                                                      "</mobileofflineprofile></mobileofflineprofiles></importexportxml>"})
        r.append(("publicacion del perfil", "verificado" if est < 300 else "difiere", f"HTTP {est} {str(resp)[:300] if est >= 300 else ''}"))
    if escribir and not en_solucion(dv, pid):
        agregar_a_solucion(dv, pid, 161)
    return pid


def main():
    solo = "--solo-verificar" in sys.argv
    dv = cliente()
    r = []
    try:
        tablas(dv, not solo, r)
        lookups(dv, not solo, r)
        imagen_completa(dv, not solo, r)
        if not solo:
            publicar_tablas(dv)
        tid = plugin(dv, not solo, r)
        custom_api(dv, not solo, r, tid)
        perfil(dv, not solo, r)
    except Exception as e:  # noqa: BLE001
        for x in r:
            print(json.dumps(x, ensure_ascii=False))
        return salida("error", "spike-c01", str(e)[:900])
    for x in r:
        print(json.dumps(x, ensure_ascii=False))
    malos = [x for x in r if x[1] in ("falta", "difiere")]
    return salida("verificado" if not malos else "difiere", "spike-c01", f"{len(r)} hallazgos, {len(malos)} pendientes")


if __name__ == "__main__":
    sys.exit(main())
