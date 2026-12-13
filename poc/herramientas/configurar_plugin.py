#!/usr/bin/env python3
"""Cambia la configuracion del paso ValidarEvento sin recompilar (comparar patrones de la prueba I3).

    python3 herramientas/configurar_plugin.py --ver
    python3 herramientas/configurar_plugin.py --modo rechazar|marcar [--fotos 1|0]

  --modo rechazar : el servidor lanza excepcion; el reproductor offline revierte el registro y escribe un Sync Error (por defecto).
  --modo marcar   : el servidor acepta el registro con estado Rechazado y el motivo (patron de cobranza-movil): la app lo VE.
  --fotos 0       : no exige la declaracion de fotos en el Create.
Verifica releyendo el paso. Solo toca el paso de esta PoC.
"""
import argparse
import sys

from lib import *  # noqa: F401,F403
from inst_plugin import PASOS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ver", action="store_true")
    ap.add_argument("--modo", choices=["rechazar", "marcar"])
    ap.add_argument("--fotos", choices=["0", "1"])
    a = ap.parse_args()
    dv = cliente()
    paso = [x for x in PASOS if x["tipo"].endswith("ValidarEvento")][0]
    est, b, _ = dv.call("GET", f"sdkmessageprocessingsteps?$select=sdkmessageprocessingstepid,configuration&$filter=name eq '{paso['nombre']}'")
    exigir(est, b, "leer paso")
    if not b["value"]:
        return salida("error", "configurar_plugin", "el paso no esta registrado: correr instalar.py")
    sid, actual = b["value"][0]["sdkmessageprocessingstepid"], b["value"][0].get("configuration") or ""
    cfg = dict(kv.split("=") for kv in actual.split(";") if "=" in kv)
    if a.ver or not (a.modo or a.fotos):
        return salida("ok", "configurar_plugin", f"configuracion actual: '{actual}'")
    if a.modo:
        cfg["modo"] = a.modo
    if a.fotos:
        cfg["fotos"] = a.fotos
    nueva = ";".join(f"{k}={v}" for k, v in cfg.items())
    est, r, _ = dv.call("PATCH", f"sdkmessageprocessingsteps({sid})", {"configuration": nueva})
    exigir(est, r, "actualizar paso")
    est, b, _ = dv.call("GET", f"sdkmessageprocessingsteps({sid})?$select=configuration")
    return salida("ok" if b.get("configuration") == nueva else "difiere", "configurar_plugin", f"configuracion releida: '{b.get('configuration')}' (antes '{actual}')")


if __name__ == "__main__":
    sys.exit(main())
