#!/usr/bin/env python3
"""Cambia un requisito de la configuracion SIN tocar codigo (demuestra la configurabilidad y sirve para la prueba I3b: el
servidor rechaza un evento que el telefono creo con la configuracion vieja).

    python3 herramientas/configurar_requisito.py --accion ENTREGAR --slot foto3 --obligatorio si|no

Verifica releyendo la fila. La app lo recibe en la proxima sincronizacion.
"""
import argparse
import sys

from lib import *  # noqa: F401,F403
from modelo import p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--accion", required=True)
    ap.add_argument("--slot", required=True)
    ap.add_argument("--obligatorio", required=True, choices=["si", "no"])
    a = ap.parse_args()
    dv = cliente()
    est, b, _ = dv.call("GET", f"{SET[T_REQUISITO]}?$select={T_REQUISITO}id,{p('rq_obligatorio')}&$filter={p('rq_accioncodigo')} eq '{a.accion}' and {p('rq_slot')} eq '{a.slot}'")
    exigir(est, b, "leer requisito")
    if len(b["value"]) != 1:
        return salida("error", "configurar_requisito", f"{len(b['value'])} requisitos para {a.accion}/{a.slot}")
    rid = b["value"][0][T_REQUISITO + "id"]
    valor = a.obligatorio == "si"
    est, r, _ = dv.call("PATCH", f"{SET[T_REQUISITO]}({rid})", {p("rq_obligatorio"): valor})
    exigir(est, r, "actualizar")
    est, b, _ = dv.call("GET", f"{SET[T_REQUISITO]}({rid})?$select={p('rq_obligatorio')}")
    return salida("ok" if b[p("rq_obligatorio")] == valor else "difiere", "configurar_requisito", f"{a.accion}/{a.slot}: obligatorio releido = {b[p('rq_obligatorio')]}")


if __name__ == "__main__":
    sys.exit(main())
