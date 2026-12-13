#!/usr/bin/env python3
"""Reasigna N asignaciones abiertas de un oficial a otro dueno, para provocar el rechazo de la prueba I3
(el supervisor reasigna la tarjeta mientras el oficial estaba sin conexion).

    python3 herramientas/reasignar.py --desde oficial@dominio.com --n 3                 # al equipo de pruebas 'DBAC PoC - equipo de pruebas'
    python3 herramientas/reasignar.py --desde oficial@dominio.com --hacia otro@dominio.com --n 3
    python3 herramientas/reasignar.py --desde oficial@dominio.com --referencias DBAC-1A2B-0001,DBAC-1A2B-0002
    python3 herramientas/reasignar.py --desde oficial@dominio.com --revertir            # devuelve al oficial SOLO sus asignaciones (sello de su UPN) que estan en el equipo de pruebas

Por defecto toma las primeras N abiertas por referencia (o las indicadas con --referencias). Solo toca filas DBAC-*; nada mas.
"""
import argparse
import sys

from lib import *  # noqa: F401,F403
from modelo import p

EQUIPO = "DBAC PoC - equipo de pruebas"


def equipo_pruebas(dv):
    est, b, _ = dv.call("GET", f"teams?$select=teamid&$filter=name eq '{EQUIPO}'")
    exigir(est, b, "leer equipo")
    if b["value"]:
        return b["value"][0]["teamid"]
    est, r, _ = dv.call("GET", "businessunits?$select=businessunitid&$filter=parentbusinessunitid eq null")
    bu = r["value"][0]["businessunitid"]
    est, resp, _ = dv.call("POST", "teams", {"name": EQUIPO, "teamtype": 0, "businessunitid@odata.bind": f"/businessunits({bu})"},
                           cabeceras={"Prefer": "return=representation"})
    exigir(est, resp, "crear equipo")
    est, rol, _ = dv.call("GET", f"roles?$select=roleid&$filter=name eq '{ROL}'")
    est, resp2, _ = dv.call("POST", f"teams({resp['teamid']})/teamroles_association/$ref", {"@odata.id": f"{dv.api}roles({rol['value'][0]['roleid']})"})
    exigir(est, resp2, "rol al equipo")
    return resp["teamid"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", required=True)
    ap.add_argument("--hacia")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--referencias")
    ap.add_argument("--revertir", action="store_true")
    ap.add_argument("--autoprueba", action="store_true", help="verifica reasignar/revertir con registros propios del usuario de servicio")
    a = ap.parse_args()
    dv = cliente()
    if a.autoprueba:
        from cargar_datos import cargar_usuario, mapas_config
        import hashlib
        tipos, etapas = mapas_config(dv)
        est, w, _ = dv.call("GET", "WhoAmI")
        yo = {"systemuserid": w["UserId"], "domainname": "autoprueba-reasignar"}
        cargar_usuario(dv, yo, 3, tipos, etapas, True)
        sello = hashlib.sha1(b"autoprueba-reasignar").hexdigest()[:4].upper()
        flt = f"startswith({p('as_referencia')},'DBAC-{sello}-')"
        eq = equipo_pruebas(dv)
        est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select={p('as_referencia')}&$filter={flt}")
        for f in b["value"]:
            dv.call("PATCH", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})", {"ownerid@odata.bind": f"/teams({eq})"})
        est, c, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select=_ownerid_value&$filter={flt}")
        en_equipo = all(x["_ownerid_value"] == eq for x in c["value"])
        for f in b["value"]:
            dv.call("PATCH", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})", {"ownerid@odata.bind": f"/systemusers({yo['systemuserid']})"})
        est, c, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select=_ownerid_value&$filter={flt}")
        vueltas = all(x["_ownerid_value"] == yo["systemuserid"] for x in c["value"])
        for f in b["value"]:
            dv.call("DELETE", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})")
        return salida("ok" if en_equipo and vueltas and len(b["value"]) == 3 else "difiere", "reasignar(autoprueba)", f"3 asignaciones: al equipo={en_equipo}, de vuelta al dueno={vueltas}; borradas")
    try:
        origen = usuario_por_upn(dv, a.desde)
        if a.hacia:
            u = usuario_por_upn(dv, a.hacia)
            dest, destino_txt = f"/systemusers({u['systemuserid']})", u["fullname"]
        else:
            dest, destino_txt = f"/teams({equipo_pruebas(dv)})", EQUIPO
        if a.revertir:
            est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select={p('as_referencia')}&$filter=startswith({p('as_referencia')},'DBAC-{__import__('hashlib').sha1(a.desde.lower().encode()).hexdigest()[:4].upper()}-') and _ownerid_value eq {equipo_pruebas(dv)}")
            exigir(est, b, "leer asignaciones del equipo")
            filas = b["value"]
            nuevo = f"/systemusers({origen['systemuserid']})"
            hechas = 0
            for f in filas:
                est, r, _ = dv.call("PATCH", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})", {"ownerid@odata.bind": nuevo})
                exigir(est, r, "revertir")
                hechas += 1
            return salida("ok", "reasignar", f"{hechas} asignaciones devueltas a {origen['fullname']}")
        if a.referencias:
            refs = [x.strip() for x in a.referencias.split(",") if x.strip()]
            filtro = " or ".join(f"{p('as_referencia')} eq '{r}'" for r in refs)
            filtro = f"({filtro}) and _ownerid_value eq {origen['systemuserid']}"
        else:
            filtro = f"startswith({p('as_referencia')},'DBAC-') and {p('as_abierta')} eq true and _ownerid_value eq {origen['systemuserid']}"
        est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select={p('as_referencia')},{p('as_etapacodigo')}&$filter={filtro}&$orderby={p('as_referencia')}&$top={a.n if not a.referencias else 100}")
        exigir(est, b, "leer asignaciones")
        filas = b["value"]
        if not filas:
            return salida("error", "reasignar", "no hay asignaciones abiertas de ese oficial que reasignar")
        hechas = []
        for f in filas:
            est, r, _ = dv.call("PATCH", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})", {"ownerid@odata.bind": dest})
            exigir(est, r, "reasignar")
            est, chk, _ = dv.call("GET", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})?$select=_ownerid_value")
            if chk["_ownerid_value"] == origen["systemuserid"]:
                raise RuntimeError("la relectura muestra que el dueno no cambio")
            hechas.append(f[p("as_referencia")])
        for h in hechas:
            print("  reasignada:", h)
        return salida("ok", "reasignar", f"{len(hechas)} asignaciones de {origen['fullname']} -> {destino_txt} (dueno releido)")
    except (LookupError, RuntimeError) as e:
        return salida("error", "reasignar", str(e)[:500])


if __name__ == "__main__":
    sys.exit(main())
