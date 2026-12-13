"""Utilidades comunes de la PoC DistriBAC (2026-006). Sin dependencias fuera de la libreria estandar
(salvo Pillow en `reporte.py`).

Convenciones (tomadas de ControlArreglosDePago/herramientas, adaptadas):
- La ultima linea de salida de cada script es JSON de una linea: {"estado", "componente", "detalle"}.
- Nunca se imprime un secreto ni un token. Las credenciales las lee `credenciales.py`.
- Los scripts son idempotentes y nunca borran nada que no sea de esta PoC (todo lleva el prefijo `sanic_dbac_`).
"""
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from dataverse_api import Dataverse  # noqa: E402

PUBLISHER = "Sistemas_Abiertos_Nicaragua"   # prefijo `sanic`; el mismo de cobranza-movil y ControlArreglosDePago
PREFIJO = "sanic"
ABREV = "dbac"
SOLUCION = "sanic_dbac_sol_poc"
SOLUCION_NOMBRE = "DistriBAC PoC (2026-006)"
SOLUCION_VERSION = "1.0.0.0"
PERFIL_OFFLINE = "DistriBAC PoC - Oficial"
ROL = "SR - DBAC - Oficial PoC"
ENSAMBLADO = "Sanic.DistriBac.Plugins"
APP_NOMBRE_VISIBLE = "DistriBAC PoC"
IDIOMAS = (1033, 3082)
VALOR_OPCION_BASE = 15946_0000   # CustomizationOptionValuePrefix del publisher (15946) * 10000

T_TIPO = "sanic_dbac_tbl_tipo"
T_ETAPA = "sanic_dbac_tbl_etapa"
T_ACCION = "sanic_dbac_tbl_accion"
T_REQUISITO = "sanic_dbac_tbl_requisito"
T_ASIGNACION = "sanic_dbac_tbl_asignacion"
T_EVENTO = "sanic_dbac_tbl_evento"
TABLAS = [T_TIPO, T_ETAPA, T_ACCION, T_REQUISITO, T_ASIGNACION, T_EVENTO]
TABLAS_CONFIG = [T_TIPO, T_ETAPA, T_ACCION, T_REQUISITO]

# Conjuntos de entidad (plural logico que usa la Web API); se confirman contra el entorno al instalar.
SET = {t: t + "s" for t in TABLAS}  # EntitySetName confirmado contra el entorno (logico + "s")
# Estado de validacion del evento (columna local del evento)
EV_PENDIENTE, EV_ACEPTADO, EV_RECHAZADO = VALOR_OPCION_BASE + 0, VALOR_OPCION_BASE + 1, VALOR_OPCION_BASE + 2


def etiqueta(es, en=None):
    """Label multi-idioma (1033 ingles, 3082 espanol)."""
    en = en or es
    return {"@odata.type": "Microsoft.Dynamics.CRM.Label", "LocalizedLabels": [
        {"@odata.type": "Microsoft.Dynamics.CRM.LocalizedLabel", "Label": en, "LanguageCode": 1033},
        {"@odata.type": "Microsoft.Dynamics.CRM.LocalizedLabel", "Label": es, "LanguageCode": 3082}]}


def etiqueta_de(x):
    if not x:
        return ""
    return ((x.get("UserLocalizedLabel") or {}).get("Label")) or ""


def salida(estado, componente, detalle):
    print(json.dumps({"estado": estado, "componente": componente, "detalle": detalle}, ensure_ascii=False))
    return 0 if estado in ("creado", "ya_existia", "actualizado", "verificado", "ok") else 1


def cliente():
    return Dataverse()


def meta(dv, metodo, ruta, cuerpo=None, solucion=SOLUCION, cabeceras=None, reintentos=12):
    """Escritura de metadatos: Dataverse admite UNA personalizacion a la vez; ante 429/lock se espera y se reintenta."""
    for i in range(reintentos + 1):
        est, resp, cab = dv.call(metodo, ruta, cuerpo, solucion=solucion, cabeceras=cabeceras)
        txt = json.dumps(resp) if isinstance(resp, dict) else str(resp)
        bloqueo = est == 429 or "CustomizationLock" in txt or "running at this moment" in txt or "being processed" in txt
        if bloqueo and i < reintentos:
            time.sleep(10)
            continue
        return est, resp, cab


def exigir(est, resp, que):
    if est >= 300:
        raise RuntimeError(f"{que}: HTTP {est}: {str(resp)[:700]}")


def publicar(dv):
    """Publica SOLO las tablas de la PoC (PublishXml), no todo el entorno (es compartido). Reintenta si hay otra personalizacion en curso."""
    ents = "".join(f"<entity>{t}</entity>" for t in TABLAS)
    for i in range(30):
        est, resp, _ = dv.call("POST", "PublishXml", {"ParameterXml": f"<importexportxml><entities>{ents}</entities></importexportxml>"})
        if est == 429 and i < 29:
            time.sleep(10)
            continue
        exigir(est, resp, "PublishXml")
        return


def id_solucion(dv):
    est, b, _ = dv.call("GET", f"solutions?$select=solutionid&$filter=uniquename eq '{SOLUCION}'")
    exigir(est, b, "leer solucion")
    return b["value"][0]["solutionid"] if b["value"] else None


def agregar_a_solucion(dv, componente_id, tipo, add_required=False):
    est, resp, _ = dv.call("POST", "AddSolutionComponent", {
        "ComponentId": componente_id, "ComponentType": tipo,
        "SolutionUniqueName": SOLUCION, "AddRequiredComponents": add_required})
    exigir(est, resp, f"AddSolutionComponent tipo {tipo}")


def en_solucion(dv, componente_id):
    sid = id_solucion(dv)
    est, b, _ = dv.call("GET", f"solutioncomponents?$select=objectid&$filter=_solutionid_value eq {sid} and objectid eq {componente_id}")
    exigir(est, b, "leer solutioncomponents")
    return bool(b["value"])


def usuario_por_upn(dv, upn):
    upn_q = upn.replace("'", "''")
    est, b, _ = dv.call("GET", "systemusers?$select=systemuserid,fullname,domainname,internalemailaddress,isdisabled,accessmode"
                        f"&$filter=(domainname eq '{upn_q}' or internalemailaddress eq '{upn_q}') and applicationid eq null")
    exigir(est, b, "buscar usuario")
    if not b["value"]:
        raise LookupError(f"no existe un usuario con UPN/correo '{upn}' en el entorno (no se crea ninguno)")
    if len(b["value"]) > 1:
        raise LookupError(f"mas de un usuario coincide con '{upn}'")
    u = b["value"][0]
    if u.get("isdisabled"):
        raise LookupError(f"el usuario '{upn}' esta deshabilitado")
    return u


def aplicar_o_plan(solo_verificar):
    return not solo_verificar


def descargar_imagen(dv, ruta_columna, completa=True):
    """Bytes de una columna Image. Sin `?size=full` Dataverse devuelve la MINIATURA (144x144); con ella, la imagen original.
    Devuelve (estado_http, bytes|mensaje)."""
    import urllib.error
    import urllib.parse
    import urllib.request
    url = dv.api + urllib.parse.quote(ruta_columna + "/$value" + ("?size=full" if completa else ""), safe="/?&=$(),'@._-:")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + dv._token, "Accept": "application/octet-stream",
                                               "OData-MaxVersion": "4.0", "OData-Version": "4.0"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:500]
