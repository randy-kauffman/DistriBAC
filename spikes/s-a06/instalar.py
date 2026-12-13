#!/usr/bin/env python3
"""Instala la parte de servidor del spike S-A06 en Dev (idempotente). Ultima linea: JSON {estado, componente, detalle}.

  1. Ensamblado Sanic.Dbac.SpikeA06 (firmado con la clave de la PoC) con el tipo Eco.
  2. Custom API global sanic_dbac_s6_Eco (accion, sin privilegio de ejecucion): contenido (String), bytesrespuesta (Integer, opcional)
     -> largotexto, bytes (Integer), sha256, respuesta (String).
Todo va a la solucion de la PoC (sanic_dbac_sol_poc), que se borra entera antes de construir (diseno/00 E-07).

Uso: python3 instalar.py [--solo-verificar]
"""
import base64
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
POC = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "poc", "herramientas")
sys.path.insert(0, POC)
from lib import exigir, salida, cliente, agregar_a_solucion, en_solucion, SOLUCION  # noqa: E402
from generar_snk import RUTA as SNK, token_de_archivo  # noqa: E402

PROYECTO = os.path.join(AQUI, "plugin", "Sanic.Dbac.SpikeA06")
DLL = os.path.join(PROYECTO, "bin", "Release", "net462", "Sanic.Dbac.SpikeA06.dll")
ENSAMBLADO = "Sanic.Dbac.SpikeA06"
TIPO = ENSAMBLADO + ".Eco"
API = "sanic_dbac_s6_Eco"
T_STRING, T_INT = 10, 7
ENTRADAS = [("contenido", T_STRING, False), ("bytesrespuesta", T_INT, True)]
SALIDAS = [("largotexto", T_INT), ("bytes", T_INT), ("sha256", T_STRING), ("respuesta", T_STRING)]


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
        exigir(est, c, "leer contenido")
        if c.get("content") != contenido and escribir:
            est, resp, _ = dv.call("PATCH", f"pluginassemblies({aid})", {"content": contenido})
            exigir(est, resp, "actualizar ensamblado")
            r.append((ENSAMBLADO, "actualizado", "contenido"))
        else:
            r.append((ENSAMBLADO, "ya_existia" if c.get("content") == contenido else "difiere", ""))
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
    est, resp, _ = dv.call("POST", "plugintypes", {"typename": TIPO, "name": TIPO, "friendlyname": "Eco",
                           "pluginassemblyid@odata.bind": f"/pluginassemblies({aid})"}, cabeceras={"Prefer": "return=representation"})
    exigir(est, resp, "registrar tipo")
    r.append((TIPO, "creado", ""))
    return resp["plugintypeid"]


def custom_api(dv, escribir, r, tipo_id):
    est, b, _ = dv.call("GET", f"customapis?$select=customapiid,_plugintypeid_value,executeprivilegename&$filter=uniquename eq '{API}'")
    exigir(est, b, "leer custom api")
    if b["value"]:
        x = b["value"][0]
        cid = x["customapiid"]
        ok = x["_plugintypeid_value"] == tipo_id and not x.get("executeprivilegename")
        r.append((API, "ya_existia" if ok else "difiere", ""))
    else:
        if not escribir or not tipo_id:
            r.append((API, "falta", "")); return
        est, resp, _ = dv.call("POST", "customapis", {
            "uniquename": API, "name": API, "displayname": "S6 Eco",
            "description": "Spike S-A06: mide el tamano de contenido que llega desde el PCF. Descartable.",
            "bindingtype": 0, "isfunction": False, "isprivate": False, "allowedcustomprocessingsteptype": 0,
            "PluginTypeId@odata.bind": f"/plugintypes({tipo_id})"}, solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear custom api")
        cid = resp["customapiid"]
        r.append((API, "creado", "global, accion"))
    for nombre, tipo, opcional in ENTRADAS:
        est, b, _ = dv.call("GET", f"customapirequestparameters?$select=type,isoptional&$filter=_customapiid_value eq {cid} and uniquename eq '{nombre}'")
        exigir(est, b, "leer parametro " + nombre)
        if b["value"]:
            p = b["value"][0]
            r.append((f"{API}.{nombre}", "ya_existia" if p["type"] == tipo and p["isoptional"] == opcional else "difiere", ""))
            continue
        if not escribir:
            r.append((f"{API}.{nombre}", "falta", "")); continue
        est, resp, _ = dv.call("POST", "customapirequestparameters", {"uniquename": nombre, "name": f"{API}.{nombre}", "displayname": nombre,
                               "type": tipo, "isoptional": opcional, "CustomAPIId@odata.bind": f"/customapis({cid})"}, solucion=SOLUCION)
        exigir(est, resp, "parametro " + nombre)
        r.append((f"{API}.{nombre}", "creado", "entrada"))
    for nombre, tipo in SALIDAS:
        est, b, _ = dv.call("GET", f"customapiresponseproperties?$select=type&$filter=_customapiid_value eq {cid} and uniquename eq '{nombre}'")
        exigir(est, b, "leer respuesta " + nombre)
        if b["value"]:
            r.append((f"{API}.{nombre}", "ya_existia" if b["value"][0]["type"] == tipo else "difiere", "")); continue
        if not escribir:
            r.append((f"{API}.{nombre}", "falta", "")); continue
        est, resp, _ = dv.call("POST", "customapiresponseproperties", {"uniquename": nombre, "name": f"{API}.{nombre}", "displayname": nombre,
                               "type": tipo, "CustomAPIId@odata.bind": f"/customapis({cid})"}, solucion=SOLUCION)
        exigir(est, resp, "respuesta " + nombre)
        r.append((f"{API}.{nombre}", "creado", "respuesta"))


def humo(dv, r):
    dato = base64.b64encode(b"hola,mundo\n").decode()
    est, b, _ = dv.call("POST", API, {"contenido": dato, "bytesrespuesta": 30})
    exigir(est, b, "humo")
    ok = b.get("bytes") == 11 and len(base64.b64decode(b.get("respuesta", ""))) == 30
    r.append((API + " (humo)", "verificado" if ok else "difiere", f"bytes={b.get('bytes')}"))


def main():
    escribir = "--solo-verificar" not in sys.argv
    dv = cliente()
    r = []
    try:
        tid = plugin(dv, escribir, r)
        custom_api(dv, escribir, r, tid)
        if tid:
            humo(dv, r)
    except Exception as e:  # noqa: BLE001
        for x in r:
            print(" | ".join(x))
        return salida("error", "spike S-A06", f"{type(e).__name__}: {str(e)[:600]}")
    for x in r:
        print(" | ".join(x))
    malos = [x for x in r if x[1] in ("falta", "difiere", "error")]
    return salida("error" if malos else "verificado", "spike S-A06", f"{len(r)} componentes, {len(malos)} con problemas")


if __name__ == "__main__":
    sys.exit(main())
