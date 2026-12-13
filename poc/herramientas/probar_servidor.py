#!/usr/bin/env python3
"""Prueba del lado servidor (sin telefonos): ejercita las reglas del plugin contra el entorno real con registros de prueba propios
(referencia DBAC-TEST-...), y los borra al terminar (solo los suyos).

    python3 herramientas/probar_servidor.py [--conservar]

Casos: (1) accion valida -> Aceptado y la asignacion avanza de etapa; (2) falta una foto obligatoria -> rechazo;
(3) con las fotos (JPEG 640x480 generado) -> Aceptado, y la foto se lee de vuelta; (4) la asignacion se reasigna a un equipo de
pruebas y el evento se rechaza (I3); (5) modo "marcar": el registro entra con estado Rechazado y motivo; (6) retencion (borrar fotos).
"""
import base64
import io
import sys
import time
import uuid

from lib import *  # noqa: F401,F403
from modelo import p
from inst_plugin import PASOS


def jpeg(w=640, h=480):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), (240, 240, 240))
    d = ImageDraw.Draw(im)
    d.text((20, 20), "DOCUMENTO DE PRUEBA - sin datos reales", fill=(0, 0, 0))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


def main():
    dv = cliente()
    conservar = "--conservar" in sys.argv
    resultados = []
    est, b, _ = dv.call("GET", "WhoAmI")
    yo = b["UserId"]
    est, b, _ = dv.call("GET", "businessunits?$select=businessunitid&$filter=parentbusinessunitid eq null")
    bu = b["value"][0]["businessunitid"]
    est, b, _ = dv.call("GET", "teams?$select=teamid&$filter=name eq 'DBAC PoC - equipo de pruebas'")
    if b["value"]:
        equipo = b["value"][0]["teamid"]
    else:
        est, resp, _ = dv.call("POST", "teams", {"name": "DBAC PoC - equipo de pruebas", "teamtype": 0,
                               "businessunitid@odata.bind": f"/businessunits({bu})"}, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear equipo de pruebas")
        equipo = resp["teamid"]
    est, b, _ = dv.call("GET", f"roles?$select=roleid&$filter=name eq '{ROL}'")
    rol = b["value"][0]["roleid"]
    est, b, _ = dv.call("GET", f"teams({equipo})/teamroles_association?$select=roleid&$filter=roleid eq {rol}")
    if not b["value"]:
        est, resp, _ = dv.call("POST", f"teams({equipo})/teamroles_association/$ref", {"@odata.id": f"{dv.api}roles({rol})"})
        exigir(est, resp, "dar el rol de la PoC al equipo de pruebas")
    est, b, _ = dv.call("GET", f"{SET[T_TIPO]}?$select={T_TIPO}id&$filter={p('tp_codigo')} eq 'ENT_TARJETA'")
    tipo = b["value"][0][T_TIPO + "id"]
    def etapa(cod):
        est, b, _ = dv.call("GET", f"{SET[T_ETAPA]}?$select={T_ETAPA}id&$filter={p('et_codigo')} eq '{cod}' and {p('et_tipocodigo')} eq 'ENT_TARJETA'")
        return b["value"][0][T_ETAPA + "id"]
    def accion(cod):
        est, b, _ = dv.call("GET", f"{SET[T_ACCION]}?$select={T_ACCION}id&$filter={p('ac_codigo')} eq '{cod}'")
        return b["value"][0][T_ACCION + "id"]
    creadas = []
    def asignacion(ref, cod_etapa):
        est, resp, _ = dv.call("POST", SET[T_ASIGNACION], {
            p("as_referencia"): ref, p("as_maetar03"): "****-****-****-0000", p("as_ultimos4"): "0000", p("as_cliente"): "Prueba (ficticio)",
            p("as_zona"): "Zona Prueba", p("as_tipocodigo"): "ENT_TARJETA", p("as_etapacodigo"): cod_etapa, p("as_abierta"): True,
            f"{p('as_tipoid')}@odata.bind": f"/{SET[T_TIPO]}({tipo})", f"{p('as_etapaid')}@odata.bind": f"/{SET[T_ETAPA]}({etapa(cod_etapa)})",
            "ownerid@odata.bind": f"/systemusers({yo})"}, cabeceras={"Prefer": "return=representation"})
        exigir(est, resp, "crear asignacion de prueba")
        creadas.append(resp[T_ASIGNACION + "id"])
        return resp[T_ASIGNACION + "id"]
    def evento(asig, acc, **extra):
        cuerpo = {p("ev_nombre"): "TEST " + uuid.uuid4().hex[:8], p("ev_clientid"): str(uuid.uuid4()),
                  p("ev_fechadispositivo"): time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  f"{p('ev_asignacionid')}@odata.bind": f"/{SET[T_ASIGNACION]}({asig})",
                  f"{p('ev_accionid')}@odata.bind": f"/{SET[T_ACCION]}({accion(acc)})"}
        cuerpo.update(extra)
        return dv.call("POST", SET[T_EVENTO], cuerpo, cabeceras={"Prefer": "return=representation"})
    def leer_asig(a):
        est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}({a})?$select={p('as_etapacodigo')},{p('as_abierta')},_ownerid_value")
        return b
    def ver(nombre, cond, detalle):
        resultados.append((nombre, cond, detalle))
        print(f"  [{'OK ' if cond else 'MAL'}] {nombre}: {detalle}")

    foto = base64.b64encode(jpeg()).decode()
    # 1 accion valida
    a1 = asignacion("DBAC-TEST-0001", "ASIGNADA")
    est, ev, _ = evento(a1, "INICIAR_RUTA", **{p("ev_latitud"): 12.136, p("ev_longitud"): -86.251})
    ok1 = est < 300 and ev.get(p("ev_estadovalidacion")) == EV_ACEPTADO
    ver("1 accion valida", ok1, f"HTTP {est}, estado={ev.get(p('ev_estadovalidacion'))}, fechaservidor={'si' if ev.get(p('ev_fechaservidor')) else 'no'}")
    ver("1b la asignacion avanzo a EN_RUTA", leer_asig(a1)[p("as_etapacodigo")] == "EN_RUTA", str(leer_asig(a1)[p("as_etapacodigo")]))
    # 2 el evento declara menos fotos que las obligatorias
    a2 = asignacion("DBAC-TEST-0002", "EN_RUTA")
    gps = {p("ev_latitud"): 12.1, p("ev_longitud"): -86.2}
    est, ev, _ = evento(a2, "ENTREGAR", **gps, **{p("ev_nfotos"): 1})
    ver("2 declara 1 foto y la accion exige 2 -> rechazo", est >= 400 and "Falta lo obligatorio" in str(ev), f"HTTP {est}: {str(ev.get('error', ev))[:170]}")
    # 2b foto en el Create (no primaria) -> Dataverse la rechaza
    est, ev, _ = evento(a2, "ENTREGAR", **gps, **{p("ev_nfotos"): 3, p("ev_foto2"): foto})
    ver("2b foto NO primaria en el Create: Dataverse la rechaza (hallazgo)", est >= 400 and "Non-primary" in str(ev), f"HTTP {est}: {str(ev.get('error', ev))[:150]}")
    # 3 create con nfotos=3 -> Pendiente; las fotos llegan por Update -> Aceptado
    est, ev, _ = evento(a2, "ENTREGAR", **gps, **{p("ev_nfotos"): 3})
    eid = ev.get(T_EVENTO + "id")
    ver("3 create sin bytes de foto, nfotos=3 -> Pendiente", est < 300 and ev.get(p("ev_estadovalidacion")) == EV_PENDIENTE, f"HTTP {est}, estado={ev.get(p('ev_estadovalidacion'))}")
    if eid:
        est1, _r, _ = dv.call("PATCH", f"{SET[T_EVENTO]}({eid})", {p("ev_foto1"): foto})
        est, e1, _ = dv.call("GET", f"{SET[T_EVENTO]}({eid})?$select={p('ev_estadovalidacion')}")
        ver("3a llega foto1 -> sigue Pendiente", est1 < 300 and e1[p("ev_estadovalidacion")] == EV_PENDIENTE, f"PATCH {est1}, estado={e1.get(p('ev_estadovalidacion'))}")
        dv.call("PATCH", f"{SET[T_EVENTO]}({eid})", {p("ev_foto2"): foto})
        est, e1, _ = dv.call("GET", f"{SET[T_EVENTO]}({eid})?$select={p('ev_estadovalidacion')}")
        ver("3b llega foto2 (ya estan las obligatorias) -> Aceptado", e1[p("ev_estadovalidacion")] == EV_ACEPTADO, f"estado={e1.get(p('ev_estadovalidacion'))}")
        dv.call("PATCH", f"{SET[T_EVENTO]}({eid})", {p("ev_foto3"): foto})
        ver("3c la asignacion se cerro (ENTREGADA)", leer_asig(a2)[p("as_abierta")] is False, str(leer_asig(a2)))
        est, data = descargar_imagen(dv, f"{SET[T_EVENTO]}({eid})/{p('ev_foto1')}")
        from PIL import Image
        dim = Image.open(io.BytesIO(data)).size if est == 200 else None
        ver("3d la foto se lee de vuelta a resolucion completa", est == 200 and dim == (640, 480), f"HTTP {est}, dimensiones {dim}, {len(data) if est == 200 else 0} bytes")
    # 3e declaradas 2, llegan foto1 y foto3 (falta foto2 obligatoria) -> Rechazado
    a3 = asignacion("DBAC-TEST-0003", "EN_RUTA")
    est, ev, _ = evento(a3, "ENTREGAR", **gps, **{p("ev_nfotos"): 2})
    e3 = ev.get(T_EVENTO + "id")
    if e3:
        dv.call("PATCH", f"{SET[T_EVENTO]}({e3})", {p("ev_foto1"): foto})
        dv.call("PATCH", f"{SET[T_EVENTO]}({e3})", {p("ev_foto3"): foto})
        est, e1, _ = dv.call("GET", f"{SET[T_EVENTO]}({e3})?$select={p('ev_estadovalidacion')},{p('ev_motivorechazo')}")
        ver("3e llegaron las declaradas pero falta una obligatoria -> Rechazado", e1[p("ev_estadovalidacion")] == EV_RECHAZADO, f"estado={e1.get(p('ev_estadovalidacion'))}, motivo={str(e1.get(p('ev_motivorechazo')))[:70]}")
    # 4 reasignacion
    a4 = asignacion("DBAC-TEST-0004", "ASIGNADA")
    est, _r, _ = dv.call("PATCH", f"{SET[T_ASIGNACION]}({a4})", {"ownerid@odata.bind": f"/teams({equipo})"})
    exigir(est, _r, "reasignar al equipo de pruebas")
    est, ev, _ = evento(a4, "INICIAR_RUTA", **{p("ev_latitud"): 12.1, p("ev_longitud"): -86.2})
    ver("4 asignacion reasignada -> rechazo", est >= 400 and "reasignada" in str(ev), f"HTTP {est}: {str(ev.get('error', ev))[:160]}")
    # 5 modo marcar
    paso = [x for x in PASOS if x["tipo"].endswith("ValidarEvento")][0]
    est, b, _ = dv.call("GET", f"sdkmessageprocessingsteps?$select=sdkmessageprocessingstepid,configuration&$filter=name eq '{paso['nombre']}'")
    sid, cfg_orig = b["value"][0]["sdkmessageprocessingstepid"], b["value"][0].get("configuration")
    dv.call("PATCH", f"sdkmessageprocessingsteps({sid})", {"configuration": "modo=marcar;fotos=1"})
    time.sleep(3)
    try:
        est, ev, _ = evento(a4, "INICIAR_RUTA", **{p("ev_latitud"): 12.1, p("ev_longitud"): -86.2})
        ver("5 modo marcar: entra con estado Rechazado", est < 300 and ev.get(p("ev_estadovalidacion")) == EV_RECHAZADO and bool(ev.get(p("ev_motivorechazo"))),
            f"HTTP {est}, estado={ev.get(p('ev_estadovalidacion'))}, motivo={str(ev.get(p('ev_motivorechazo')))[:80]}")
        ver("5b la asignacion NO avanza", leer_asig(a4)[p("as_etapacodigo")] == "ASIGNADA", str(leer_asig(a4)[p("as_etapacodigo")]))
    finally:
        dv.call("PATCH", f"sdkmessageprocessingsteps({sid})", {"configuration": cfg_orig or paso["config"]})
    est, b, _ = dv.call("GET", f"sdkmessageprocessingsteps({sid})?$select=configuration")
    ver("5c configuracion del paso restaurada", b.get("configuration") == (cfg_orig or paso["config"]), str(b.get("configuration")))
    # limpieza (solo lo propio)
    if not conservar:
        for a in creadas:
            est, b, _ = dv.call("GET", f"{SET[T_EVENTO]}?$select={T_EVENTO}id&$filter=_{p('ev_asignacionid')}_value eq {a}")
            for e in b.get("value", []):
                dv.call("DELETE", f"{SET[T_EVENTO]}({e[T_EVENTO + 'id']})")
            dv.call("DELETE", f"{SET[T_ASIGNACION]}({a})")
        print(f"  limpieza: {len(creadas)} asignaciones de prueba (y sus eventos) borradas")
    malos = [r for r in resultados if not r[1]]
    return salida("ok" if not malos else "difiere", "probar_servidor", f"{len(resultados) - len(malos)}/{len(resultados)} verificaciones correctas")


if __name__ == "__main__":
    sys.exit(main())
