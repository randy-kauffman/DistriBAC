"""Modelo del spike C-01 (DistriBAC 2026-006): las 8 tablas del perfil sin conexion de la arquitectura (definicion.md §6, D-10),
mas lo minimo para probar `Conciliar` (D-07, D-29).

Prefijo propio `sanic_dbac_s1_` para no tocar las tablas de la PoC. Todas las tablas son de propiedad de usuario (D-26).
Reutiliza los constructores de columnas de ../herramientas/modelo.py.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "herramientas"))
from modelo import (texto, memo, entero, decimal, sino, fechahora, opciones, imagen, etiqueta,  # noqa: E402,F401
                    R_NINGUNO, R_REQ, VALOR_OPCION_BASE)

P = "sanic_dbac_s1_"


def p(n):
    return P + n


T_CLIENTE = p("cliente")
T_TELEFONO = p("telefono")
T_DIRECCION = p("direccion")
T_ASIGNACION = p("asignacion")
T_HISTORIAL = p("historial")
T_EVIDENCIA = p("evidencia")
T_ACCIONDISP = p("acciondisp")
T_INCIDENCIA = p("incidencia")
TABLAS = [T_CLIENTE, T_TELEFONO, T_DIRECCION, T_ASIGNACION, T_HISTORIAL, T_EVIDENCIA, T_ACCIONDISP, T_INCIDENCIA]

# Estado de validacion del historial (D-29)
H_PENDIENTE, H_VALIDADO, H_REVISION, H_CRUCE, H_RESUELTO = (VALOR_OPCION_BASE + i for i in range(5))
# Estado de la evidencia
E_PENDIENTE, E_CONCILIADA, E_BORRADA = (VALOR_OPCION_BASE + i for i in range(3))

COL_IMAGEN = p("ev_imagen")

TABLAS_DEF = {
    T_CLIENTE: dict(es="S1 Cliente", en="S1 Customer", plural_en="S1 Customers",
                    primaria=texto(p("cl_nombre"), "Nombre", "Name", 100, primaria=True),
                    columnas=[texto(p("cl_cif"), "CIF", "CIF", 12)]),
    T_TELEFONO: dict(es="S1 Telefono", en="S1 Phone", plural_en="S1 Phones",
                     primaria=texto(p("tl_numero"), "Numero", "Number", 30, primaria=True),
                     columnas=[sino(p("tl_valido"), "Valido", "Valid", defecto=True)]),
    T_DIRECCION: dict(es="S1 Direccion", en="S1 Address", plural_en="S1 Addresses",
                      primaria=texto(p("di_texto"), "Direccion", "Address", 200, primaria=True),
                      columnas=[sino(p("di_valida"), "Valida", "Valid", defecto=True)]),
    T_ASIGNACION: dict(es="S1 Asignacion", en="S1 Assignment", plural_en="S1 Assignments",
                       primaria=texto(p("as_referencia"), "Referencia", "Reference", 50, primaria=True),
                       columnas=[texto(p("as_tipocodigo"), "Codigo del tipo", "Type Code", 30),
                                 texto(p("as_etapacodigo"), "Codigo de la etapa", "Stage Code", 40),
                                 texto(p("as_rolcolacodigo"), "Codigo del rol de cola", "Queue Role Code", 40),
                                 fechahora(p("as_enetapadesde"), "En etapa desde", "In Stage Since"),
                                 texto(p("as_deeplink"), "Deep link", "Deep Link", 500),
                                 memo(p("as_datos"), "Datos del tipo (JSON)", "Type Data", 4000),
                                 sino(p("as_abierta"), "Abierta", "Open", defecto=True)]),
    T_HISTORIAL: dict(es="S1 Historial", en="S1 History", plural_en="S1 History",
                      primaria=texto(p("hi_nombre"), "Nombre", "Name", 100, primaria=True),
                      columnas=[texto(p("hi_accioncodigo"), "Codigo de la accion", "Action Code", 40),
                                texto(p("hi_origencodigo"), "Etapa de origen declarada", "Declared Source Stage", 40),
                                entero(p("hi_secuencia"), "Secuencia local", "Local Sequence", 0, 1000000),
                                entero(p("hi_evidencias"), "Evidencias declaradas", "Declared Evidence", 0, 100),
                                fechahora(p("hi_fechadispositivo"), "Fecha del dispositivo", "Device Time"),
                                fechahora(p("hi_fechasync"), "Fecha de sincronizacion", "Sync Time"),
                                decimal(p("hi_latitud"), "Latitud", "Latitude", 6, -90, 90),
                                decimal(p("hi_longitud"), "Longitud", "Longitude", 6, -180, 180),
                                memo(p("hi_comentario"), "Comentario", "Comment", 2000),
                                opciones(p("hi_estado"), "Estado de validacion", "Validation",
                                         [(0, "Pendiente", "Pending"), (1, "Validado", "Validated"), (2, "Para revision", "For Review"),
                                          (3, "Cruce", "Crossing"), (4, "Resuelto", "Resolved")], defecto=0),
                                texto(p("hi_motivo"), "Motivo", "Reason", 300)]),
    T_EVIDENCIA: dict(es="S1 Evidencia", en="S1 Evidence", plural_en="S1 Evidence",
                      primaria=texto(p("ev_nombre"), "Nombre", "Name", 100, primaria=True),
                      columnas=[imagen(COL_IMAGEN, "Imagen", "Image", max_kb=2048),
                                texto(p("ev_huella"), "Huella SHA-256", "SHA-256", 64),
                                entero(p("ev_bytes"), "Bytes de la imagen completa", "Image Bytes", 0, 100000000),
                                opciones(p("ev_estado"), "Estado", "State",
                                         [(0, "Pendiente", "Pending"), (1, "Conciliada", "Reconciled"), (2, "Borrada", "Cleared")], defecto=0)]),
    T_ACCIONDISP: dict(es="S1 Accion disponible", en="S1 Available Action", plural_en="S1 Available Actions",
                       primaria=texto(p("ad_nombre"), "Nombre", "Name", 100, primaria=True),
                       columnas=[texto(p("ad_tipocodigo"), "Codigo del tipo", "Type Code", 30),
                                 texto(p("ad_etapacodigo"), "Codigo de la etapa", "Stage Code", 40),
                                 texto(p("ad_accioncodigo"), "Codigo de la accion", "Action Code", 40),
                                 texto(p("ad_destinocodigo"), "Codigo de la etapa destino", "Target Stage Code", 40),
                                 texto(p("ad_rolcodigo"), "Codigo del rol", "Role Code", 40),
                                 entero(p("ad_minfotos"), "Minimo de fotos", "Min Photos", 0, 50),
                                 memo(p("ad_requisitos"), "Requisitos (JSON)", "Requirements", 4000),
                                 entero(p("ad_version"), "Version", "Version", 0, 1000000)]),
    T_INCIDENCIA: dict(es="S1 Incidencia de sincronizacion", en="S1 Sync Incident", plural_en="S1 Sync Incidents",
                       primaria=texto(p("in_nombre"), "Nombre", "Name", 100, primaria=True),
                       columnas=[texto(p("in_asignacioncodigo"), "Codigo de la asignacion", "Assignment Code", 50),
                                 texto(p("in_accioncodigo"), "Codigo de la accion", "Action Code", 40),
                                 texto(p("in_mensaje"), "Mensaje", "Message", 500),
                                 fechahora(p("in_fechadispositivo"), "Fecha del dispositivo", "Device Time")]),
}

# (hija, columna, padre, es, en, parental)
LOOKUPS = [
    (T_TELEFONO, p("tl_clienteid"), T_CLIENTE, "Cliente", "Customer", True),
    (T_DIRECCION, p("di_clienteid"), T_CLIENTE, "Cliente", "Customer", True),
    (T_ASIGNACION, p("as_clienteid"), T_CLIENTE, "Cliente", "Customer", False),
    (T_HISTORIAL, p("hi_asignacionid"), T_ASIGNACION, "Asignacion", "Assignment", False),
    (T_EVIDENCIA, p("ev_historialid"), T_HISTORIAL, "Historial", "History", True),
]


def cuerpo_tabla(t):
    d = TABLAS_DEF[t]
    return {"@odata.type": "Microsoft.Dynamics.CRM.EntityMetadata", "SchemaName": t, "LogicalName": t,
            "DisplayName": etiqueta(d["es"], d["en"]), "DisplayCollectionName": etiqueta(d["plural_en"], d["plural_en"]),
            "Description": etiqueta("Spike C-01 DistriBAC (2026-006). Datos ficticios."), "OwnershipType": "UserOwned",
            "HasActivities": False, "HasNotes": False, "IsActivity": False,
            "IsAuditEnabled": {"Value": False, "CanBeChanged": True, "ManagedPropertyLogicalName": "canmodifyauditsettings"},
            "IsAvailableOffline": True, "ChangeTrackingEnabled": True,
            "Attributes": [d["primaria"]] + d["columnas"]}


def cuerpo_lookup(hija, columna, padre, es, en, parental):
    cascada = ({"Assign": "Cascade", "Delete": "Cascade", "Merge": "Cascade", "Reparent": "Cascade", "Share": "Cascade",
                "Unshare": "Cascade", "RollupView": "NoCascade"} if parental else
               {"Assign": "NoCascade", "Delete": "RemoveLink", "Merge": "NoCascade", "Reparent": "NoCascade", "Share": "NoCascade",
                "Unshare": "NoCascade", "RollupView": "NoCascade"})
    nombre = (f"{P}rel_{columna.replace(P, '')}")[:90]
    return {"@odata.type": "Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata",
            "SchemaName": nombre, "ReferencedEntity": padre, "ReferencingEntity": hija, "ReferencedAttribute": padre + "id",
            "CascadeConfiguration": cascada,
            "Lookup": {"@odata.type": "Microsoft.Dynamics.CRM.LookupAttributeMetadata", "AttributeType": "Lookup",
                       "AttributeTypeName": {"Value": "LookupType"}, "SchemaName": columna, "LogicalName": columna,
                       "RequiredLevel": {"Value": R_NINGUNO}, "DisplayName": etiqueta(es, en), "Description": etiqueta(es, en)}}
