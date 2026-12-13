#!/usr/bin/env python3
"""Asigna el rol 'SR - DBAC - Oficial PoC' a los usuarios indicados y les carga asignaciones de prueba ficticias.

    python3 herramientas/cargar_datos.py --upn oficial1@dominio.com --upn oficial2@dominio.com [--cantidad 40]
    python3 herramientas/cargar_datos.py --upn ... --solo-verificar
    python3 herramientas/cargar_datos.py --listar-usuarios        # usuarios humanos habilitados del entorno (para elegir)

No inventa usuarios: si el UPN no existe, falla. Idempotente: no duplica asignaciones (referencia unica por usuario) ni el rol.
Datos 100% ficticios: nombres inventados, tarjetas SOLO con los ultimos 4 digitos (MAETAR03 enmascarado), ninguna cedula.
"""
import argparse
import hashlib
import random
import sys

from lib import *  # noqa: F401,F403
from modelo import p

NOMBRES = ["Ana", "Luis", "Marta", "Jose", "Rosa", "Carlos", "Elena", "Pedro", "Sofia", "Mario", "Lucia", "Jorge", "Paola", "Diego", "Carmen", "Hugo"]
APELLIDOS = ["Ficticio", "Prueba", "Demo", "Ejemplo", "Simulado", "Muestra", "Inventado", "Modelo"]
ZONAS = ["Zona Norte", "Zona Sur", "Zona Este", "Zona Oeste", "Centro", "Carretera Masaya", "Carretera Norte", "Altamira"]
MEZCLA = [("ENT_TARJETA", 0.85), ("ENT_ESTADO", 0.075), ("REC_DOCS", 0.075)]


def tipo_de(indice, total):
    # reparto determinista: los primeros n1 son tarjeta, luego estado de cuenta, luego documentos
    n2 = max(1, round(total * MEZCLA[1][1]))
    n3 = max(1, round(total * MEZCLA[2][1]))
    n1 = total - n2 - n3
    return "ENT_TARJETA" if indice < n1 else ("ENT_ESTADO" if indice < n1 + n2 else "REC_DOCS")


def listar_usuarios(dv):
    est, b, _ = dv.call("GET", "systemusers?$select=fullname,domainname,internalemailaddress&$filter=isdisabled eq false and applicationid eq null&$orderby=fullname")
    exigir(est, b, "listar usuarios")
    for u in b["value"]:
        print(f"  {u['fullname']}  <{u.get('domainname') or u.get('internalemailaddress')}>")
    return salida("ok", "listar-usuarios", f"{len(b['value'])} usuarios habilitados")


def rol_id(dv):
    est, b, _ = dv.call("GET", f"roles?$select=roleid&$filter=name eq '{ROL}'")
    exigir(est, b, "leer rol")
    if not b["value"]:
        raise RuntimeError(f"no existe el rol {ROL}: correr instalar.py primero")
    return b["value"][0]["roleid"]


def tiene_rol(dv, uid, rid):
    est, b, _ = dv.call("GET", f"systemusers({uid})/systemuserroles_association?$select=roleid&$filter=roleid eq {rid}")
    exigir(est, b, "leer roles del usuario")
    return bool(b["value"])


def mapas_config(dv):
    est, b, _ = dv.call("GET", f"{SET[T_TIPO]}?$select={T_TIPO}id,{p('tp_codigo')}")
    tipos = {x[p("tp_codigo")]: x[T_TIPO + "id"] for x in b["value"]}
    est, b, _ = dv.call("GET", f"{SET[T_ETAPA]}?$select={T_ETAPA}id,{p('et_codigo')},{p('et_tipocodigo')}&$filter={p('et_codigo')} eq 'ASIGNADA'")
    etapas = {x[p("et_tipocodigo")]: x[T_ETAPA + "id"] for x in b["value"]}
    if len(tipos) < 3 or len(etapas) < 3:
        raise RuntimeError("falta la configuracion (tipos/etapas): correr instalar.py --etapas config")
    return tipos, etapas


def cargar_usuario(dv, u, cantidad, tipos, etapas, escribir):
    uid, upn = u["systemuserid"], u.get("domainname") or u["internalemailaddress"]
    sello = hashlib.sha1(upn.lower().encode()).hexdigest()[:4].upper()
    est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select={p('as_referencia')}&$filter=startswith({p('as_referencia')},'DBAC-{sello}-')&$top=5000")
    exigir(est, b, "leer asignaciones")
    existentes = {x[p("as_referencia")] for x in b["value"]}
    creadas = 0
    rnd = random.Random(sello)
    for i in range(cantidad):
        ref = f"DBAC-{sello}-{i + 1:04d}"
        ult4 = f"{rnd.randint(0, 9999):04d}"
        if ref in existentes:
            continue
        if not escribir:
            continue
        tc = tipo_de(i, cantidad)
        cuerpo = {p("as_referencia"): ref, p("as_maetar03"): f"****-****-****-{ult4}", p("as_ultimos4"): ult4,
                  p("as_cliente"): f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)} (ficticio)", p("as_zona"): rnd.choice(ZONAS),
                  p("as_tipocodigo"): tc, p("as_etapacodigo"): "ASIGNADA", p("as_abierta"): True,
                  f"{p('as_tipoid')}@odata.bind": f"/{SET[T_TIPO]}({tipos[tc]})",
                  f"{p('as_etapaid')}@odata.bind": f"/{SET[T_ETAPA]}({etapas[tc]})",
                  "ownerid@odata.bind": f"/systemusers({uid})"}
        est, resp, _ = dv.call("POST", SET[T_ASIGNACION], cuerpo)
        exigir(est, resp, f"crear asignacion {ref}")
        creadas += 1
    est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select={p('as_referencia')}&$filter=startswith({p('as_referencia')},'DBAC-{sello}-') and _ownerid_value eq {uid}&$count=true&$top=1")
    exigir(est, b, "recontar")
    return creadas, len(existentes), b.get("@odata.count")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upn", action="append", default=[])
    ap.add_argument("--cantidad", type=int, default=40)
    ap.add_argument("--solo-verificar", action="store_true")
    ap.add_argument("--sin-rol", action="store_true", help="no asigna el rol (solo datos)")
    ap.add_argument("--sin-datos", action="store_true", help="no carga asignaciones (solo rol)")
    ap.add_argument("--listar-usuarios", action="store_true")
    ap.add_argument("--autoprueba", action="store_true", help="carga y borra 40 asignaciones duenas del usuario de servicio (verifica el cargador sin tocar usuarios reales)")
    a = ap.parse_args()
    dv = cliente()
    if a.listar_usuarios:
        return listar_usuarios(dv)
    if a.autoprueba:
        tipos, etapas = mapas_config(dv)
        est, w, _ = dv.call("GET", "WhoAmI")
        yo = {"systemuserid": w["UserId"], "domainname": "autoprueba-sp"}
        c1, p1, total = cargar_usuario(dv, yo, a.cantidad, tipos, etapas, True)
        c2, p2, total2 = cargar_usuario(dv, yo, a.cantidad, tipos, etapas, True)
        est, b, _ = dv.call("GET", f"{SET[T_ASIGNACION]}?$select={p('as_tipocodigo')},{p('as_ultimos4')},{p('as_maetar03')}&$filter=startswith({p('as_referencia')},'DBAC-{__import__('hashlib').sha1(b'autoprueba-sp').hexdigest()[:4].upper()}-')&$top=500")
        filas = b["value"]
        mezcla = {}
        for f in filas:
            mezcla[f[p("as_tipocodigo")]] = mezcla.get(f[p("as_tipocodigo")], 0) + 1
        enmascarado = all(f[p("as_maetar03")].startswith("****-****-****-") and len(f[p("as_ultimos4")]) == 4 for f in filas)
        for f in filas:
            dv.call("DELETE", f"{SET[T_ASIGNACION]}({f[T_ASIGNACION + 'id']})")
        ok = total == a.cantidad and c2 == 0 and total2 == a.cantidad and enmascarado
        return salida("ok" if ok else "difiere", "cargar_datos(autoprueba)", f"creadas {c1}, segunda corrida creo {c2} (idempotente), total releido {total2}, mezcla {mezcla}, MAETAR03 enmascarado={enmascarado}; borradas")
    if not a.upn:
        return salida("error", "cargar_datos", "falta --upn <correo/UPN> (uno o mas)")
    escribir = not a.solo_verificar
    try:
        rid = None if a.sin_rol else rol_id(dv)
        tipos, etapas = mapas_config(dv)
        resumen = []
        for upn in a.upn:
            u = usuario_por_upn(dv, upn)
            partes = [u["fullname"]]
            if rid:
                if not tiene_rol(dv, u["systemuserid"], rid):
                    if escribir:
                        est, resp, _ = dv.call("POST", f"systemusers({u['systemuserid']})/systemuserroles_association/$ref",
                                               {"@odata.id": f"{dv.api}roles({rid})"})
                        exigir(est, resp, "asignar rol")
                        partes.append("rol asignado")
                    else:
                        partes.append("FALTA el rol")
                else:
                    partes.append("ya tenia el rol")
                partes.append(f"rol releido={tiene_rol(dv, u['systemuserid'], rid)}")
            if not a.sin_datos:
                creadas, previas, total = cargar_usuario(dv, u, a.cantidad, tipos, etapas, escribir)
                partes.append(f"asignaciones: +{creadas} (ya habia {previas}), total releido={total}")
            print("  " + " | ".join(partes))
            resumen.append(partes)
        ok = all("FALTA" not in " ".join(x) for x in resumen)
        return salida("ok" if ok else "difiere", "cargar_datos", f"{len(resumen)} usuario(s) procesados")
    except (LookupError, RuntimeError) as e:
        return salida("error", "cargar_datos", str(e)[:600])


if __name__ == "__main__":
    sys.exit(main())
