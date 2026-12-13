"""Rol de seguridad 'SR - DBAC - Oficial PoC'.

Base: copia los privilegios del rol 'Basic User' de la unidad de negocio raiz (leidos del entorno en el momento; asi el usuario puede
abrir Power Apps Mobile, leer su Sync Error, etc.) y suma/pisa los de la PoC:
  - Configuracion (tipo, etapa, accion, requisito): lectura a nivel organizacion + Append/AppendTo (para poder apuntar lookups a ellas).
  - Asignacion y evento: CRUD solo propios (Basic) + Append/AppendTo.
  - prvReadMobileOfflineProfile (Global): sin esto el telefono falla con "No tiene permiso para descargar actualizaciones"
    (commit 53f65a2 de cobranza-movil). prvReadSyncError (Basic): ver los rechazos de sincronizacion propios.
"""
from lib import *  # noqa: F401,F403

PROFUNDIDAD = ("Basic", "Local", "Deep", "Global")
CONFIG_PRIV = {"Read": "Global", "Append": "Global", "AppendTo": "Global"}
PROPIO_PRIV = {"Create": "Basic", "Read": "Basic", "Write": "Basic", "Delete": "Basic", "Append": "Basic", "AppendTo": "Basic"}
OTROS = {"prvReadMobileOfflineProfile": "Global", "prvReadSyncError": "Basic"}


def _priv_ids(dv, nombres):
    out = {}
    nombres = list(nombres)
    for i in range(0, len(nombres), 30):
        filtro = " or ".join(f"name eq '{n}'" for n in nombres[i:i + 30])
        est, b, _ = dv.call("GET", f"privileges?$select=name,privilegeid&$filter={filtro}")
        exigir(est, b, "leer privilegios")
        out.update({x["name"]: x["privilegeid"] for x in b["value"]})
    faltan = [n for n in nombres if n not in out]
    if faltan:
        raise RuntimeError(f"privilegios inexistentes: {faltan}")
    return out


def deseados():
    d = {}
    for t in TABLAS_CONFIG:
        for acc, prof in CONFIG_PRIV.items():
            d[f"prv{acc}{t}"] = prof
    for t in (T_ASIGNACION, T_EVENTO):
        for acc, prof in PROPIO_PRIV.items():
            d[f"prv{acc}{t}"] = prof
    d.update(OTROS)
    return d


def _raiz(dv):
    est, b, _ = dv.call("GET", "businessunits?$select=businessunitid&$filter=parentbusinessunitid eq null")
    exigir(est, b, "unidad raiz")
    return b["value"][0]["businessunitid"]


def _rol(dv, nombre, bu=None):
    f = f"name eq '{nombre}'" + (f" and _businessunitid_value eq {bu}" if bu else "")
    est, b, _ = dv.call("GET", f"roles?$select=roleid,name,_businessunitid_value&$filter={f}")
    exigir(est, b, "leer rol")
    return b["value"][0]["roleid"] if b["value"] else None


def privilegios_rol(dv, rid):
    est, b, _ = dv.call("GET", f"RetrieveRolePrivilegesRole(RoleId={rid})")
    exigir(est, b, "privilegios del rol")
    return {x["PrivilegeId"]: x["Depth"] for x in b["RolePrivileges"]}


def asegurar_rol(dv, escribir):
    r = []
    bu = _raiz(dv)
    rid = _rol(dv, ROL, bu)
    if rid is None:
        if not escribir:
            return [(ROL, "falta", "el rol no existe")]
        est, resp, _ = dv.call("POST", "roles", {"name": ROL, "businessunitid@odata.bind": f"/businessunits({bu})"},
                               solucion=SOLUCION, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear rol")
        rid = resp["roleid"]
        r.append((ROL, "creado", "en la unidad de negocio raiz"))
        # privilegios base
        base = _rol(dv, "Basic User", bu)
        privs = privilegios_rol(dv, base)
        est, resp, _ = dv.call("POST", f"roles({rid})/Microsoft.Dynamics.CRM.AddPrivilegesRole",
                               {"Privileges": [{"PrivilegeId": k, "BusinessUnitId": bu, "Depth": v} for k, v in privs.items()]})
        exigir(est, resp, "copiar privilegios de Basic User")
        r.append((ROL + " / base", "creado", f"{len(privs)} privilegios copiados de Basic User"))
    else:
        r.append((ROL, "ya_existia", ""))
    # privilegios de la PoC
    ids = _priv_ids(dv, deseados())
    actuales = privilegios_rol(dv, rid)
    faltan = {n: prof for n, prof in deseados().items() if actuales.get(ids[n]) != prof}
    if faltan:
        if escribir:
            est, resp, _ = dv.call("POST", f"roles({rid})/Microsoft.Dynamics.CRM.AddPrivilegesRole",
                                   {"Privileges": [{"PrivilegeId": ids[n], "BusinessUnitId": bu, "Depth": prof} for n, prof in faltan.items()]})
            exigir(est, resp, "agregar privilegios de la PoC")
            r.append((ROL + " / privilegios PoC", "actualizado", f"{len(faltan)} privilegios fijados"))
        else:
            r.append((ROL + " / privilegios PoC", "falta", f"{len(faltan)} sin la profundidad esperada: {sorted(faltan)[:4]}..."))
    # relectura: cada privilegio deseado con su profundidad
    actuales = privilegios_rol(dv, rid)
    mal = [n for n, prof in deseados().items() if actuales.get(ids[n]) != prof]
    r.append((ROL + " / verificacion", "verificado" if not mal else "difiere",
              f"{len(deseados())} privilegios de la PoC releidos; fuera de lugar: {mal}"))
    # lo que el rol NO debe tener: privilegios de las tablas de configuracion para escribir
    prohibidos = [f"prv{a}{t}" for t in TABLAS_CONFIG for a in ("Create", "Write", "Delete")]
    pid = _priv_ids(dv, prohibidos)
    de_mas = [n for n in prohibidos if pid[n] in actuales]
    r.append((ROL + " / sin escritura de configuracion", "verificado" if not de_mas else "difiere", f"sobran: {de_mas}"))
    if not en_solucion(dv, rid):
        if escribir:
            agregar_a_solucion(dv, rid, 20)
            r.append((ROL, "actualizado", "agregado a la solucion"))
        else:
            r.append((ROL, "falta", "no esta en la solucion"))
    return r
