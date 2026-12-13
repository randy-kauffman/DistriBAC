#!/usr/bin/env python3
"""Reporte de resultados de la PoC (lee del servidor; no modifica nada).

    python3 herramientas/reporte.py [--minutos 240] [--sin-fotos] [--guardar]

Secciones: eventos por estado y por oficial; tiempos dispositivo->servidor (fecha del dispositivo vs creacion/validacion en el servidor);
cada foto subida (bytes, ancho x alto reales leyendo la imagen COMPLETA, no la miniatura); pendientes que esperan fotos; rechazos
registrados en la tabla Sync Error de Dataverse (los que el servidor rechazo y el reproductor revirtio en el telefono).
--guardar escribe resultados/reporte-<fecha>.json.
"""
import argparse
import datetime as dt
import io
import json
import os
import statistics
import sys

from lib import *  # noqa: F401,F403
from modelo import p

ETIQ = {EV_PENDIENTE: "Pendiente", EV_ACEPTADO: "Aceptado", EV_RECHAZADO: "Rechazado"}


def t(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutos", type=int, default=240, help="ventana: eventos creados en los ultimos N minutos (default 240)")
    ap.add_argument("--sin-fotos", action="store_true")
    ap.add_argument("--guardar", action="store_true")
    ap.add_argument("--exportar-fotos", metavar="CARPETA", help="baja las fotos (COMPLETAS) a una carpeta para revisarlas a ojo. Solo con documentos de PRUEBA.")
    a = ap.parse_args()
    dv = cliente()
    desde = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=a.minutos)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cols = ",".join([T_EVENTO + "id", p("ev_nombre"), p("ev_clientid"), p("ev_estadovalidacion"), p("ev_motivorechazo"), p("ev_fechadispositivo"),
                     p("ev_fechaservidor"), p("ev_accioncodigo"), p("ev_nfotos"), p("ev_dispositivo"), p("ev_cargadocm"), "createdon", "_ownerid_value"])
    evs, url = [], f"{SET[T_EVENTO]}?$select={cols}&$filter=createdon ge {desde} and not startswith({p('ev_nombre')},'TEST ')&$orderby=createdon"
    while url:
        est, b, _ = dv.call("GET", url)
        exigir(est, b, "leer eventos")
        evs += b["value"]
        url = b.get("@odata.nextLink", "").replace(dv.api, "") or None
    est, us, _ = dv.call("GET", "systemusers?$select=systemuserid,fullname&$top=500")
    nombre = {u["systemuserid"]: u["fullname"] for u in us.get("value", [])}
    rep = {"ventana_minutos": a.minutos, "eventos": len(evs), "por_estado": {}, "por_oficial": {}, "tiempos": {}, "fotos": [], "pendientes": [], "sync_errors": []}
    print(f"== Eventos de los ultimos {a.minutos} min: {len(evs)}")
    for e in evs:
        est_ = ETIQ.get(e[p("ev_estadovalidacion")], str(e[p("ev_estadovalidacion")]))
        rep["por_estado"][est_] = rep["por_estado"].get(est_, 0) + 1
        o = nombre.get(e["_ownerid_value"], e["_ownerid_value"])
        rep["por_oficial"].setdefault(o, {}).setdefault(est_, 0)
        rep["por_oficial"][o][est_] += 1
    cids = [e[p("ev_clientid")] for e in evs if e.get(p("ev_clientid"))]
    rep["duplicados_por_client_id"] = sorted({c for c in cids if cids.count(c) > 1})
    print("  por estado:", rep["por_estado"], "| duplicados por Client Id:", len(rep["duplicados_por_client_id"]))
    for o, d in rep["por_oficial"].items():
        print(f"  {o}: {d}")
    # tiempos
    ahora = dt.datetime.now(dt.timezone.utc)
    lat_crea, lat_valida = [], []
    for e in evs:
        d, c, v = t(e[p("ev_fechadispositivo")]), t(e["createdon"]), t(e[p("ev_fechaservidor")])
        if d and c:
            lat_crea.append((c - d).total_seconds())
        if d and v:
            lat_valida.append((v - d).total_seconds())
        if e[p("ev_estadovalidacion")] == EV_PENDIENTE and c:
            rep["pendientes"].append({"evento": e[p("ev_nombre")], "minutos_esperando": round((ahora - c).total_seconds() / 60, 1), "declaradas": e.get(p("ev_nfotos"))})
    def resumen(xs):
        return {"n": len(xs), "min_s": round(min(xs), 1), "mediana_s": round(statistics.median(xs), 1), "p90_s": round(pct(xs, .9), 1), "max_s": round(max(xs), 1)} if xs else {"n": 0}
    rep["tiempos"] = {"dispositivo_a_creacion_servidor": resumen(lat_crea), "dispositivo_a_validacion_final": resumen(lat_valida)}
    print("== Tiempos dispositivo -> servidor (segundos; incluye el tiempo que el telefono estuvo sin conexion):")
    for k, v in rep["tiempos"].items():
        print(f"  {k}: {v}")
    print(f"== Pendientes esperando fotos: {len(rep['pendientes'])}")
    for x in rep["pendientes"][:20]:
        print("  ", x)
    # fotos
    if not a.sin_fotos:
        from PIL import Image
        print("== Fotos subidas (imagen COMPLETA leida del servidor):")
        for e in evs:
            for n in ("foto1", "foto2", "foto3"):
                est, data = descargar_imagen(dv, f"{SET[T_EVENTO]}({e[T_EVENTO + 'id']})/{p('ev_' + n)}")
                if est != 200 or not isinstance(data, bytes) or not data:
                    continue
                try:
                    w, h = Image.open(io.BytesIO(data)).size
                except Exception:  # noqa: BLE001
                    w = h = None
                if a.exportar_fotos:
                    os.makedirs(a.exportar_fotos, exist_ok=True)
                    open(os.path.join(a.exportar_fotos, f"{e[p('ev_nombre')].replace(' ', '_').replace('/', '-')}_{n}.jpg"), "wb").write(data)
                rep["fotos"].append({"evento": e[p("ev_nombre")], "columna": n, "bytes": len(data), "ancho": w, "alto": h})
        for f in rep["fotos"]:
            print(f"  {f['evento']} {f['columna']}: {f['ancho']}x{f['alto']} px, {f['bytes'] / 1024:.0f} KB")
        if rep["fotos"]:
            kb = [f["bytes"] / 1024 for f in rep["fotos"]]
            mp = [f["ancho"] * f["alto"] / 1e6 for f in rep["fotos"] if f["ancho"]]
            print(f"  {len(kb)} fotos; KB min/mediana/max = {min(kb):.0f}/{statistics.median(kb):.0f}/{max(kb):.0f}; megapixeles max {max(mp):.2f}")
            print("  (Camera: tope 640x480 = 0.31 MP. Add picture: resolucion completa del telefono.)")
    # sync errors
    est, b, _ = dv.call("GET", f"syncerrors?$select=errortime,errormessage,errortype,action,description,_owninguser_value,errorcode&$filter=errortime ge {desde}&$orderby=errortime desc&$top=200")
    if est == 200:
        propios = [s for s in b["value"] if "sanic_dbac" in json.dumps(s) or "DBAC" in json.dumps(s)]
        rep["sync_errors"] = [{"hora": s["errortime"], "oficial": nombre.get(s["_owninguser_value"]), "mensaje": (s["errormessage"] or "")[:200], "accion": s.get("action")} for s in propios]
        print(f"== Sync Error (rechazos del servidor revertidos en el telefono): {len(rep['sync_errors'])} de {len(b['value'])} en la ventana")
        for s in rep["sync_errors"]:
            print("  ", s)
    else:
        print("== Sync Error: no se pudo leer (HTTP", est, ")")
    if a.guardar:
        carpeta = os.path.join(os.path.dirname(AQUI), "resultados")
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, "reporte-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
        json.dump(rep, open(ruta, "w"), ensure_ascii=False, indent=1)
        print("guardado:", ruta)
    return salida("ok", "reporte", f"{len(evs)} eventos, {len(rep['fotos'])} fotos medidas, {len(rep['sync_errors'])} sync errors")


if __name__ == "__main__":
    sys.exit(main())
