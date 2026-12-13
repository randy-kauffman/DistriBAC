#!/usr/bin/env python3
"""Escenarios del spike S-ASG contra Dev. Deja el detalle en resultados-<fecha>.json. Ultima linea: JSON {estado, componente, detalle}.

Arma un padre P con dos hijos (H1, H2, relacion parental) y dos items (A, B, relacion referencial a P), todos de user11.
  E1  PATCH ownerid de A                          -> que pasos de la sonda se disparan (Assign, Update, ambos)
  E2  PATCH ownerid + otra columna de A           -> se parte en dos invocaciones?
  E3  A.modo=arrastrar: PATCH ownerid de A        -> la sonda reasigna B y P con AssignRequest; H1/H2 siguen a P por cascada
  E4  A.modo=arrastrar_update: PATCH ownerid de A -> lo mismo con Update de ownerid anidado
  E5  A.modo=fallar: PATCH ownerid de A           -> la sonda arrastra y lanza: nada tiene que cambiar, ni quedar log
"""
import datetime
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(AQUI)), "poc", "herramientas"))
from lib import exigir, salida, cliente  # noqa: E402

P = "sanic_dbac_s2_"
SET = {"padre": P + "padres", "hijo": P + "hijos", "item": P + "items", "log": P + "logs"}
U11, U12 = "user11@55xljh.onmicrosoft.com", "user12@55xljh.onmicrosoft.com"


def uid(dv, upn):
    est, b, _ = dv.call("GET", f"systemusers?$select=systemuserid&$filter=domainname eq '{upn}'")
    exigir(est, b, upn)
    return b["value"][0]["systemuserid"]


def crear(dv, conjunto, cuerpo):
    est, b, cab = dv.call("POST", conjunto, cuerpo, cabeceras={"Prefer": "return=representation"})
    exigir(est, b, "crear " + conjunto)
    return b[conjunto[:-1] + "id"]


def dueno(dv, conjunto, i):
    est, b, _ = dv.call("GET", f"{conjunto}({i})?$select=_ownerid_value")
    exigir(est, b, "leer dueno")
    return b["_ownerid_value"]


def logs(dv, ids):
    filtro = " or ".join(f"{P}registro eq '{i}'" for i in ids)
    est, b, _ = dv.call("GET", f"{SET['log']}?$select={P}logid,{P}mensaje,{P}entidad,{P}etapa,{P}profundidad,{P}padremensaje,"
                               f"{P}padreentidad,{P}registro,{P}atributos,createdon&$filter={filtro}&$orderby=createdon asc")
    exigir(est, b, "leer logs")
    return b["value"]


def nuevos(dv, ids, vistos, nombres):
    out = []
    for x in logs(dv, ids):
        if x[P + "logid"] in vistos:
            continue
        vistos.add(x[P + "logid"])
        out.append({"mensaje": x[P + "mensaje"], "tabla": x[P + "entidad"].replace(P, ""), "registro": nombres.get(x[P + "registro"], "?"),
                    "profundidad": x[P + "profundidad"], "padre": f"{x[P + 'padremensaje']} {x[P + 'padreentidad'].replace(P, '')}".strip(),
                    "atributos": x[P + "atributos"]})
    return out


def patch(dv, conjunto, i, cuerpo):
    return dv.call("PATCH", f"{conjunto}({i})", cuerpo)


def main():
    dv = cliente()
    u11, u12 = uid(dv, U11), uid(dv, U12)
    bind = lambda u: {"ownerid@odata.bind": f"/systemusers({u})"}  # noqa: E731
    marca = datetime.datetime.now().strftime("%H%M%S")
    pid = crear(dv, SET["padre"], {P + "nombre": f"P-{marca}", **bind(u11)})
    h1 = crear(dv, SET["hijo"], {P + "nombre": f"H1-{marca}", f"{P}padreid@odata.bind": f"/{SET['padre']}({pid})", **bind(u11)})
    h2 = crear(dv, SET["hijo"], {P + "nombre": f"H2-{marca}", f"{P}padreid@odata.bind": f"/{SET['padre']}({pid})", **bind(u11)})
    a = crear(dv, SET["item"], {P + "nombre": f"A-{marca}", P + "modo": "", f"{P}padreid@odata.bind": f"/{SET['padre']}({pid})", **bind(u11)})
    b = crear(dv, SET["item"], {P + "nombre": f"B-{marca}", P + "modo": "", f"{P}padreid@odata.bind": f"/{SET['padre']}({pid})", **bind(u11)})
    nombres = {pid: "P", h1: "H1", h2: "H2", a: "A", b: "B"}
    ids = list(nombres)
    vistos = set(x[P + "logid"] for x in logs(dv, ids))
    quien = {u11: "user11", u12: "user12"}

    def foto():
        return {n: quien.get(dueno(dv, SET[{"P": "padre", "H1": "hijo", "H2": "hijo", "A": "item", "B": "item"}[n]], i), "otro")
                for i, n in nombres.items()}

    res = {"marca": marca, "escenarios": {}}

    def correr(clave, cuerpo):
        est, resp, _ = patch(dv, SET["item"], a, cuerpo)
        res["escenarios"][clave] = {"http": est, "error": resp.get("error") if isinstance(resp, dict) else None,
                                    "invocaciones": nuevos(dv, ids, vistos, nombres), "duenos": foto()}

    correr("E1 PATCH ownerid", bind(u12))
    correr("E2 PATCH ownerid + nota", {**bind(u11), P + "nota": "x"})
    patch(dv, SET["item"], a, {P + "modo": "arrastrar"})
    correr("E3 arrastrar con AssignRequest", bind(u12))
    patch(dv, SET["item"], a, {P + "modo": "arrastrar_update"})
    correr("E4 arrastrar con Update", bind(u11))
    patch(dv, SET["item"], a, {P + "modo": "fallar"})
    antes = foto()
    correr("E5 fallar", bind(u12))
    res["escenarios"]["E5 fallar"]["duenos_antes"] = antes

    ruta = os.path.join(AQUI, f"resultados-{datetime.datetime.now():%Y%m%d-%H%M%S}.json")
    json.dump(res, open(ruta, "w"), indent=2, ensure_ascii=False)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return salida("ok", "spike S-ASG", f"resultados en {os.path.basename(ruta)}")


if __name__ == "__main__":
    sys.exit(main())
