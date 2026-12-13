#!/usr/bin/env python3
"""Comparte la canvas app 'DistriBAC PoC' con los usuarios indicados (acceso de lectura/ejecucion) por el mensaje GrantAccess de Dataverse
y verifica con RetrieveSharedPrincipalsAndAccess.

    python3 herramientas/compartir_app.py --upn oficial1@dominio.com --upn oficial2@dominio.com

OJO (no verificado todavia contra un entorno con la app importada): si Power Apps no refleja este acceso en el telefono, compartir desde
make.powerapps.com -> Apps -> DistriBAC PoC -> Compartir (paso 1.7 de la guia). Este script solo AGREGA acceso; nunca lo quita.
"""
import argparse
import sys

from lib import *  # noqa: F401,F403


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upn", action="append", required=True)
    a = ap.parse_args()
    dv = cliente()
    est, b, _ = dv.call("GET", f"canvasapps?$select=canvasappid,displayname&$filter=displayname eq '{APP_NOMBRE_VISIBLE}'")
    exigir(est, b, "buscar app")
    if len(b["value"]) != 1:
        return salida("error", "compartir_app", f"hay {len(b['value'])} apps '{APP_NOMBRE_VISIBLE}' (se espera 1): desplegar la app primero")
    app = b["value"][0]["canvasappid"]
    hechos = []
    try:
        for upn in a.upn:
            u = usuario_por_upn(dv, upn)
            est, r, _ = dv.call("POST", "GrantAccess", {
                "Target": {"@odata.type": "Microsoft.Dynamics.CRM.canvasapp", "canvasappid": app},
                "PrincipalAccess": {"Principal": {"@odata.type": "Microsoft.Dynamics.CRM.systemuser", "systemuserid": u["systemuserid"]},
                                    "AccessMask": "ReadAccess"}})
            if est >= 300:
                return salida("error", "compartir_app", f"GrantAccess HTTP {est}: {str(r)[:300]}. Compartir a mano (guia 1.7)")
            est, c, _ = dv.call("GET", f"RetrieveSharedPrincipalsAndAccess(Target=@t)?@t={{'@odata.id':'canvasapps({app})'}}")
            ok = est == 200 and any((x["Principal"].get("systemuserid") or x["Principal"].get("ownerid")) == u["systemuserid"] for x in c.get("PrincipalAccesses", []))
            hechos.append((u["fullname"], ok))
            print(f"  {u['fullname']}: acceso releido={ok}")
        return salida("ok" if all(o for _, o in hechos) else "difiere", "compartir_app", f"{len(hechos)} usuarios; verificados={[o for _, o in hechos]}")
    except LookupError as e:
        return salida("error", "compartir_app", str(e))


if __name__ == "__main__":
    sys.exit(main())
