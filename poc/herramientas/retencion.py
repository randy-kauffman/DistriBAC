#!/usr/bin/env python3
"""Simula la 'carga a Content Manager' y la retencion: borra las fotos de los eventos marcados y verifica que quedaron vacias.

    python3 herramientas/retencion.py --marcar-aceptados            # marca como 'Cargado a Content Manager' los eventos Aceptados con fotos
    python3 herramientas/retencion.py --marcar NOMBRE_EVENTO ...    # marca eventos puntuales
    python3 herramientas/retencion.py                               # borra las fotos de TODOS los marcados y verifica
    python3 herramientas/retencion.py --solo-verificar              # solo informa (no borra)
    python3 herramientas/retencion.py --autoprueba                  # crea un evento propio con 3 fotos, lo marca, borra y verifica (y limpia)

El borrado es DELETE sobre la columna Image (conserva el resto del evento: lo que se retiene es el rastro, no la foto).
Verificacion: relee el evento (columna nula, sin miniatura) y pide la imagen completa (debe volver vacia o 404).
"""
import argparse
import base64
import io
import sys
import time
import uuid

from lib import *  # noqa: F401,F403
from modelo import p

FOTOS = [p("ev_foto1"), p("ev_foto2"), p("ev_foto3")]


def con_fotos(dv, e):
    out = []
    for c in FOTOS:
        est, data = descargar_imagen(dv, f"{SET[T_EVENTO]}({e})/{c}")
        if est == 200 and isinstance(data, bytes) and len(data) > 0:
            out.append(c)
    return out


def borrar_y_verificar(dv, marcados):
    res = []
    for e in marcados:
        eid, nombre = e[T_EVENTO + "id"], e[p("ev_nombre")]
        antes = con_fotos(dv, eid)
        for c in antes:
            est, r, _ = dv.call("DELETE", f"{SET[T_EVENTO]}({eid})/{c}")
            if est >= 300:
                res.append((nombre, c, False, f"DELETE HTTP {est}: {str(r)[:100]}"))
        despues = con_fotos(dv, eid)
        est, fila, _ = dv.call("GET", f"{SET[T_EVENTO]}({eid})?$select={','.join(FOTOS)},{p('ev_estadovalidacion')},{p('ev_motivorechazo')}")
        columnas_nulas = all(fila.get(c) in (None, "") for c in FOTOS) if est == 200 else False
        ok = est == 200 and not despues and columnas_nulas
        res.append((nombre, ",".join(c.split("_")[-1] for c in antes) or "(sin fotos)", ok,
                    f"antes {len(antes)} foto(s); despues {len(despues)}; columnas nulas={columnas_nulas}; evento conservado (estado={fila.get(p('ev_estadovalidacion')) if est == 200 else '?'})"))
    return res


def autoprueba(dv):
    from PIL import Image
    est, b, _ = dv.call("GET", "WhoAmI")
    yo = b["UserId"]
    est, b, _ = dv.call("GET", f"{SET[T_TIPO]}?$select={T_TIPO}id&$filter={p('tp_codigo')} eq 'ENT_ESTADO'")
    tipo = b["value"][0][T_TIPO + "id"]
    est, b, _ = dv.call("GET", f"{SET[T_ETAPA]}?$select={T_ETAPA}id&$filter={p('et_codigo')} eq 'ASIGNADA' and {p('et_tipocodigo')} eq 'ENT_ESTADO'")
    etapa = b["value"][0][T_ETAPA + "id"]
    est, b, _ = dv.call("GET", f"{SET[T_ACCION]}?$select={T_ACCION}id&$filter={p('ac_codigo')} eq 'ENTREGAR_EC'")
    accion = b["value"][0][T_ACCION + "id"]
    est, a, _ = dv.call("POST", SET[T_ASIGNACION], {p("as_referencia"): "DBAC-TEST-RET", p("as_maetar03"): "****-****-****-0000", p("as_ultimos4"): "0000",
        p("as_tipocodigo"): "ENT_ESTADO", p("as_etapacodigo"): "ASIGNADA", p("as_abierta"): True,
        f"{p('as_tipoid')}@odata.bind": f"/{SET[T_TIPO]}({tipo})", f"{p('as_etapaid')}@odata.bind": f"/{SET[T_ETAPA]}({etapa})",
        "ownerid@odata.bind": f"/systemusers({yo})"}, cabeceras={"Prefer": "return=representation"})
    exigir(est, a, "asignacion de prueba")
    aid = a[T_ASIGNACION + "id"]
    buf = io.BytesIO()
    Image.new("RGB", (640, 480), (200, 200, 200)).save(buf, "JPEG")
    foto = base64.b64encode(buf.getvalue()).decode()
    est, ev, _ = dv.call("POST", SET[T_EVENTO], {p("ev_nombre"): "TEST " + uuid.uuid4().hex[:8], p("ev_nfotos"): 3,
        p("ev_latitud"): 12.1, p("ev_longitud"): -86.2, f"{p('ev_asignacionid')}@odata.bind": f"/{SET[T_ASIGNACION]}({aid})",
        f"{p('ev_accionid')}@odata.bind": f"/{SET[T_ACCION]}({accion})"}, cabeceras={"Prefer": "return=representation"})
    exigir(est, ev, "evento de prueba")
    eid = ev[T_EVENTO + "id"]
    for c in FOTOS:
        est, r, _ = dv.call("PATCH", f"{SET[T_EVENTO]}({eid})", {c: foto})
        exigir(est, r, "subir foto")
    n0 = len(con_fotos(dv, eid))
    dv.call("PATCH", f"{SET[T_EVENTO]}({eid})", {p("ev_cargadocm"): True})
    est, ev2, _ = dv.call("GET", f"{SET[T_EVENTO]}({eid})?$select={T_EVENTO}id,{p('ev_nombre')}")
    res = borrar_y_verificar(dv, [ev2])
    dv.call("DELETE", f"{SET[T_EVENTO]}({eid})")
    dv.call("DELETE", f"{SET[T_ASIGNACION]}({aid})")
    print(f"  fotos antes del borrado: {n0}")
    for r in res:
        print("  ", r)
    return salida("ok" if n0 == 3 and all(r[2] for r in res) else "difiere", "retencion(autoprueba)", f"3 fotos subidas -> {n0} leidas; borrado verificado={all(r[2] for r in res)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--marcar-aceptados", action="store_true")
    ap.add_argument("--marcar", nargs="*")
    ap.add_argument("--solo-verificar", action="store_true")
    ap.add_argument("--autoprueba", action="store_true")
    a = ap.parse_args()
    dv = cliente()
    if a.autoprueba:
        return autoprueba(dv)
    base = f"{SET[T_EVENTO]}?$select={T_EVENTO}id,{p('ev_nombre')},{p('ev_cargadocm')},{p('ev_estadovalidacion')}"
    if a.marcar_aceptados:
        est, b, _ = dv.call("GET", f"{base}&$filter={p('ev_estadovalidacion')} eq {EV_ACEPTADO} and {p('ev_cargadocm')} ne true")
        for e in b["value"]:
            dv.call("PATCH", f"{SET[T_EVENTO]}({e[T_EVENTO + 'id']})", {p("ev_cargadocm"): True})
        print(f"  marcados: {len(b['value'])}")
    for n in a.marcar or []:
        est, b, _ = dv.call("GET", f"{base}&$filter={p('ev_nombre')} eq '{n}'")
        for e in b["value"]:
            dv.call("PATCH", f"{SET[T_EVENTO]}({e[T_EVENTO + 'id']})", {p("ev_cargadocm"): True})
    est, b, _ = dv.call("GET", f"{base}&$filter={p('ev_cargadocm')} eq true")
    marcados = b["value"]
    print(f"  eventos marcados 'Cargado a Content Manager': {len(marcados)}")
    if a.solo_verificar:
        for e in marcados:
            print("  ", e[p("ev_nombre")], "fotos que aun tiene:", len(con_fotos(dv, e[T_EVENTO + "id"])))
        return salida("ok", "retencion(solo-verificar)", f"{len(marcados)} marcados")
    res = borrar_y_verificar(dv, marcados)
    for r in res:
        print("  ", r)
    return salida("ok" if all(r[2] for r in res) else "difiere", "retencion", f"{len(res)} evento(s) procesados, todos vacios={all(r[2] for r in res)}")


if __name__ == "__main__":
    sys.exit(main())
