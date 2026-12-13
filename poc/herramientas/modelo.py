"""Definicion declarativa del modelo de datos de la PoC DistriBAC y funciones para construirlo/verificarlo.

Decisiones (ver README y guia):
- Configuracion (tipo, etapa, accion, requisito): tablas de ORGANIZACION. En el perfil offline entran con la regla
  "todas las filas" (criterio 1): no consumen ninguna relacion del perfil (limite de 15).
- Las referencias entre tablas son lookups N:1 (integridad) MAS un codigo de texto desnormalizado (`*codigo`), de modo que la
  app filtra por texto, sin recorrer un segundo nivel de lookup (offline solo soporta un nivel).
- Evento: 3 columnas Image (foto1..foto3). Cada una consume una relacion implicita (imagedescriptor) del perfil.
"""
from lib import *  # noqa: F401,F403

R_NINGUNO = "None"
R_REQ = "ApplicationRequired"

# ---------------------------------------------------------------- constructores de columnas
def _base(tipo_odata, tipo, nombre, es, en, desc, requerida=False):
    return {"@odata.type": f"Microsoft.Dynamics.CRM.{tipo_odata}", "AttributeType": tipo,
            "SchemaName": nombre, "LogicalName": nombre,
            "RequiredLevel": {"Value": R_REQ if requerida else R_NINGUNO,
                              "CanBeChanged": True, "ManagedPropertyLogicalName": "canmodifyrequirementlevelsettings"},
            "DisplayName": etiqueta(es, en), "Description": etiqueta(desc or es, desc or en or es)}


def texto(nombre, es, en=None, largo=100, desc=None, requerida=False, primaria=False):
    c = _base("StringAttributeMetadata", "String", nombre, es, en, desc, requerida)
    c.update({"AttributeTypeName": {"Value": "StringType"}, "MaxLength": largo, "FormatName": {"Value": "Text"}})
    if primaria:
        c["IsPrimaryName"] = True
        c["RequiredLevel"] = {"Value": "SystemRequired"}
    return c


def memo(nombre, es, en=None, largo=2000, desc=None):
    c = _base("MemoAttributeMetadata", "Memo", nombre, es, en, desc)
    c.update({"AttributeTypeName": {"Value": "MemoType"}, "MaxLength": largo, "Format": "TextArea"})
    return c


def entero(nombre, es, en=None, minimo=0, maximo=100000, desc=None):
    c = _base("IntegerAttributeMetadata", "Integer", nombre, es, en, desc)
    c.update({"AttributeTypeName": {"Value": "IntegerType"}, "Format": "None", "MinValue": minimo, "MaxValue": maximo})
    return c


def decimal(nombre, es, en=None, precision=6, minimo=-1000.0, maximo=1000.0, desc=None):
    c = _base("DecimalAttributeMetadata", "Decimal", nombre, es, en, desc)
    c.update({"AttributeTypeName": {"Value": "DecimalType"}, "Precision": precision, "MinValue": minimo, "MaxValue": maximo})
    return c


def sino(nombre, es, en=None, si=("Si", "Yes"), no=("No", "No"), defecto=False, desc=None):
    c = _base("BooleanAttributeMetadata", "Boolean", nombre, es, en, desc)
    c.update({"AttributeTypeName": {"Value": "BooleanType"}, "DefaultValue": defecto,
              "OptionSet": {"@odata.type": "Microsoft.Dynamics.CRM.BooleanOptionSetMetadata", "OptionSetType": "Boolean",
                            "TrueOption": {"Value": 1, "Label": etiqueta(si[0], si[1])},
                            "FalseOption": {"Value": 0, "Label": etiqueta(no[0], no[1])}}})
    return c


def fechahora(nombre, es, en=None, desc=None):
    c = _base("DateTimeAttributeMetadata", "DateTime", nombre, es, en, desc)
    c.update({"AttributeTypeName": {"Value": "DateTimeType"}, "Format": "DateAndTime",
              "DateTimeBehavior": {"Value": "UserLocal"}})
    return c


def opciones(nombre, es, en, valores, defecto=None, desc=None, requerida=False):
    """valores: lista de (valor_relativo, es, en). El valor final es VALOR_OPCION_BASE + relativo."""
    c = _base("PicklistAttributeMetadata", "Picklist", nombre, es, en, desc, requerida)
    c.update({"AttributeTypeName": {"Value": "PicklistType"},
              "OptionSet": {"@odata.type": "Microsoft.Dynamics.CRM.OptionSetMetadata", "OptionSetType": "Picklist", "IsGlobal": False,
                            "Options": [{"Value": VALOR_OPCION_BASE + v, "Label": etiqueta(e, n)} for v, e, n in valores]}})
    if defecto is not None:
        c["DefaultFormValue"] = VALOR_OPCION_BASE + defecto
    return c


def imagen(nombre, es, en=None, desc=None, max_kb=10240):
    c = _base("ImageAttributeMetadata", "Virtual", nombre, es, en, desc)
    c.update({"AttributeTypeName": {"Value": "ImageType"}, "CanStoreFullImage": True, "IsPrimaryImage": False, "MaxSizeInKB": max_kb})
    return c


# ---------------------------------------------------------------- tablas
def p(nombre):
    return f"sanic_dbac_{nombre}"


TABLAS_DEF = {
    T_TIPO: dict(es="Tipo de asignacion", en="Assignment type", plural_es="Tipos de asignacion", plural_en="DBAC Types",
                 propiedad="OrganizationOwned", auditoria=False,
                 desc="Configuracion: tipo de asignacion (por ejemplo, Entrega de tarjeta). PoC DistriBAC.",
                 primaria=texto(p("tp_nombre"), "Nombre", "Name", 100, primaria=True),
                 columnas=[texto(p("tp_codigo"), "Codigo", "Code", 30, requerida=True),
                           sino(p("tp_activo"), "Activo", "Active", defecto=True)]),
    T_ETAPA: dict(es="Etapa", en="Stage", plural_es="Etapas", plural_en="DBAC Stages", propiedad="OrganizationOwned", auditoria=False,
                  desc="Configuracion: etapa del flujo de un tipo de asignacion. PoC DistriBAC.",
                  primaria=texto(p("et_nombre"), "Nombre", "Name", 100, primaria=True),
                  columnas=[texto(p("et_codigo"), "Codigo", "Code", 40, requerida=True),
                            entero(p("et_orden"), "Orden", "Order", 0, 1000),
                            sino(p("et_terminal"), "Es terminal", "Terminal", defecto=False),
                            texto(p("et_tipocodigo"), "Codigo del tipo (aplanado)", "Type Code", 30,
                                  desc="Copia del codigo del tipo para filtrar offline sin recorrer el lookup.")]),
    T_ACCION: dict(es="Accion", en="Action", plural_es="Acciones", plural_en="DBAC Actions", propiedad="OrganizationOwned", auditoria=False,
                   desc="Configuracion: accion que el oficial ejecuta, con etapa origen y destino. PoC DistriBAC.",
                   primaria=texto(p("ac_nombre"), "Nombre", "Name", 100, primaria=True),
                   columnas=[texto(p("ac_codigo"), "Codigo", "Code", 40, requerida=True),
                             entero(p("ac_orden"), "Orden", "Order", 0, 1000),
                             texto(p("ac_tipocodigo"), "Codigo del tipo (aplanado)", "Type Code", 30),
                             texto(p("ac_origencodigo"), "Codigo de la etapa origen (aplanado)", "Source Code", 40),
                             texto(p("ac_destinocodigo"), "Codigo de la etapa destino (aplanado)", "Target Code", 40)]),
    T_REQUISITO: dict(es="Requisito de accion", en="Action requirement", plural_es="Requisitos de accion", plural_en="DBAC Requirements",
                      propiedad="OrganizationOwned", auditoria=False,
                      desc="Configuracion: que pide cada accion (fotos, GPS, comentario). PoC DistriBAC.",
                      primaria=texto(p("rq_nombre"), "Etiqueta", "Label", 100, primaria=True),
                      columnas=[texto(p("rq_accioncodigo"), "Codigo de la accion (aplanado)", "Action Code", 40, requerida=True),
                                opciones(p("rq_tipo"), "Tipo de requisito", "Requirement Type",
                                         [(0, "Foto", "Photo"), (1, "GPS", "GPS"), (2, "Comentario", "Comment")], defecto=0, requerida=True),
                                texto(p("rq_slot"), "Columna destino (foto1, foto2, foto3, gps, comentario)", "Slot", 20, requerida=True),
                                sino(p("rq_obligatorio"), "Obligatorio", "Required", defecto=False),
                                entero(p("rq_orden"), "Orden", "Order", 0, 1000),
                                texto(p("rq_ayuda"), "Ayuda para el oficial", "Help", 200)]),
    T_ASIGNACION: dict(es="Asignacion (tarjeta)", en="Assignment (card)", plural_es="Asignaciones (tarjetas)", plural_en="DBAC Assignments",
                       propiedad="UserOwned", auditoria=True,
                       desc="Tarjeta asignada a un oficial. MAETAR03 solo enmascarado. Datos ficticios. PoC DistriBAC.",
                       primaria=texto(p("as_referencia"), "Referencia", "Reference", 50, primaria=True),
                       columnas=[texto(p("as_maetar03"), "MAETAR03 enmascarado", "MAETAR03 Masked", 20,
                                       desc="Solo los ultimos 4 digitos visibles; el resto siempre enmascarado."),
                                 texto(p("as_ultimos4"), "Ultimos 4", "Last4", 4),
                                 texto(p("as_cliente"), "Cliente (ficticio)", "Customer", 100),
                                 texto(p("as_zona"), "Zona", "Zone", 50),
                                 texto(p("as_tipocodigo"), "Codigo del tipo (aplanado)", "Type Code", 30),
                                 texto(p("as_etapacodigo"), "Codigo de la etapa actual (aplanado)", "Stage Code", 40),
                                 sino(p("as_abierta"), "Abierta", "Open", defecto=True)]),
    T_EVENTO: dict(es="Evento de accion", en="Action event", plural_es="Eventos de accion", plural_en="DBAC Events",
                   propiedad="UserOwned", auditoria=True,
                   desc="Accion ejecutada por el oficial, creada sin conexion. Lleva hasta 3 fotos. PoC DistriBAC.",
                   primaria=texto(p("ev_nombre"), "Nombre", "Name", 100, primaria=True),
                   columnas=[decimal(p("ev_latitud"), "Latitud", "Latitude", 6, -90, 90),
                             decimal(p("ev_longitud"), "Longitud", "Longitude", 6, -180, 180),
                             decimal(p("ev_precision"), "Precision GPS (m)", "GPS Accuracy", 1, 0, 100000),
                             memo(p("ev_comentario"), "Comentario", "Comment", 2000),
                             fechahora(p("ev_fechadispositivo"), "Fecha-hora del dispositivo", "Device Time"),
                             fechahora(p("ev_fechaservidor"), "Fecha-hora de validacion en el servidor", "Server Time"),
                             texto(p("ev_clientid"), "Id generado por la app", "Client Id", 40),
                             texto(p("ev_dispositivo"), "Dispositivo", "Device", 100),
                             texto(p("ev_metodos"), "Metodos de captura de las fotos", "Capture Methods", 100, desc="Por foto: Camera o AddMedia (para comparar I1)."),
                             texto(p("ev_accioncodigo"), "Codigo de la accion (aplanado)", "Action Code", 40),
                             entero(p("ev_nfotos"), "Fotos declaradas por la app", "Photos Declared", 0, 14,
                                    desc="Cuantas fotos adjunto la app. Dataverse no admite subir columnas Image no primarias en el Create: las fotos llegan en Update(s) posteriores."),
                             imagen(p("ev_foto1"), "Foto 1", "Photo1"),
                             imagen(p("ev_foto2"), "Foto 2", "Photo2"),
                             imagen(p("ev_foto3"), "Foto 3", "Photo3"),
                             opciones(p("ev_estadovalidacion"), "Estado de validacion", "Validation",
                                      [(0, "Pendiente", "Pending"), (1, "Aceptado", "Accepted"), (2, "Rechazado", "Rejected")], defecto=0),
                             texto(p("ev_motivorechazo"), "Motivo de rechazo", "Reject Reason", 500),
                             sino(p("ev_cargadocm"), "Cargado a Content Manager", "Uploaded CM", defecto=False)]),
}

# Lookups N:1: (tabla_hija, columna lookup, tabla_padre, es, en, requerido)
LOOKUPS = [
    (T_ETAPA, p("et_tipoid"), T_TIPO, "Tipo", "Type", True),
    (T_ACCION, p("ac_tipoid"), T_TIPO, "Tipo", "Type", True),
    (T_ACCION, p("ac_etapaorigenid"), T_ETAPA, "Etapa origen", "SourceStage", True),
    (T_ACCION, p("ac_etapadestinoid"), T_ETAPA, "Etapa destino", "TargetStage", True),
    (T_REQUISITO, p("rq_accionid"), T_ACCION, "Accion", "Action", True),
    (T_ASIGNACION, p("as_tipoid"), T_TIPO, "Tipo", "Type", True),
    (T_ASIGNACION, p("as_etapaid"), T_ETAPA, "Etapa actual", "Stage", True),
    (T_EVENTO, p("ev_asignacionid"), T_ASIGNACION, "Asignacion", "Assignment", True),
    (T_EVENTO, p("ev_accionid"), T_ACCION, "Accion", "Action", True),
]


def nombre_relacion(hija, columna):
    return f"{columna}_{hija}".replace("_tbl_", "_").replace("sanic_dbac_", "sanic_dbac_rel_", 1)[:90]


def cuerpo_tabla(t):
    d = TABLAS_DEF[t]
    return {"@odata.type": "Microsoft.Dynamics.CRM.EntityMetadata", "SchemaName": t, "LogicalName": t,
            "DisplayName": etiqueta(d["es"], d["en"]), "DisplayCollectionName": etiqueta(d["plural_es"], d["plural_en"]),
            "Description": etiqueta(d["desc"]), "OwnershipType": d["propiedad"], "HasActivities": False, "HasNotes": False,
            "IsActivity": False, "IsAuditEnabled": {"Value": d["auditoria"], "CanBeChanged": True,
                                                    "ManagedPropertyLogicalName": "canmodifyauditsettings"},
            "IsAvailableOffline": True, "ChangeTrackingEnabled": True,
            "Attributes": [d["primaria"]] + d["columnas"]}


def cuerpo_lookup(hija, columna, padre, es, en, requerido):
    return {"@odata.type": "Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata",
            "SchemaName": nombre_relacion(hija, columna), "ReferencedEntity": padre, "ReferencingEntity": hija,
            "ReferencedAttribute": padre + "id",
            "CascadeConfiguration": {"Assign": "NoCascade", "Delete": "RemoveLink", "Merge": "NoCascade", "Reparent": "NoCascade",
                                     "Share": "NoCascade", "Unshare": "NoCascade", "RollupView": "NoCascade"},
            "Lookup": {"@odata.type": "Microsoft.Dynamics.CRM.LookupAttributeMetadata", "AttributeType": "Lookup",
                       "AttributeTypeName": {"Value": "LookupType"}, "SchemaName": columna, "LogicalName": columna,
                       "RequiredLevel": {"Value": R_REQ if requerido else R_NINGUNO},
                       "DisplayName": etiqueta(es, en), "Description": etiqueta(es, en)}}
