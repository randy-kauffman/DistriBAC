#!/usr/bin/env python3
"""Prueba I3b (y A-01) del spike C-01 contra el entorno: ejerce la Custom API sanic_dbac_s1_Conciliar.

Simula lo que hace el reproductor sin conexion: crea el Historial y las filas de Evidencia, y despues sube cada imagen
por el endpoint de la columna (la subida que NO dispara Update). Escenarios:
  S1 completo: 2 fotos declaradas y subidas -> Validado; huella = SHA-256 local de la imagen COMPLETA (A-01); etapa derivada.
  S2 foto faltante: 2 declaradas, 1 subida, plazo vencido -> Para revision "foto faltante"; llega la foto -> recupera y Validado.
  S3 encadenados: E1 (PEND->ENTREG, 1 foto) y E2 (ENTREG->ACTIV, 0 fotos). Sin la foto y sin vencer: ambos esperan.
     Vencido: E1 foto faltante y E2 "depende". Llega la foto: E1 Validado, E2 reevaluado y Validado, etapa ACTIV.
  S4 orden: E2 creado ANTES que E1 (llegada invertida); por secuencia local se aplican en orden.
  S5 idempotencia: otra corrida sin cambios no escribe ni cambia estados.
  S6 rendimiento: N asignaciones x 3 fotos de ~600 KB; mide ms por evidencia y extrapola al presupuesto de 90 s.
Datos ficticios. Ultima linea: JSON {estado, componente, detalle}. Escribe resultados/spike-c01-<fecha>.json.
Uso: python3 probar_conciliar.py [--rendimiento N]
"""
import datetime as dt
import hashlib
import io
import json
import os
import random
import sys
import time

from spike_modelo import *  # noqa: F401,F403
from lib import cliente, exigir, salida  # noqa: E402
from PIL import Image  # noqa: E402

SET = {t: t + "s" for t in TABLAS}
API = "sanic_dbac_s1_Conciliar"
TIPO = "ENT"
RUN = time.strftime("%H%M%S")
RES = os.path.join(os.path.dirname(AQUI), "resultados")


def foto(semilla):
    """PNG 480x640 parecido a lo que entrega Camera (~600 KB): ruido en una franja para que no comprima a casi nada."""
    rnd = random.Random(semilla)
    img = Image.new("RGB", (480, 640), (200, 200, 190))
    px = img.load()
    for y in range(0, 640):
        for x in range(0, 480):
            if y < 430:
                px[x, y] = (rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def crear(dv, t, cuerpo):
    est, b, cab = dv.call("POST", SET[t], cuerpo)
    exigir(est, b, f"crear {t}")
    return dv.id_creado(cab)


def subir_imagen(dv, evidencia_id, datos):
    est, b, _ = dv.subir_archivo(f"{SET[T_EVIDENCIA]}({evidencia_id})/{COL_IMAGEN}", "foto.png", datos)
    exigir(est, b, "subir imagen")


def conciliar(dv, plazo, presupuesto=90):
    t0 = time.time()
    est, b, _ = dv.call("POST", API, {"PresupuestoSegundos": presupuesto, "PlazoMinutos": plazo}, timeout=300)
    exigir(est, b, "Conciliar")
    b = {k: v for k, v in b.items() if not k.startswith("@")}
    b["ms_cliente"] = int((time.time() - t0) * 1000)
    return b


def leer(dv, t, i, cols):
    est, b, _ = dv.call("GET", f"{SET[t]}({i})?$select={','.join(cols)}")
    exigir(est, b, f"leer {t}")
    return b


def estado_h(dv, hid):
    b = leer(dv, T_HISTORIAL, hid, [p("hi_estado"), p("hi_motivo")])
    nombres = {H_PENDIENTE: "Pendiente", H_VALIDADO: "Validado", H_REVISION: "Para revision", H_CRUCE: "Cruce", H_RESUELTO: "Resuelto"}
    return nombres.get(b[p("hi_estado")], b[p("hi_estado")]), b.get(p("hi_motivo"))


def etapa(dv, aid):
    return leer(dv, T_ASIGNACION, aid, [p("as_etapacodigo")])[p("as_etapacodigo")]


def sembrar_config(dv):
    est, b, _ = dv.call("GET", f"{SET[T_ACCIONDISP]}?$select={p('ad_accioncodigo')}&$filter={p('ad_tipocodigo')} eq '{TIPO}'")
    exigir(est, b, "leer acciones")
    if b["value"]:
        return
    for et, ac, dest, mn in [("PEND", "ENTREGAR", "ENTREG", 1), ("ENTREG", "ACTIVAR", "ACTIV", 0)]:
        crear(dv, T_ACCIONDISP, {p("ad_nombre"): f"{TIPO}/{et}/{ac}", p("ad_tipocodigo"): TIPO, p("ad_etapacodigo"): et,
                                 p("ad_accioncodigo"): ac, p("ad_destinocodigo"): dest, p("ad_rolcodigo"): "OET",
                                 p("ad_minfotos"): mn, p("ad_version"): 1})


def asignacion(dv, nombre):
    cid = crear(dv, T_CLIENTE, {p("cl_nombre"): f"Cliente ficticio {nombre}", p("cl_cif"): "000000000000"})
    aid = crear(dv, T_ASIGNACION, {p("as_referencia"): f"S1-{RUN}-{nombre}", p("as_tipocodigo"): TIPO, p("as_etapacodigo"): "PEND",
                                   p("as_abierta"): True, f"{p('as_clienteid')}@odata.bind": f"/{SET[T_CLIENTE]}({cid})"})
    return aid


def evento(dv, aid, nombre, accion, origen, secuencia, declaradas):
    hid = crear(dv, T_HISTORIAL, {p("hi_nombre"): f"S1-{RUN}-{nombre}", p("hi_accioncodigo"): accion, p("hi_origencodigo"): origen,
                                  p("hi_secuencia"): secuencia, p("hi_evidencias"): declaradas,
                                  p("hi_fechadispositivo"): dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  f"{p('hi_asignacionid')}@odata.bind": f"/{SET[T_ASIGNACION]}({aid})"})
    evs = [crear(dv, T_EVIDENCIA, {p("ev_nombre"): f"{nombre}-foto{i + 1}", f"{p('ev_historialid')}@odata.bind": f"/{SET[T_HISTORIAL]}({hid})"})
           for i in range(declaradas)]
    return hid, evs


def main():
    dv = cliente()
    sembrar_config(dv)
    out = {"corrida": RUN, "escenarios": {}}
    ok = True

    def chequeo(esc, cond, detalle):
        nonlocal ok
        out["escenarios"].setdefault(esc, []).append({"ok": bool(cond), "detalle": detalle})
        ok = ok and bool(cond)
        print(("OK  " if cond else "FALLA ") + esc + ": " + detalle)

    # S1 completo + A-01 (imagen completa)
    a1 = asignacion(dv, "S1")
    h1, e1 = evento(dv, a1, "S1-E1", "ENTREGAR", "PEND", 1, 2)
    fotos = [foto(1), foto(2)]
    for ev, d in zip(e1, fotos):
        subir_imagen(dv, ev, d)
    r = conciliar(dv, plazo=120)
    out["S1_conciliar"] = r
    chequeo("S1", estado_h(dv, h1)[0] == "Validado", f"estado {estado_h(dv, h1)}")
    chequeo("S1", etapa(dv, a1) == "ENTREG", f"etapa {etapa(dv, a1)}")
    for ev, d in zip(e1, fotos):
        b = leer(dv, T_EVIDENCIA, ev, [p("ev_huella"), p("ev_bytes")])
        chequeo("S1/A-01", b[p("ev_huella")] == hashlib.sha256(d).hexdigest() and b[p("ev_bytes")] == len(d),
                f"huella del servidor = SHA-256 local de {len(d)} bytes (imagen completa, no miniatura)")

    # S2 foto faltante y recuperacion
    a2 = asignacion(dv, "S2")
    h2, e2 = evento(dv, a2, "S2-E1", "ENTREGAR", "PEND", 1, 2)
    subir_imagen(dv, e2[0], foto(3))
    conciliar(dv, plazo=120)
    chequeo("S2", estado_h(dv, h2)[0] == "Pendiente", f"antes del plazo espera: {estado_h(dv, h2)}")
    conciliar(dv, plazo=0)
    chequeo("S2", estado_h(dv, h2) == ("Para revision", "foto faltante"), f"plazo vencido: {estado_h(dv, h2)}")
    chequeo("S2", etapa(dv, a2) == "PEND", f"la etapa no se mueve: {etapa(dv, a2)}")
    subir_imagen(dv, e2[1], foto(4))
    conciliar(dv, plazo=0)
    chequeo("S2", estado_h(dv, h2)[0] == "Validado" and etapa(dv, a2) == "ENTREG", f"llega la foto: {estado_h(dv, h2)}, etapa {etapa(dv, a2)}")

    # S3 encadenados
    a3 = asignacion(dv, "S3")
    h31, e31 = evento(dv, a3, "S3-E1", "ENTREGAR", "PEND", 1, 1)
    h32, _ = evento(dv, a3, "S3-E2", "ACTIVAR", "ENTREG", 2, 0)
    conciliar(dv, plazo=120)
    chequeo("S3", estado_h(dv, h31)[0] == "Pendiente" and estado_h(dv, h32)[0] == "Pendiente",
            f"sin foto y sin vencer, ambos esperan: E1 {estado_h(dv, h31)}, E2 {estado_h(dv, h32)}")
    conciliar(dv, plazo=0)
    chequeo("S3", estado_h(dv, h31) == ("Para revision", "foto faltante") and estado_h(dv, h32) == ("Para revision", "depende de un evento en revision"),
            f"vencido: E1 {estado_h(dv, h31)}, E2 {estado_h(dv, h32)}")
    subir_imagen(dv, e31[0], foto(5))
    conciliar(dv, plazo=0)
    chequeo("S3", estado_h(dv, h31)[0] == "Validado" and estado_h(dv, h32)[0] == "Validado" and etapa(dv, a3) == "ACTIV",
            f"llega la foto: E1 {estado_h(dv, h31)}, E2 {estado_h(dv, h32)}, etapa {etapa(dv, a3)}")

    # S4 llegada invertida
    a4 = asignacion(dv, "S4")
    h42, _ = evento(dv, a4, "S4-E2", "ACTIVAR", "ENTREG", 2, 0)
    time.sleep(2)
    h41, e41 = evento(dv, a4, "S4-E1", "ENTREGAR", "PEND", 1, 1)
    subir_imagen(dv, e41[0], foto(6))
    conciliar(dv, plazo=120)
    chequeo("S4", estado_h(dv, h41)[0] == "Validado" and estado_h(dv, h42)[0] == "Validado" and etapa(dv, a4) == "ACTIV",
            f"E2 llego primero; por secuencia: E1 {estado_h(dv, h41)}, E2 {estado_h(dv, h42)}, etapa {etapa(dv, a4)}")

    # S5 idempotencia
    antes = {h: leer(dv, T_HISTORIAL, h, ["modifiedon"])["modifiedon"] for h in (h1, h2, h31, h32, h41, h42)}
    r5 = conciliar(dv, plazo=0)
    despues = {h: leer(dv, T_HISTORIAL, h, ["modifiedon"])["modifiedon"] for h in antes}
    chequeo("S5", antes == despues and r5.get("Validados") == 0 and r5.get("Huellas") == 0,
            f"otra corrida no escribe: validados={r5.get('Validados')} huellas={r5.get('Huellas')}")

    # S6 rendimiento
    n = int(sys.argv[sys.argv.index("--rendimiento") + 1]) if "--rendimiento" in sys.argv else 10
    if n:
        lote = foto(99)
        for i in range(n):
            a = asignacion(dv, f"S6-{i}")
            _, evs = evento(dv, a, f"S6-{i}", "ENTREGAR", "PEND", 1, 3)
            for ev in evs:
                subir_imagen(dv, ev, lote)
        r6 = conciliar(dv, plazo=120)
        out["S6_conciliar"] = r6
        ms = r6.get("Milisegundos", 0)
        por_ev = ms / max(r6.get("Huellas", 1), 1)
        cap = int(90000 / por_ev) if por_ev else 0
        chequeo("S6", r6.get("Validados") == n and r6.get("Huellas") == 3 * n,
                f"{n} entregas x 3 fotos ({len(lote)} bytes c/u): {ms} ms en el servidor, {por_ev:.0f} ms por evidencia, "
                f"~{cap} evidencias por llamada de 90 s")
        out["S6_resumen"] = {"entregas": n, "bytes_por_foto": len(lote), "ms": ms, "ms_por_evidencia": round(por_ev),
                             "evidencias_por_90s": cap}

    os.makedirs(RES, exist_ok=True)
    ruta = os.path.join(RES, f"spike-c01-{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(ruta, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    malos = sum(1 for v in out["escenarios"].values() for c in v if not c["ok"])
    return salida("verificado" if ok else "difiere", "spike-c01 Conciliar", f"{malos} chequeos fallidos; detalle en {ruta}")


if __name__ == "__main__":
    sys.exit(main())
