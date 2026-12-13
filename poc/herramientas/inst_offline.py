"""Perfil offline personalizado 'DistriBAC PoC - Oficial' (creado por la Web API, como paso7_perfil_offline.py de cobranza-movil).

Items (6 tablas):
  tipo, etapa, accion, requisito  -> criterio 1 "todas las filas" (son de organizacion y chicas): 0 relaciones consumidas.
  asignacion                      -> criterio 3 (filtro FetchXML): mis asignaciones abiertas.
  evento                          -> criterio 3 (filtro FetchXML): mis eventos de los ultimos 14 dias.
Relaciones del perfil (limite 15, a lo sumo una 1:N/M:N): 0 asociaciones explicitas + 3 implicitas (una ImageDescriptor por cada
columna Image del evento) = 3 de 15. 1:N / M:N usadas: 0. Autorreferencias: 0. Columnas Image: 3 de 14.
Las fotos NO se bajan "on sync": el oficial solo las sube (se descargan on view si alguien las abre).
"""
import time

from lib import *  # noqa: F401,F403
from modelo import p

def _fetch(t, cond):
    return f'<fetch version="1.0" mapping="logical"><entity name="{t}"><filter type="and">{cond}</filter></entity></fetch>'

ITEMS = {
    T_TIPO: (1, None), T_ETAPA: (1, None), T_ACCION: (1, None), T_REQUISITO: (1, None),
    T_ASIGNACION: (3, _fetch(T_ASIGNACION, f'<condition attribute="ownerid" operator="eq-userid" /><condition attribute="{p("as_abierta")}" operator="eq" value="1" />')),
    T_EVENTO: (3, _fetch(T_EVENTO, '<condition attribute="ownerid" operator="eq-userid" /><condition attribute="createdon" operator="last-x-days" value="14" />')),
}


def _items(dv, pid):
    est, b, _ = dv.call("GET", "mobileofflineprofileitems?$select=mobileofflineprofileitemid,selectedentitytypecode,recorddistributioncriteria,"
                               f"profileitementityfilter,isvalidated&$filter=_regardingobjectid_value eq {pid}")
    exigir(est, b, "leer items del perfil")
    return {i["selectedentitytypecode"]: i for i in b["value"]}


def _asociaciones(dv, items):
    n = 0
    for i in items.values():
        est, b, _ = dv.call("GET", f"mobileofflineprofileitemassociations?$select=name&$filter=_mobileofflineprofileitemid_value eq {i['mobileofflineprofileitemid']}")
        exigir(est, b, "leer asociaciones")
        n += len(b["value"])
    return n


def asegurar_perfil(dv, escribir):
    r = []
    est, b, _ = dv.call("GET", f"mobileofflineprofiles?$select=mobileofflineprofileid,publishedon&$filter=name eq '{PERFIL_OFFLINE}'")
    exigir(est, b, "leer perfil")
    if b["value"]:
        pid = b["value"][0]["mobileofflineprofileid"]
        r.append((PERFIL_OFFLINE, "ya_existia", pid))
    elif escribir:
        est, resp, _ = dv.call("POST", "mobileofflineprofiles", {"name": PERFIL_OFFLINE,
                               "description": "PoC DistriBAC 2026-006: oficial de entrega (canvas offline). Generado por herramientas/instalar.py"},
                               cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear perfil")
        pid = resp["mobileofflineprofileid"]
        r.append((PERFIL_OFFLINE, "creado", pid))
    else:
        return [(PERFIL_OFFLINE, "falta", "el perfil no existe")]
    tiene = _items(dv, pid)
    cambio = False
    for t, (crit, fx) in ITEMS.items():
        cuerpo = {"recorddistributioncriteria": crit, "profileitementityfilter": fx}
        act = tiene.get(t)
        if act and act["recorddistributioncriteria"] == crit and (act.get("profileitementityfilter") or None) == fx:
            r.append((f"item {t}", "ya_existia", f"criterio {crit}"))
            continue
        if not escribir:
            r.append((f"item {t}", "falta", "item ausente o distinto"))
            continue
        if act:
            est, resp, _ = dv.call("PATCH", f"mobileofflineprofileitems({act['mobileofflineprofileitemid']})", cuerpo)
        else:
            est, resp, _ = dv.call("POST", "mobileofflineprofileitems", {"name": t, "selectedentitytypecode": t, **cuerpo,
                                   "regardingobjectid@odata.bind": f"/mobileofflineprofiles({pid})"})
        exigir(est, resp, f"item {t}")
        r.append((f"item {t}", "actualizado" if act else "creado", f"criterio {crit}"))
        cambio = True
    if escribir and (cambio or not b["value"]):
        items = _items(dv, pid)
        inicio = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 2))
        est, resp, _ = dv.call("POST", "PublishXml", {"ParameterXml": f"<importexportxml><mobileofflineprofiles><mobileofflineprofile>{pid}</mobileofflineprofile></mobileofflineprofiles></importexportxml>"})
        exigir(est, resp, "publicar perfil")
        ids = {i["mobileofflineprofileitemid"] for i in items.values()}
        regenerados = set()
        for _ in range(18):
            est, f, _ = dv.call("GET", f"mobileofflineprofileitemfilters?$select=mobileofflineprofileitemid&$filter=modifiedon ge {inicio}")
            regenerados = {x["mobileofflineprofileitemid"] for x in f.get("value", [])} & ids if est == 200 else set()
            if len(regenerados) == len(ids):
                break
            time.sleep(5)
        r.append(("publicacion del perfil", "verificado" if len(regenerados) == len(ids) else "difiere",
                  f"consultas de sincronizacion regeneradas para {len(regenerados)} de {len(ids)} tablas"))
    if not en_solucion(dv, pid):
        if escribir:
            agregar_a_solucion(dv, pid, 161)
            r.append((PERFIL_OFFLINE, "actualizado", "agregado a la solucion (componente 161)"))
        else:
            r.append((PERFIL_OFFLINE, "falta", "no esta en la solucion"))
    # relectura y recuento de relaciones
    items = _items(dv, pid)
    asoc = _asociaciones(dv, items)
    img = 3  # una ImageDescriptor por columna Image del evento (verificado en la metadata del evento por inst_modelo)
    r.append(("recuento de relaciones del perfil", "verificado" if asoc + img <= 15 else "difiere",
              f"{asoc} asociaciones explicitas + {img} implicitas por columnas Image = {asoc + img} de 15; 1:N/M:N usadas: 0; columnas Image {img} de 14"))
    for t, (crit, fx) in ITEMS.items():
        i = items.get(t)
        ok = i and i["recorddistributioncriteria"] == crit and (i.get("profileitementityfilter") or None) == fx
        r.append((f"item {t} (relectura)", "verificado" if ok else "difiere",
                  f"criterio {i['recorddistributioncriteria'] if i else None}, validado={i.get('isvalidated') if i else None}"))
    return r
