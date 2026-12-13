"""Compila (si hace falta), registra el ensamblado Sanic.DistriBac.Plugins y sus dos pasos, y verifica releyendolos.

Pasos:
  ValidarEvento  PreOperation  sincrono  Create de sanic_dbac_tbl_evento   configuracion "modo=rechazar;fotos=1"
  AplicarEvento  PostOperation sincrono  Create de sanic_dbac_tbl_evento
El ensamblado es sandbox (isolationmode 2), en la base de datos, y va a la solucion de la PoC.
Nota: la compilacion es el artefacto de despliegue (el .dll hay que subirlo), no una verificacion posterior a un cambio.
"""
import base64
import hashlib
import os
import subprocess

from lib import *  # noqa: F401,F403
from generar_snk import RUTA as SNK, token_de_archivo

RAIZ = os.path.dirname(AQUI)
PROYECTO = os.path.join(RAIZ, "plugin", "Sanic.DistriBac.Plugins")
DLL = os.path.join(PROYECTO, "bin", "Release", "net462", "Sanic.DistriBac.Plugins.dll")
ETAPA_PRE, ETAPA_POST, SINCRONO = 20, 40, 0
CONFIG_POR_DEFECTO = "modo=rechazar;fotos=1"
NS = ENSAMBLADO + "."
PASOS = [
    dict(tipo=NS + "ValidarEvento", etapa=ETAPA_PRE, config=CONFIG_POR_DEFECTO,
         desc="Rechaza el evento si la asignacion fue reasignada o si falta un requisito obligatorio (modo rechazar|marcar en la configuracion)"),
    dict(tipo=NS + "AplicarEvento", etapa=ETAPA_POST, config=None,
         desc="Mueve la asignacion a la etapa destino de la accion cuando el evento queda Aceptado"),
    dict(tipo=NS + "CompletarFotos", etapa=ETAPA_POST, config=None, mensaje="Update", filtro="sanic_dbac_ev_foto1,sanic_dbac_ev_foto2,sanic_dbac_ev_foto3",
         desc="Cuando llegan las fotos (Update), acepta o rechaza el evento Pendiente segun las fotos obligatorias"),
]
for _p in PASOS:
    _p.setdefault("mensaje", "Create")
    _p["nombre"] = f"{_p['tipo']}: {_p['mensaje']} of {T_EVENTO}"


def _fuentes_mas_nuevas():
    if not os.path.exists(DLL):
        return True
    t = os.path.getmtime(DLL)
    for r, _, fs in os.walk(PROYECTO):
        if os.sep + "bin" in r or os.sep + "obj" in r:
            continue
        for f in fs:
            if f.endswith((".cs", ".csproj")) and os.path.getmtime(os.path.join(r, f)) > t:
                return True
    return False


def compilar():
    if not os.path.exists(SNK):
        raise RuntimeError("falta la clave de firma: correr herramientas/generar_snk.py")
    r = subprocess.run(["dotnet", "build", "-c", "Release", f"-p:AssemblyOriginatorKeyFile={SNK}", "-nologo", "-v", "q"],
                       cwd=PROYECTO, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("fallo la compilacion del plugin:\n" + (r.stdout + r.stderr)[-1500:])


def asegurar_plugin(dv, escribir):
    r = []
    if escribir and _fuentes_mas_nuevas():
        compilar()
        r.append(("dll", "actualizado", "compilada en Release, firmada"))
    if not os.path.exists(DLL):
        return [("dll", "falta", "no esta compilada (correr sin --solo-verificar)")]
    token = token_de_archivo()
    contenido = base64.b64encode(open(DLL, "rb").read()).decode()
    huella = hashlib.sha256(open(DLL, "rb").read()).hexdigest()[:12]
    est, b, _ = dv.call("GET", f"pluginassemblies?$select=pluginassemblyid,version,publickeytoken,isolationmode,sourcetype&$filter=name eq '{ENSAMBLADO}'")
    exigir(est, b, "leer ensamblado")
    aid = None
    if b["value"]:
        a = b["value"][0]
        aid = a["pluginassemblyid"]
        if a["publickeytoken"] and a["publickeytoken"].lower() != token.lower():
            raise RuntimeError("la clave de firma no coincide con la registrada: usar el mismo .snk")
        r.append((f"ensamblado {ENSAMBLADO}", "ya_existia", f"version {a['version']}, token {a['publickeytoken']}, aislamiento {a['isolationmode']}"))
        # contenido actual vs dll local (se compara el contenido descargado)
        est, c, _ = dv.call("GET", f"pluginassemblies({aid})?$select=content")
        igual = est == 200 and c.get("content") == contenido
        if not igual and escribir:
            est, resp, _ = dv.call("PATCH", f"pluginassemblies({aid})", {"content": contenido})
            exigir(est, resp, "actualizar contenido")
            r.append((f"ensamblado {ENSAMBLADO}", "actualizado", f"contenido {huella}"))
        elif not igual:
            r.append((f"ensamblado {ENSAMBLADO}", "difiere", "el contenido registrado no es el de la dll local"))
    else:
        if not escribir:
            return r + [(f"ensamblado {ENSAMBLADO}", "falta", "no registrado")]
        est, resp, _ = dv.call("POST", "pluginassemblies", {
            "name": ENSAMBLADO, "content": contenido, "isolationmode": 2, "sourcetype": 0, "version": "1.0.0.0",
            "culture": "neutral", "publickeytoken": token}, solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "registrar ensamblado")
        aid = resp["pluginassemblyid"]
        r.append((f"ensamblado {ENSAMBLADO}", "creado", f"sandbox, token {token}, contenido {huella}"))
    if not en_solucion(dv, aid):
        if escribir:
            agregar_a_solucion(dv, aid, 91)
        else:
            r.append((f"ensamblado {ENSAMBLADO}", "falta", "no esta en la solucion"))
    # tipos de plugin
    est, b, _ = dv.call("GET", f"plugintypes?$select=plugintypeid,typename&$filter=_pluginassemblyid_value eq {aid}")
    exigir(est, b, "leer tipos")
    tipos = {t["typename"]: t["plugintypeid"] for t in b["value"]}
    for ps in PASOS:
        if ps["tipo"] not in tipos and escribir:
            # Dataverse NO crea solo los tipos al subir el ensamblado por la Web API: se registran a mano.
            est, resp, _ = dv.call("POST", "plugintypes", {"typename": ps["tipo"], "name": ps["tipo"], "friendlyname": ps["tipo"].split(".")[-1],
                                   "pluginassemblyid@odata.bind": f"/pluginassemblies({aid})"}, cabeceras={"Prefer": "return=representation"})
            exigir(est, resp, "registrar tipo " + ps["tipo"])
            tipos[ps["tipo"]] = resp["plugintypeid"]
            r.append((ps["tipo"], "creado", "tipo de plugin registrado"))
    mensajes = {}
    for m in ("Create", "Update"):
        est, b, _ = dv.call("GET", f"sdkmessages?$select=sdkmessageid&$filter=name eq '{m}'")
        msg = b["value"][0]["sdkmessageid"]
        est, b, _ = dv.call("GET", f"sdkmessagefilters?$select=sdkmessagefilterid&$filter=primaryobjecttypecode eq '{T_EVENTO}' and _sdkmessageid_value eq {msg}")
        exigir(est, b, "filtro de mensaje")
        mensajes[m] = (msg, b["value"][0]["sdkmessagefilterid"])
    for ps in PASOS:
        msg, flt = mensajes[ps["mensaje"]]
        tid = tipos.get(ps["tipo"])
        if not tid:
            r.append((ps["nombre"], "falta", "el ensamblado no trae el tipo " + ps["tipo"]))
            continue
        est, b, _ = dv.call("GET", "sdkmessageprocessingsteps?$select=sdkmessageprocessingstepid,stage,mode,statecode,configuration,rank,"
                                   f"_sdkmessagefilterid_value&$filter=_eventhandler_value eq {tid}")
        exigir(est, b, "leer pasos")
        sid = None
        if b["value"]:
            s = b["value"][0]
            sid = s["sdkmessageprocessingstepid"]
            mal = [k for k, v in (("stage", ETAPA_PRE if ps["etapa"] == ETAPA_PRE else ETAPA_POST), ("mode", SINCRONO)) if s[k] != v]
            if s["_sdkmessagefilterid_value"] != flt:
                mal.append("filtro")
            if s["statecode"] != 0:
                if escribir:
                    dv.call("PATCH", f"sdkmessageprocessingsteps({sid})", {"statecode": 0, "statuscode": 1})
                    r.append((ps["nombre"], "actualizado", "activado"))
                else:
                    mal.append("desactivado")
            if ps["config"] and (s.get("configuration") or "") == "" and escribir:
                dv.call("PATCH", f"sdkmessageprocessingsteps({sid})", {"configuration": ps["config"]})
                r.append((ps["nombre"], "actualizado", "configuracion por defecto " + ps["config"]))
            r.append((ps["nombre"], "difiere" if mal else "ya_existia", ("difiere: " + ",".join(mal)) if mal else "etapa/modo/filtro correctos"))
        elif escribir:
            est, resp, _ = dv.call("POST", "sdkmessageprocessingsteps", {
                "name": ps["nombre"], "description": ps["desc"], "stage": ps["etapa"], "mode": SINCRONO, "rank": 1,
                "supporteddeployment": 0, "asyncautodelete": False,
                **({"configuration": ps["config"]} if ps["config"] else {}),
                **({"filteringattributes": ps["filtro"]} if ps.get("filtro") else {}),
                "eventhandler_plugintype@odata.bind": f"/plugintypes({tid})",
                "sdkmessageid@odata.bind": f"/sdkmessages({msg})",
                "sdkmessagefilterid@odata.bind": f"/sdkmessagefilters({flt})"},
                solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
            exigir(est, resp, "crear paso")
            sid = resp["sdkmessageprocessingstepid"]
            r.append((ps["nombre"], "creado", "sincrono"))
        else:
            r.append((ps["nombre"], "falta", "paso no registrado"))
        if sid and not en_solucion(dv, sid):
            if escribir:
                agregar_a_solucion(dv, sid, 92)
            else:
                r.append((ps["nombre"], "falta", "no esta en la solucion"))
    # relectura final
    est, b, _ = dv.call("GET", "sdkmessageprocessingsteps?$select=name,stage,mode,statecode,configuration"
                               f"&$filter=startswith(name,'{NS}')")
    exigir(est, b, "relectura de pasos")
    for s in b["value"]:
        r.append((s["name"] + " (relectura)", "verificado", f"etapa {s['stage']}, modo {s['mode']}, activo={s['statecode'] == 0}, configuracion='{s.get('configuration')}'"))
    return r
