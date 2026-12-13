"""Datos de configuracion (tipos, etapas, acciones, requisitos). Es lo que el Administrador funcional editaria sin tocar codigo.
Tres tipos con requisitos distintos demuestran que la UI de la app sale de la configuracion y no esta hardcodeada."""
from lib import *  # noqa: F401,F403
from modelo import p, VALOR_OPCION_BASE

REQ_FOTO, REQ_GPS, REQ_COMENTARIO = VALOR_OPCION_BASE + 0, VALOR_OPCION_BASE + 1, VALOR_OPCION_BASE + 2

# tipo -> (nombre, etapas[(codigo, nombre, orden, terminal)], acciones[(codigo, nombre, origen, destino, orden, requisitos)])
# requisito: (tipo, slot, etiqueta, obligatorio, ayuda)
F, G, C = REQ_FOTO, REQ_GPS, REQ_COMENTARIO
CONFIG = {
    "ENT_TARJETA": ("Entrega de tarjeta", [
        ("ASIGNADA", "Asignada", 1, False), ("EN_RUTA", "En ruta", 2, False),
        ("ENTREGADA", "Entregada", 3, True), ("NO_ENTREGADA", "No entregada", 4, True)], [
        ("INICIAR_RUTA", "Iniciar ruta", "ASIGNADA", "EN_RUTA", 1, [
            (G, "gps", "Ubicacion de salida", True, "Se toma sola al guardar")]),
        ("ENTREGAR", "Entregar tarjeta", "EN_RUTA", "ENTREGADA", 2, [
            (F, "foto1", "Foto de la identificacion del cliente (frente)", True, "Documento de prueba, nunca una cedula real"),
            (F, "foto2", "Foto del acuse de recibo firmado", True, "Que se lea el texto pequeno"),
            (F, "foto3", "Foto de la fachada o evidencia adicional", False, "Opcional"),
            (G, "gps", "Ubicacion de la entrega", True, "Se toma sola al guardar"),
            (C, "comentario", "Comentario", False, "Opcional")]),
        ("INTENTO_FALLIDO", "Registrar intento fallido", "EN_RUTA", "NO_ENTREGADA", 3, [
            (F, "foto1", "Foto de la fachada", True, "Evidencia del intento"),
            (G, "gps", "Ubicacion del intento", True, "Se toma sola al guardar"),
            (C, "comentario", "Motivo del intento fallido", True, "Obligatorio")]),
    ]),
    "ENT_ESTADO": ("Entrega de estado de cuenta", [
        ("ASIGNADA", "Asignada", 1, False), ("ENTREGADA", "Entregada", 2, True)], [
        ("ENTREGAR_EC", "Entregar estado de cuenta", "ASIGNADA", "ENTREGADA", 1, [
            (F, "foto1", "Foto del acuse", True, "Una sola foto"),
            (G, "gps", "Ubicacion de la entrega", False, "Opcional")]),
    ]),
    "REC_DOCS": ("Recoleccion de documentos", [
        ("ASIGNADA", "Asignada", 1, False), ("RECOLECTADA", "Recolectada", 2, True)], [
        ("RECOLECTAR", "Recolectar documentos", "ASIGNADA", "RECOLECTADA", 1, [
            (F, "foto1", "Documento 1", True, ""), (F, "foto2", "Documento 2", True, ""), (F, "foto3", "Documento 3", True, ""),
            (G, "gps", "Ubicacion", True, ""), (C, "comentario", "Comentario", True, "Obligatorio")]),
    ]),
}


def _uno(dv, conjunto, filtro, select):
    est, b, _ = dv.call("GET", f"{conjunto}?$select={select}&$filter={filtro}")
    exigir(est, b, f"leer {conjunto}")
    return b["value"]


def _asegurar(dv, escribir, tabla, filtro, cuerpo, idcol, nombre, r):
    conjunto = SET[tabla]
    ex = _uno(dv, conjunto, filtro, idcol)
    if ex:
        r.append((nombre, "ya_existia", ""))
        return ex[0][idcol]
    if not escribir:
        r.append((nombre, "falta", "fila de configuracion ausente"))
        return None
    est, resp, cab = dv.call("POST", conjunto, cuerpo, cabeceras={"Prefer": "return=representation"})
    exigir(est, resp, f"crear {nombre}")
    r.append((nombre, "creado", ""))
    return resp[idcol]


def asegurar_configuracion(dv, escribir):
    r = []
    for tc, (tnombre, etapas, acciones) in CONFIG.items():
        tid = _asegurar(dv, escribir, T_TIPO, f"{p('tp_codigo')} eq '{tc}'",
                        {p("tp_nombre"): tnombre, p("tp_codigo"): tc, p("tp_activo"): True}, T_TIPO + "id", f"tipo {tc}", r)
        eids = {}
        for ec, enombre, orden, term in etapas:
            eids[ec] = _asegurar(dv, escribir, T_ETAPA, f"{p('et_codigo')} eq '{ec}' and {p('et_tipocodigo')} eq '{tc}'",
                                 {p("et_nombre"): enombre, p("et_codigo"): ec, p("et_orden"): orden, p("et_terminal"): term,
                                  p("et_tipocodigo"): tc, f"{p('et_tipoid')}@odata.bind": f"/{SET[T_TIPO]}({tid})"} if tid else {},
                                 T_ETAPA + "id", f"etapa {tc}/{ec}", r)
        for ac, anombre, origen, destino, orden, reqs in acciones:
            aid = _asegurar(dv, escribir, T_ACCION, f"{p('ac_codigo')} eq '{ac}'",
                            {p("ac_nombre"): anombre, p("ac_codigo"): ac, p("ac_orden"): orden, p("ac_tipocodigo"): tc,
                             p("ac_origencodigo"): origen, p("ac_destinocodigo"): destino,
                             f"{p('ac_tipoid')}@odata.bind": f"/{SET[T_TIPO]}({tid})",
                             f"{p('ac_etapaorigenid')}@odata.bind": f"/{SET[T_ETAPA]}({eids[origen]})",
                             f"{p('ac_etapadestinoid')}@odata.bind": f"/{SET[T_ETAPA]}({eids[destino]})"} if (tid and eids.get(origen) and eids.get(destino)) else {},
                            T_ACCION + "id", f"accion {ac}", r)
            for i, (rt, slot, etq, obl, ayuda) in enumerate(reqs, 1):
                _asegurar(dv, escribir, T_REQUISITO, f"{p('rq_accioncodigo')} eq '{ac}' and {p('rq_slot')} eq '{slot}'",
                          {p("rq_nombre"): etq, p("rq_accioncodigo"): ac, p("rq_tipo"): rt, p("rq_slot"): slot,
                           p("rq_obligatorio"): obl, p("rq_orden"): i, p("rq_ayuda"): ayuda,
                           f"{p('rq_accionid')}@odata.bind": f"/{SET[T_ACCION]}({aid})"} if aid else {},
                          T_REQUISITO + "id", f"requisito {ac}/{slot}", r)
    # verificacion: releer conteos
    esperado = {T_TIPO: len(CONFIG), T_ETAPA: sum(len(v[1]) for v in CONFIG.values()),
                T_ACCION: sum(len(v[2]) for v in CONFIG.values()),
                T_REQUISITO: sum(len(a[5]) for v in CONFIG.values() for a in v[2])}
    for t, n in esperado.items():
        est, b, _ = dv.call("GET", f"{SET[t]}?$select={t}id&$count=true&$top=1")
        total = b.get("@odata.count") if est == 200 else None
        r.append((f"conteo {t}", "verificado" if total == n else "difiere", f"esperado {n}, en el entorno {total}"))
    return r
