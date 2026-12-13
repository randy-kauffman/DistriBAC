#!/usr/bin/env python3
"""Instala y verifica la PoC DistriBAC en el entorno (idempotente).

    python3 herramientas/instalar.py                      # instala lo que falte y verifica
    python3 herramientas/instalar.py --solo-verificar     # solo lee; no escribe nada
    python3 herramientas/instalar.py --etapas modelo,config   # subconjunto

Etapas, en orden: modelo, config, rol, plugin, offline.
Ultima linea de la salida: JSON {estado, componente, detalle}. estado: ok | difiere | error.
"""
import argparse
import importlib
import sys
import traceback

from lib import *  # noqa: F401,F403

ETAPAS = ["modelo", "config", "rol", "plugin", "offline"]


def etapa_modelo(dv, escribir):
    import inst_modelo as m
    r = m.asegurar_solucion(dv, escribir)
    if escribir:
        sol_ok = True
    r += m.asegurar_tablas(dv, escribir)
    r += m.asegurar_relaciones(dv, escribir)
    r += m.asegurar_imagenes(dv, escribir)
    r += m.asegurar_nombres(dv, escribir)
    r += m.asegurar_etiquetas(dv, escribir)
    if escribir:
        publicar(dv)
    r += m.verificar_relaciones(dv)
    r += m.verificar_imagenes(dv)
    return r


def etapa_config(dv, escribir):
    import inst_config as m
    return m.asegurar_configuracion(dv, escribir)


def etapa_rol(dv, escribir):
    import inst_rol as m
    return m.asegurar_rol(dv, escribir)


def etapa_plugin(dv, escribir):
    import inst_plugin as m
    return m.asegurar_plugin(dv, escribir)


def etapa_offline(dv, escribir):
    import inst_offline as m
    return m.asegurar_perfil(dv, escribir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-verificar", action="store_true")
    ap.add_argument("--etapas", default=",".join(ETAPAS))
    a = ap.parse_args()
    escribir = not a.solo_verificar
    dv = cliente()
    todo, malos = [], 0
    for e in a.etapas.split(","):
        print(f"--- etapa {e} ({'escritura' if escribir else 'solo lectura'})", flush=True)
        try:
            res = globals()["etapa_" + e](dv, escribir)
        except Exception as ex:  # noqa: BLE001
            traceback.print_exc()
            return salida("error", e, str(ex)[:600])
        for comp, est, det in res:
            print(f"  [{est:11}] {comp}: {det}")
            if est in ("difiere", "falta"):
                malos += 1
        todo += res
    resumen = {}
    for _, est, _ in todo:
        resumen[est] = resumen.get(est, 0) + 1
    return salida("ok" if not malos else "difiere", "instalar" + ("(solo-verificar)" if not escribir else ""),
                  f"{len(todo)} componentes: {resumen}")


if __name__ == "__main__":
    sys.exit(main())
