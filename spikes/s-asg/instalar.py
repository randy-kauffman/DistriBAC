#!/usr/bin/env python3
"""Instala el spike S-ASG en Dev (idempotente). Ultima linea: JSON {estado, componente, detalle}.

  1. Tablas sanic_dbac_s2_{padre, hijo, item, log}, todas de propiedad de usuario.
     hijo -> padre es PARENTAL (como Cliente -> Telefono); item -> padre es REFERENCIAL (como Asignacion -> Cliente).
  2. Ensamblado Sanic.Dbac.SpikeAsg (firmado con la clave de la PoC) y la sonda en 6 pasos PreOperation sincronos:
     Assign y Update(ownerid) sobre item, padre e hijo.
  3. Rol 'SR - DBAC - Spike S2' con privilegios Global sobre las 4 tablas, asignado a user11 y user12.
Todo va a la solucion de la PoC (sanic_dbac_sol_poc), que se borra entera antes de construir (diseno/00 E-07).

Uso: python3 instalar.py [--solo-verificar]
"""
import base64
import json
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
POC = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "poc", "herramientas")
sys.path.insert(0, POC)
from lib import meta, exigir, salida, cliente, agregar_a_solucion, en_solucion, etiqueta, SOLUCION  # noqa: E402
from modelo import texto, entero, R_NINGUNO  # noqa: E402
from generar_snk import RUTA as SNK, token_de_archivo  # noqa: E402

P = "sanic_dbac_s2_"
T_PADRE, T_HIJO, T_ITEM, T_LOG = P + "padre", P + "hijo", P + "item", P + "log"
TABLAS = [T_PADRE, T_HIJO, T_ITEM, T_LOG]
PROYECTO = os.path.join(AQUI, "plugin", "Sanic.Dbac.SpikeAsg")
DLL = os.path.join(PROYECTO, "bin", "Release", "net462", "Sanic.Dbac.SpikeAsg.dll")
ENSAMBLADO = "Sanic.Dbac.SpikeAsg"
TIPO = ENSAMBLADO + ".Sonda"
ROL = "SR - DBAC - Spike S2"
USUARIOS = ["user11@55xljh.onmicrosoft.com", "user12@55xljh.onmicrosoft.com"]

DEF = {
    T_PADRE: ("S2 Padre", "S2 Parent", [texto(P + "nombre", "Nombre", "Name", 100, primaria=True)]),
    T_HIJO: ("S2 Hijo", "S2 Child", [texto(P + "nombre", "Nombre", "Name", 100, primaria=True)]),
    T_ITEM: ("S2 Item", "S2 Item", [texto(P + "nombre", "Nombre", "Name", 100, primaria=True),
                                     texto(P + "modo", "Modo", "Mode", 50), texto(P + "nota", "Nota", "Note", 100)]),
    T_LOG: ("S2 Log", "S2 Log", [texto(P + "nombre", "Nombre", "Name", 100, primaria=True),
                                 texto(P + "mensaje", "Mensaje", "Message", 50), texto(P + "entidad", "Entidad", "Entity", 100),
                                 entero(P + "etapa", "Etapa", "Stage", 0, 100), entero(P + "profundidad", "Profundidad", "Depth", 0, 100),
                                 texto(P + "padremensaje", "Mensaje padre", "Parent Message", 50),
                                 texto(P + "padreentidad", "Entidad padre", "Parent Entity", 100),
                                 texto(P + "registro", "Registro", "Record", 50),
                                 texto(P + "nuevopropietario", "Nuevo propietario", "New Owner", 50),
                                 texto(P + "iniciador", "Iniciador", "Initiating User", 50),
                                 texto(P + "atributos", "Atributos", "Attributes", 500)]),
}
# (hija, columna, padre, parental)
LOOKUPS = [(T_HIJO, P + "padreid", T_PADRE, True), (T_ITEM, P + "padreid", T_PADRE, False)]


def leer_tabla(dv, t):
    est, b, _ = dv.call("GET", f"EntityDefinitions?$select=MetadataId,LogicalName&$filter=LogicalName eq '{t}'")
    exigir(est, b, "buscar " + t)
    if not b["value"]:
        return None
    mid = b["value"][0]["MetadataId"]
    est, b, _ = dv.call("GET", f"EntityDefinitions({mid})?$select=LogicalName,OwnershipType,EntitySetName"
                               "&$expand=Attributes($select=LogicalName)")
    exigir(est, b, "leer " + t)
    return b


def tablas(dv, escribir, r):
    for t in TABLAS:
        es, en, cols = DEF[t]
        b = leer_tabla(dv, t)
        if b is None:
            if not escribir:
                r.append((t, "falta", "")); continue
            cuerpo = {"@odata.type": "Microsoft.Dynamics.CRM.EntityMetadata", "SchemaName": t, "LogicalName": t,
                      "DisplayName": etiqueta(es, en), "DisplayCollectionName": etiqueta(es, en),
                      "Description": etiqueta("Spike S-ASG DistriBAC (2026-006). Descartable."), "OwnershipType": "UserOwned",
                      "HasActivities": False, "HasNotes": False, "IsActivity": False,
                      "IsAuditEnabled": {"Value": False, "CanBeChanged": True, "ManagedPropertyLogicalName": "canmodifyauditsettings"},
                      "Attributes": cols}
            est, resp, _ = meta(dv, "POST", "EntityDefinitions", cuerpo)
            exigir(est, resp, "crear " + t)
            r.append((t, "creado", "propiedad de usuario"))
            continue
        exigir(0 if b["OwnershipType"] == "UserOwned" else 999, {}, t + " no es de propiedad de usuario")
        tiene = {a["LogicalName"] for a in b["Attributes"]}
        for c in cols:
            if c["LogicalName"] not in tiene:
                if not escribir:
                    r.append((t + "." + c["LogicalName"], "falta", "")); continue
                est, resp, _ = meta(dv, "POST", f"EntityDefinitions(LogicalName='{t}')/Attributes", c)
                exigir(est, resp, "columna " + c["LogicalName"])
                r.append((t + "." + c["LogicalName"], "creado", ""))
        r.append((t, "ya_existia", ""))


def lookups(dv, escribir, r):
    for hija, col, padre, parental in LOOKUPS:
        nombre = f"sanic_dbac_s2_{padre.replace(P, '')}_{hija.replace(P, '')}"
        est, b, _ = dv.call("GET", f"RelationshipDefinitions/Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata"
                                   f"?$select=SchemaName,CascadeConfiguration&$filter=SchemaName eq '{nombre}'")
        exigir(est, b, "leer relacion")
        esperado = "Cascade" if parental else "NoCascade"
        if b["value"]:
            asg = b["value"][0]["CascadeConfiguration"]["Assign"]
            r.append((nombre, "ya_existia" if asg == esperado else "difiere", f"Assign={asg}"))
            continue
        if not escribir:
            r.append((nombre, "falta", "")); continue
        cascada = ({k: "Cascade" for k in ("Assign", "Delete", "Merge", "Reparent", "Share", "Unshare")} if parental else
                   {"Assign": "NoCascade", "Delete": "RemoveLink", "Merge": "NoCascade", "Reparent": "NoCascade",
                    "Share": "NoCascade", "Unshare": "NoCascade"})
        cascada["RollupView"] = "NoCascade"
        cuerpo = {"@odata.type": "Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata", "SchemaName": nombre,
                  "ReferencedEntity": padre, "ReferencingEntity": hija, "ReferencedAttribute": padre + "id",
                  "CascadeConfiguration": cascada,
                  "Lookup": {"@odata.type": "Microsoft.Dynamics.CRM.LookupAttributeMetadata", "AttributeType": "Lookup",
                             "AttributeTypeName": {"Value": "LookupType"}, "SchemaName": col, "LogicalName": col,
                             "RequiredLevel": {"Value": R_NINGUNO}, "DisplayName": etiqueta("Padre", "Parent"),
                             "Description": etiqueta("Padre", "Parent")}}
        est, resp, _ = meta(dv, "POST", "RelationshipDefinitions", cuerpo)
        exigir(est, resp, "crear relacion " + nombre)
        r.append((nombre, "creado", "parental" if parental else "referencial"))


def publicar(dv):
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
    if escribir and not en_solucion(dv, aid):
        agregar_a_solucion(dv, aid, 91)
    est, b, _ = dv.call("GET", f"plugintypes?$select=plugintypeid&$filter=typename eq '{TIPO}'")
    exigir(est, b, "leer tipo")
    if b["value"]:
        return b["value"][0]["plugintypeid"]
    if not escribir:
        r.append((TIPO, "falta", "")); return None
    est, resp, _ = dv.call("POST", "plugintypes", {"typename": TIPO, "name": TIPO, "friendlyname": "Sonda",
                           "pluginassemblyid@odata.bind": f"/pluginassemblies({aid})"}, cabeceras={"Prefer": "return=representation"})
    exigir(est, resp, "registrar tipo")
    r.append((TIPO, "creado", ""))
    return resp["plugintypeid"]


def pasos(dv, escribir, r, tid):
    msgs = {}
    for m in ("Assign", "Update"):
        est, b, _ = dv.call("GET", f"sdkmessages?$select=sdkmessageid&$filter=name eq '{m}'")
        exigir(est, b, "mensaje " + m)
        msgs[m] = b["value"][0]["sdkmessageid"]
    for t in (T_ITEM, T_PADRE, T_HIJO):
        for m in ("Assign", "Update"):
            nombre = f"S2 Sonda: {m} of {t}"
            est, b, _ = dv.call("GET", f"sdkmessageprocessingsteps?$select=sdkmessageprocessingstepid,stage,mode,filteringattributes,statecode"
                                       f"&$filter=name eq '{nombre}'")
            exigir(est, b, "leer paso")
            if b["value"]:
                s = b["value"][0]
                ok = s["stage"] == 20 and s["mode"] == 0 and s["statecode"] == 0 and (m == "Assign" or s["filteringattributes"] == "ownerid")
                r.append((nombre, "ya_existia" if ok else "difiere", f"etapa {s['stage']}, filtro {s['filteringattributes']}"))
                continue
            if not escribir:
                r.append((nombre, "falta", "")); continue
            est, b, _ = dv.call("GET", f"sdkmessagefilters?$select=sdkmessagefilterid&$filter=primaryobjecttypecode eq '{t}' "
                                       f"and _sdkmessageid_value eq {msgs[m]}")
            exigir(est, b, "filtro " + nombre)
            if not b["value"]:
                r.append((nombre, "error", "no existe filtro de mensaje para la tabla")); continue
            cuerpo = {"name": nombre, "stage": 20, "mode": 0, "rank": 1, "supporteddeployment": 0, "asyncautodelete": False,
                      "eventhandler_plugintype@odata.bind": f"/plugintypes({tid})",
                      "sdkmessageid@odata.bind": f"/sdkmessages({msgs[m]})",
                      "sdkmessagefilterid@odata.bind": f"/sdkmessagefilters({b['value'][0]['sdkmessagefilterid']})"}
            if m == "Update":
                cuerpo["filteringattributes"] = "ownerid"
            est, resp, _ = dv.call("POST", "sdkmessageprocessingsteps", cuerpo, solucion=SOLUCION,
                                   cabeceras={"Prefer": "return=representation"})
            exigir(est, resp, "crear " + nombre)
            agregar_a_solucion(dv, resp["sdkmessageprocessingstepid"], 92)
            r.append((nombre, "creado", "PreOperation sincrono"))


def rol(dv, escribir, r):
    est, b, _ = dv.call("GET", "businessunits?$select=businessunitid&$filter=_parentbusinessunitid_value eq null")
    exigir(est, b, "unidad raiz")
    bu = b["value"][0]["businessunitid"]
    est, b, _ = dv.call("GET", f"roles?$select=roleid&$filter=name eq '{ROL}' and _businessunitid_value eq {bu}")
    exigir(est, b, "leer rol")
    if b["value"]:
        rid = b["value"][0]["roleid"]
        r.append((ROL, "ya_existia", ""))
    else:
        if not escribir:
            r.append((ROL, "falta", "")); return
        est, resp, _ = dv.call("POST", "roles", {"name": ROL, "businessunitid@odata.bind": f"/businessunits({bu})"},
                               solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear rol")
        rid = resp["roleid"]
        r.append((ROL, "creado", ""))
    nombres = [f"prv{a}{t}" for t in TABLAS for a in ("Create", "Read", "Write", "Append", "AppendTo", "Assign")]
    filtro = " or ".join(f"name eq '{n}'" for n in nombres)
    est, b, _ = dv.call("GET", f"privileges?$select=privilegeid,name&$filter={filtro}")
    exigir(est, b, "privilegios")
    ids = {x["name"]: x["privilegeid"] for x in b["value"]}
    faltan_priv = [n for n in nombres if n not in ids]
    if faltan_priv:
        r.append((ROL, "error", f"privilegios inexistentes: {faltan_priv[:3]}")); return
    if escribir:
        est, resp, _ = dv.call("POST", f"roles({rid})/Microsoft.Dynamics.CRM.AddPrivilegesRole",
                               {"Privileges": [{"PrivilegeId": ids[n], "BusinessUnitId": bu, "Depth": "Global"} for n in nombres]})
        exigir(est, resp, "privilegios del rol")
    for upn in USUARIOS:
        est, b, _ = dv.call("GET", f"systemusers?$select=systemuserid,_businessunitid_value&$filter=domainname eq '{upn}'")
        exigir(est, b, "usuario " + upn)
        u = b["value"][0]
        # el rol se asigna en su copia de la unidad del usuario
        est, b, _ = dv.call("GET", f"roles?$select=roleid&$filter=name eq '{ROL}' and _businessunitid_value eq {u['_businessunitid_value']}")
        exigir(est, b, "rol en la unidad del usuario")
        rid_u = b["value"][0]["roleid"]
        est, b, _ = dv.call("GET", f"systemusers({u['systemuserid']})/systemuserroles_association?$select=roleid&$filter=roleid eq {rid_u}")
        exigir(est, b, "roles del usuario")
        if b["value"]:
            r.append((f"{ROL} -> {upn}", "ya_existia", "")); continue
        if not escribir:
            r.append((f"{ROL} -> {upn}", "falta", "")); continue
        est, resp, _ = dv.call("POST", f"systemusers({u['systemuserid']})/systemuserroles_association/$ref",
                               {"@odata.id": f"{dv.api}roles({rid_u})"})
        exigir(est, resp, "asignar rol a " + upn)
        r.append((f"{ROL} -> {upn}", "creado", ""))


def main():
    escribir = "--solo-verificar" not in sys.argv
    dv = cliente()
    r = []
    try:
        tablas(dv, escribir, r)
        lookups(dv, escribir, r)
        if escribir:
            publicar(dv)
        tid = plugin(dv, escribir, r)
        if tid:
            pasos(dv, escribir, r, tid)
        rol(dv, escribir, r)
    except Exception as e:  # noqa: BLE001
        for x in r:
            print(" | ".join(x))
        return salida("error", "spike S-ASG", f"{type(e).__name__}: {str(e)[:600]}")
    for x in r:
        print(" | ".join(x))
    malos = [x for x in r if x[1] in ("falta", "difiere", "error")]
    return salida("error" if malos else "verificado", "spike S-ASG", f"{len(r)} componentes, {len(malos)} con problemas")


if __name__ == "__main__":
    sys.exit(main())
