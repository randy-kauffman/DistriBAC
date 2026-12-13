#!/usr/bin/env python3
"""(Bonus, incognita I7) ¿La auditoria de Dataverse registra la LECTURA de una columna Image?

    python3 herramientas/auditoria_lectura.py [--esperar-min 8]

Pasos: (1) comprueba la auditoria del entorno (auditoria, auditoria de lectura) y habilita la auditoria de lectura SOLO en la tabla de
eventos de la PoC (IsRetrieveAuditEnabled; no toca la configuracion de la organizacion); (2) crea dos eventos propios con foto:
A) solo se lee la FILA (sin la imagen), B) se lee la fila y se descarga la imagen COMPLETA; (3) consulta la tabla Audit (operacion 4 =
Access) para cada evento hasta agotar la espera (los registros de acceso se escriben de forma diferida) y compara A contra B;
(4) borra sus registros de prueba. El resultado queda en la salida y en resultados/auditoria-lectura.json.
Interpretacion: si B tiene registros de Access y A no -> la descarga de la imagen se audita. Si ambos tienen (o ninguno) -> la auditoria
registra la lectura de la fila, no distingue la columna Image (o no registra nada): hace falta un registro de acceso a medida.
"""
import argparse
import base64
import io
import json
import os
import sys
import time
import uuid

from lib import *  # noqa: F401,F403
from modelo import p


def habilitar_lectura(dv):
    ruta = f"EntityDefinitions(LogicalName='{T_EVENTO}')"
    est, b, _ = dv.call("GET", ruta)
    exigir(est, b, "leer tabla")
    if b.get("IsRetrieveAuditEnabled"):
        return "ya estaba habilitada"
    b.pop("@odata.context", None)
    b["IsRetrieveAuditEnabled"] = True
    est, r, _ = meta(dv, "PUT", ruta, b, cabeceras={"MSCRM.MergeLabels": "true"})
    exigir(est, r, "habilitar auditoria de lectura")
    publicar(dv)
    est, b, _ = dv.call("GET", ruta + "?$select=IsRetrieveAuditEnabled")
    return "habilitada (releida=%s)" % b.get("IsRetrieveAuditEnabled")


def main():
    from PIL import Image
    ap = argparse.ArgumentParser()
    ap.add_argument("--esperar-min", type=int, default=8)
    a = ap.parse_args()
    dv = cliente()
    est, o, _ = dv.call("GET", "organizations?$select=isauditenabled,isuseraccessauditenabled,isreadauditenabled")
    org = o["value"][0]
    print("  organizacion:", {k: v for k, v in org.items() if k.startswith("is")})
    print("  auditoria de lectura en la tabla de eventos:", habilitar_lectura(dv))
    est, b, _ = dv.call("GET", "WhoAmI")
    yo = b["UserId"]
    est, b, _ = dv.call("GET", f"{SET[T_TIPO]}?$select={T_TIPO}id&$filter={p('tp_codigo')} eq 'ENT_ESTADO'")
    tipo = b["value"][0][T_TIPO + "id"]
    est, b, _ = dv.call("GET", f"{SET[T_ETAPA]}?$select={T_ETAPA}id&$filter={p('et_codigo')} eq 'ASIGNADA' and {p('et_tipocodigo')} eq 'ENT_ESTADO'")
    etapa = b["value"][0][T_ETAPA + "id"]
    est, b, _ = dv.call("GET", f"{SET[T_ACCION]}?$select={T_ACCION}id&$filter={p('ac_codigo')} eq 'ENTREGAR_EC'")
    accion = b["value"][0][T_ACCION + "id"]
    asigs = []
    def nueva_asignacion(ref):
        est, asig, _ = dv.call("POST", SET[T_ASIGNACION], {p("as_referencia"): ref, p("as_maetar03"): "****-****-****-0000", p("as_ultimos4"): "0000",
            p("as_tipocodigo"): "ENT_ESTADO", p("as_etapacodigo"): "ASIGNADA", p("as_abierta"): True,
            f"{p('as_tipoid')}@odata.bind": f"/{SET[T_TIPO]}({tipo})", f"{p('as_etapaid')}@odata.bind": f"/{SET[T_ETAPA]}({etapa})",
            "ownerid@odata.bind": f"/systemusers({yo})"}, cabeceras={"Prefer": "return=representation"})
        exigir(est, asig, "asignacion de prueba")
        asigs.append(asig[T_ASIGNACION + "id"])
        return asig[T_ASIGNACION + "id"]
    buf = io.BytesIO()
    Image.new("RGB", (640, 480), (180, 180, 180)).save(buf, "JPEG")
    foto = base64.b64encode(buf.getvalue()).decode()
    ids = {}
    try:
        for clave in ("A", "B"):
            est, ev, _ = dv.call("POST", SET[T_EVENTO], {p("ev_nombre"): f"TEST AUD {clave}", p("ev_nfotos"): 1, p("ev_latitud"): 12.1, p("ev_longitud"): -86.2,
                f"{p('ev_asignacionid')}@odata.bind": f"/{SET[T_ASIGNACION]}({nueva_asignacion('DBAC-TEST-AUD-' + clave)})", f"{p('ev_accionid')}@odata.bind": f"/{SET[T_ACCION]}({accion})"},
                cabeceras={"Prefer": "return=representation"})
            exigir(est, ev, "evento " + clave)
            ids[clave] = ev[T_EVENTO + "id"]
            est, r, _ = dv.call("PATCH", f"{SET[T_EVENTO]}({ids[clave]})", {p("ev_foto1"): foto})
            exigir(est, r, "foto " + clave)
        time.sleep(5)
        t0 = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        dv.call("GET", f"{SET[T_EVENTO]}({ids['A']})?$select={p('ev_nombre')},{p('ev_comentario')}")
        dv.call("GET", f"{SET[T_EVENTO]}({ids['B']})?$select={p('ev_nombre')},{p('ev_comentario')}")
        est, data = descargar_imagen(dv, f"{SET[T_EVENTO]}({ids['B']})/{p('ev_foto1')}")
        print(f"  lectura hecha: fila A, fila B, imagen completa de B (HTTP {est}, {len(data) if isinstance(data, bytes) else 0} bytes)")
        hallazgos = {"A": [], "B": []}
        limite = time.time() + a.esperar_min * 60
        while time.time() < limite:
            for k in ("A", "B"):
                est, b, _ = dv.call("GET", f"audits?$select=operation,createdon,action,_userid_value,attributemask,useradditionalinfo&$filter=_objectid_value eq {ids[k]} and createdon ge {t0}")
                if est == 200:
                    hallazgos[k] = b["value"]
            if hallazgos["A"] and hallazgos["B"]:
                break
            print(f"  ...esperando registros de acceso (A={len(hallazgos['A'])}, B={len(hallazgos['B'])})")
            time.sleep(30)
        res = {k: [{"operacion": x["operation"], "hora": x["createdon"], "info": x.get("useradditionalinfo")} for x in v] for k, v in hallazgos.items()}
        a_n, b_n = len(res["A"]), len(res["B"])
        if b_n and not a_n:
            concl = "La lectura con descarga de la imagen genera registros de auditoria y la lectura solo de la fila NO: la descarga de la imagen se audita (I7 = SI)."
        elif a_n and b_n:
            concl = "Ambas lecturas generan registro de Access: se audita la lectura de la fila; no hay evidencia de que distinga la columna Image (I7 = parcial: audita acceso al registro)."
        elif a_n and not b_n:
            concl = "Resultado inesperado: solo la lectura de la fila genero registro."
        else:
            concl = ("Ninguna lectura (ni de la fila ni de la imagen) genero registro en la tabla Audit de Dataverse en %d min. La tabla Audit solo guarda "
                     "Create/Update/Delete y los Access de inicio de sesion (objecttypecode systemuser); los registros de LECTURA de datos de Dataverse se envian "
                     "a Microsoft Purview (docs: 'View Dataverse and model-driven app activity logs in Microsoft Purview'), que no se puede consultar con estas "
                     "credenciales. I7: NO se pudo confirmar que se audite la lectura de la columna Image; verificar en Purview (Audit > buscar actividades "
                     "de Dataverse) o construir un registro de acceso a medida." % a.esperar_min)
        print("  A (solo fila):", res["A"])
        print("  B (fila + imagen):", res["B"])
        print("  conclusion:", concl)
        carpeta = os.path.join(os.path.dirname(AQUI), "resultados")
        os.makedirs(carpeta, exist_ok=True)
        json.dump({"organizacion": org, "A": res["A"], "B": res["B"], "conclusion": concl, "esperar_min": a.esperar_min},
                  open(os.path.join(carpeta, "auditoria-lectura.json"), "w"), ensure_ascii=False, indent=1)
        return salida("ok", "auditoria_lectura", concl)
    finally:
        for i in ids.values():
            dv.call("DELETE", f"{SET[T_EVENTO]}({i})")
        for x in asigs:
            dv.call("DELETE", f"{SET[T_ASIGNACION]}({x})")


if __name__ == "__main__":
    sys.exit(main())
