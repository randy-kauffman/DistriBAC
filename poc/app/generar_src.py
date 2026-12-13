#!/usr/bin/env python3
"""Genera app/Src/*.pa.yaml (codigo fuente de la canvas app 'DistriBAC PoC') desde descripciones declarativas en Python.

La fuente de verdad es este generador (mantener los .pa.yaml a mano es propenso a errores de sangria). `herramientas/desplegar_app.py`
lo corre, valida el YAML y empaqueta con `pac canvas pack` sobre el cascaron que crea el usuario en Studio.

Reglas aprendidas de cobranza-movil (docs/tecnica/05-app-localizador.md, scripts/pan/paso7_desplegar.py):
  - Nombres de control unicos en TODA la app.
  - Radius* solo en GroupContainer (no en Label ni Classic/Icon); AccessibleLabel nunca en Classic/Button.
  - Toda formula va en bloque `|-` (una formula con ": " rompe el YAML si va en linea).
  - Un solo nivel de lookup offline; LookUp anidado devuelve vacio: se filtra por columnas de texto aplanadas (`Type Code`, `Action Code`...).
  - Nunca SaveData/LoadData de fotos: las fotos solo viven en la coleccion en memoria (colFotos) y luego en Patch al evento.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(AQUI, "Src")

CABECERA = """# ************************************************************************************************
# Generado por app/generar_src.py (DistriBAC PoC). No editar a mano: se pierde en el proximo despliegue.
# ************************************************************************************************
"""


# Identificadores de control que NO se pueden adivinar: se leen del Screen1.pa.yaml que Studio escribio en el cascaron (ver desplegar_app.py).
IDS = {"Camera": "Camera", "AddMedia": "AddMedia", "Image": "Image"}
if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ids_controles.json")):
    import json as _json
    IDS.update(_json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ids_controles.json"))))


def formula(valor, sangria):
    """Siempre bloque |- (seguro con ': ', '#', comillas y saltos de linea)."""
    v = str(valor)
    if not v.startswith("="):
        v = "=" + v
    pad = " " * (sangria + 2)
    return "|-\n" + "\n".join(pad + linea if linea.strip() else "" for linea in v.split("\n"))


def render(nombre, tipo, props, hijos=None, variante=None, nivel=0):
    ind = " " * nivel
    out = [f"{ind}- {nombre}:", f"{ind}    Control: {tipo}"]
    if variante:
        out.append(f"{ind}    Variant: {variante}")
    out.append(f"{ind}    Properties:")
    for k, v in props.items():
        out.append(f"{ind}      {k}: " + formula(v, nivel + 6))
    if hijos:
        out.append(f"{ind}    Children:")
        for h in hijos:
            out.append(render(*h[:3], hijos=h[3] if len(h) > 3 else None, variante=h[4] if len(h) > 4 else None, nivel=nivel + 6))
    return "\n".join(out)


def C(nombre, tipo, props, hijos=None, variante=None):
    # En una galeria, los hijos sin OnSelect se comen el toque: Studio les pone Select(Parent) al insertarlos, el YAML no.
    if tipo.startswith("Camera@"):
        props.setdefault("Camera", "0")  # Studio lo pone siempre; sin el, el control no tiene dispositivo ("camera isn't set up properly")
    if tipo.startswith("Gallery") and hijos and "OnSelect" in props:
        for h in hijos:
            h[2].setdefault("OnSelect", "Select(Parent)")
    return (nombre, tipo, props, hijos, variante)


def pantalla(nombre, props, hijos):
    cuerpo = [CABECERA.rstrip("\n"), "Screens:", f"  {nombre}:", "    Properties:"]
    for k, v in props.items():
        cuerpo.append(f"      {k}: " + formula(v, 6))
    cuerpo.append("    Children:")
    for h in hijos:
        cuerpo.append(render(*h[:3], hijos=h[3], variante=h[4], nivel=6))
    return "\n".join(cuerpo) + "\n"


# ---------------------------------------------------------------- piezas comunes
def rect(n, x, y, w, h, fill):
    return C(n, "Rectangle@2.3.0", {"X": x, "Y": y, "Width": w, "Height": h, "Fill": fill, "BorderThickness": "0"})


def lbl(n, texto, x, y, w, h, size="cFs", color="cInk", bold=False, visible="true", align="Align.Left", extra=None):
    p = {"Text": texto, "X": x, "Y": y, "Width": w, "Height": h, "Size": size, "Color": color, "Visible": visible, "Align": align,
         "Font": "Font.'Segoe UI'", "FontWeight": "FontWeight.Bold" if bold else "FontWeight.Normal", "VerticalAlign": "VerticalAlign.Middle"}
    if extra:
        p.update(extra)
    return C(n, "Label@2.5.1", p)


def btn(n, texto, x, y, w, h, onselect, fill="cTeal", color="Color.White", visible="true", display="DisplayMode.Edit", size="cFs"):
    return C(n, "Classic/Button@2.2.0", {"Text": texto, "X": x, "Y": y, "Width": w, "Height": h, "OnSelect": onselect, "Fill": fill,
                                         "Color": color, "Visible": visible, "DisplayMode": display, "Size": size,
                                         "HoverFill": fill, "PressedFill": "cTealDark", "BorderThickness": "0",
                                         "Font": "Font.'Segoe UI'", "FontWeight": "FontWeight.Semibold"})


def cabecera(pref, titulo, subtitulo="\"\"", volver=None):
    hijos = [rect(f"rec{pref}Hdr", 0, 0, "Parent.Width", 120, "cTeal"),
             lbl(f"lbl{pref}Titulo", titulo, 20 if not volver else 150, 14, "Parent.Width - " + ("40" if not volver else "170"), 48, size="cFsTitulo", color="Color.White", bold=True),
             lbl(f"lbl{pref}Sync", "gblSyncTexto", 20 if not volver else 150, 66, "Parent.Width - " + ("40" if not volver else "170"), 40, size="cFsSm", color="Color.White", extra={"Fill": "gblSyncColor"})]
    if volver:
        hijos.append(btn(f"btn{pref}Volver", "\"‹ Volver\"", 12, 30, 126, 60, volver, fill="RGBA(255,255,255,0.18)", size="cFs"))
    return hijos


# ---------------------------------------------------------------- App
APP = CABECERA + '''App:
  Properties:
    Formulas: ''' + formula('''// Paleta y tamanos (formulas con nombre: se recalculan solas)
cTeal = RGBA(15, 107, 107, 1);
cTealDark = RGBA(8, 70, 70, 1);
cInk = RGBA(16, 24, 40, 1);
cMuted = RGBA(102, 112, 133, 1);
cLine = RGBA(228, 231, 236, 1);
cBg = RGBA(242, 244, 247, 1);
cOk = RGBA(5, 150, 105, 1);
cWarn = RGBA(180, 83, 9, 1);
cBad = RGBA(220, 38, 38, 1);
cFs = 20;
cFsSm = 16;
cFsTitulo = 26;
// Estado de sincronizacion del dispositivo (senal Connection.Sync). En navegador no hay sincronizacion: solo con/sin conexion.
gblSync = If(IsBlank(Connection.Sync), If(Connection.Connected, "ok", "off"),
    Switch(Connection.Sync,
        ConnectionSync.Connected, "ok",
        ConnectionSync.ConnectedRefresh, "sync",
        ConnectionSync.ConnectedPendingUpsync, "pend",
        ConnectionSync.NotConnectedPendingUpsync, "pend",
        ConnectionSync.ConnectedWithWarning, "warn",
        ConnectionSync.NotConnectedWithWarning, "warn",
        ConnectionSync.ConnectedError, "error",
        ConnectionSync.NotConnectedSyncError, "error",
        "off"));
gblSyncTexto = Switch(gblSync, "ok", "● En línea · todo sincronizado", "sync", "⟳ Sincronizando…", "pend", "▲ Cambios pendientes de subir",
    "warn", "⚠ Sincronización con aviso", "error", "✖ Error de sincronización", "● Sin conexión (modo avión)");
gblSyncColor = Switch(gblSync, "ok", cOk, "sync", cTealDark, "pend", cWarn, "warn", cWarn, "error", cBad, RGBA(71, 84, 103, 1));''', 6) + '''
    OnStart: ''' + formula('''Set(varDispositivo, "");
Set(varMsg, "");
// colFotos: su esquema lo define el Collect con Self.Photo/Self.Media (tipo imagen; sembrarla con foto: \"\" la volvia texto y rompia el Patch). Guarda SOLO la referencia en memoria de la foto: jamas SaveData/LoadData de fotos.
Clear(colFotos);
// Intentos de guardado (solo texto): sirven para detectar lo que el servidor rechazo y el reproductor revirtio.
ClearCollect(colIntentos, {cid: "", nombre: "", accion: "", hora: Now(), nfotos: 0});
Clear(colIntentos);
IfError(LoadData(colIntentos, "dbacIntentos", true), Blank());
ClearCollect(colPrefs, {dispositivo: ""});
IfError(LoadData(colPrefs, "dbacPrefs", true), Blank());
Set(varDispositivo, Coalesce(First(colPrefs).dispositivo, ""));
Set(varMetodo, "Camera");
Set(varSlot, "foto1")''', 6) + '''
    StartScreen: ''' + formula("scrLista", 6) + "\n"

APP_YAML = APP


# ---------------------------------------------------------------- scrLista
def scr_lista():
    h = cabecera("L", '"DistriBAC · Mis asignaciones"')
    h += [
        lbl("lblLResumen", '"Abiertas: " & CountRows(Filter(\'DBAC Assignments\', Open = true)) & "  ·  Eventos locales: " & CountRows(\'DBAC Events\')',
            20, 124, "Parent.Width - 40", 32, size="cFsSm", color="cMuted"),
        lbl("lblLMsg", "varMsg", 20, 154, "Parent.Width - 40", 32, size="cFsSm", color="cOk", bold=True),
        C("txtLBuscar", "Classic/TextInput@2.3.2", {"Default": '""', "X": 20, "Y": 190, "Width": "Parent.Width - 40", "Height": 56, "HintText": '"Buscar por cliente, últimos 4 o referencia"',
                                                       "Size": "cFsSm", "Font": "Font.'Segoe UI'", "BorderColor": "cLine", "BorderThickness": "1"}),
        C("galLAsig", "Gallery@2.15.0", {
            "X": 0, "Y": 256, "Width": "Parent.Width", "Height": "Parent.Height - 256 - 96", "TemplateSize": 150, "TemplatePadding": 6,
            "Fill": "cBg", "ShowScrollbar": "false",
            "Items": '''SortByColumns(
    Filter('DBAC Assignments', Open = true
        && (IsBlank(txtLBuscar.Text) || txtLBuscar.Text in Customer || txtLBuscar.Text in Last4 || txtLBuscar.Text in Reference)),
    "sanic_dbac_as_referencia", SortOrder.Ascending)''',
            "OnSelect": "Set(varAsig, ThisItem); Navigate(scrDetalle, ScreenTransition.None)"},
          [rect("recLCard", 16, 4, "Parent.TemplateWidth - 32", "Parent.TemplateHeight - 8", "Color.White"),
           lbl("lblLNombre", "ThisItem.Customer", 32, 12, "Parent.TemplateWidth - 64", 40, bold=True),
           lbl("lblLTarjeta", '"Tarjeta " & ThisItem.\'MAETAR03 Masked\' & "  ·  " & ThisItem.Zone', 32, 52, "Parent.TemplateWidth - 64", 34, size="cFsSm", color="cMuted"),
           lbl("lblLEstado", 'ThisItem.Reference & "  ·  " & ThisItem.\'Type Code\' & "  ·  " & ThisItem.\'Stage Code\'', 32, 88, "Parent.TemplateWidth - 64", 34, size="cFsSm", color="cTeal", bold=True)],
          "Vertical"),
        rect("recLPie", 0, "Parent.Height - 96", "Parent.Width", 96, "Color.White"),
        btn("btnLEstado", '"Estado de envíos"', 16, "Parent.Height - 84", "(Parent.Width - 48) / 2", 72, "Navigate(scrEstado, ScreenTransition.None)"),
        btn("btnLComparar", '"Comparar captura"', "16 + (Parent.Width - 48) / 2 + 16", "Parent.Height - 84", "(Parent.Width - 48) / 2", 72, "Navigate(scrComparar, ScreenTransition.None)", fill="cTealDark"),
    ]
    return pantalla("scrLista", {"Fill": "cBg"}, h)


# ---------------------------------------------------------------- scrDetalle
def scr_detalle():
    h = cabecera("D", '"Asignación"', volver="Navigate(scrLista, ScreenTransition.None)")
    h += [
        lbl("lblDNombre", "varAsig.Customer", 20, 132, "Parent.Width - 40", 44, size="cFsTitulo", bold=True),
        lbl("lblDDatos", '"Tarjeta " & varAsig.\'MAETAR03 Masked\' & "  ·  " & varAsig.Zone & Char(10) & varAsig.Reference & "  ·  " & varAsig.\'Type Code\' & "  ·  etapa " & varEtapa & If(varEtapa <> LookUp(\'DBAC Assignments\', Reference = varAsig.Reference).\'Stage Code\', " (en el teléfono, sin confirmar)", "")',
            20, 176, "Parent.Width - 40", 96, color="cMuted", extra={"VerticalAlign": "VerticalAlign.Top"}),
        lbl("lblDAcciones", '"Acciones disponibles (salen de la configuración)"', 20, 276, "Parent.Width - 40", 36, size="cFsSm", color="cTeal", bold=True),
        C("galDAcciones", "Gallery@2.15.0", {
            "X": 0, "Y": 314, "Width": "Parent.Width", "Height": 270, "TemplateSize": 112, "TemplatePadding": 6, "Fill": "cBg", "ShowScrollbar": "false",
            "Items": '''SortByColumns(
    Filter('DBAC Actions', 'Type Code' = varAsig.'Type Code' && 'Source Code' = varEtapa),
    "sanic_dbac_ac_orden", SortOrder.Ascending)''',
            "OnSelect": "Set(varAccion, ThisItem); Clear(colFotos); Navigate(scrEjecutar, ScreenTransition.None)"},
          [rect("recDCard", 16, 4, "Parent.TemplateWidth - 32", "Parent.TemplateHeight - 8", "Color.White"),
           lbl("lblDAccion", "ThisItem.Name", 32, 10, "Parent.TemplateWidth - 64", 44, bold=True),
           lbl("lblDReq", '"Pide: " & CountRows(Filter(\'DBAC Requirements\', \'Action Code\' = ThisItem.Code && Required = true)) & " obligatorios, " & CountRows(Filter(\'DBAC Requirements\', \'Action Code\' = ThisItem.Code && Required = false)) & " opcionales  →  etapa " & ThisItem.\'Target Code\'',
               32, 58, "Parent.TemplateWidth - 64", 40, size="cFsSm", color="cMuted")],
          "Vertical"),
        lbl("lblDSinAcc", '"No hay acciones para esta etapa (ya está cerrada o la configuración no define ninguna)."', 20, 330, "Parent.Width - 40", 70,
            size="cFsSm", color="cMuted", visible="CountRows(galDAcciones.AllItems) = 0"),
        lbl("lblDHist", '"Eventos de esta asignación (en el teléfono)"', 20, 590, "Parent.Width - 40", 36, size="cFsSm", color="cTeal", bold=True),
        C("galDHist", "Gallery@2.15.0", {
            "X": 0, "Y": 628, "Width": "Parent.Width", "Height": "Parent.Height - 628 - 8", "TemplateSize": 80, "TemplatePadding": 4, "Fill": "cBg", "ShowScrollbar": "false",
            "Items": "SortByColumns(Filter('DBAC Events', StartsWith(Name, varAsig.Reference)), \"sanic_dbac_ev_fechadispositivo\", SortOrder.Descending)"},
          [lbl("lblDHNombre", "ThisItem.Name", 24, 4, "Parent.TemplateWidth - 48", 34, size="cFsSm", bold=True),
           lbl("lblDHEstado", 'If(ThisItem.Validation = \'Validation (DBAC Events)\'.Accepted, "✓ aceptado", If(ThisItem.Validation = \'Validation (DBAC Events)\'.Rejected, "✖ rechazado: " & ThisItem.\'Reject Reason\', "▲ sin confirmar por el servidor (sin subir o esperando fotos)"))',
               24, 38, "Parent.TemplateWidth - 48", 34, size="cFsSm", color="cMuted")],
          "Vertical"),
    ]
    # Etapa efectiva: sin conexion la etapa del servidor no avanza; si hay eventos sin confirmar, manda el destino de la ultima accion
    # local (el servidor igual valida al sincronizar). Sin esto el oficial no puede encadenar Iniciar ruta -> Entregar sin senal.
    etapa = ("With({u: First(SortByColumns(Filter('DBAC Events', StartsWith(Name, varAsig.Reference) && Validation <> 'Validation (DBAC Events)'.Rejected), "
             "\"sanic_dbac_ev_fechadispositivo\", SortOrder.Descending)), a: LookUp('DBAC Assignments', Reference = varAsig.Reference)}, "
             "If(IsBlank(u) || a.'Modified On' >= u.'Device Time', a.'Stage Code', LookUp('DBAC Actions', Code = u.'Action Code').'Target Code'))")
    return pantalla("scrDetalle", {"Fill": "cBg", "OnVisible": "Set(varMsg, \"\"); Set(varEtapa, " + etapa + ")"}, h)


# ---------------------------------------------------------------- scrEjecutar
def scr_ejecutar():
    h = cabecera("E", "varAccion.Name", volver="Navigate(scrDetalle, ScreenTransition.None)")
    h += [
        lbl("lblEAsig", 'varAsig.Customer & "  ·  " & varAsig.\'MAETAR03 Masked\'', 20, 124, "Parent.Width - 40", 36, size="cFsSm", color="cMuted"),
        C("galEReq", "Gallery@2.15.0", {
            "X": 0, "Y": 160, "Width": "Parent.Width", "Height": "Parent.Height - 160 - 330", "TemplateSize": 200, "TemplatePadding": 6, "Fill": "cBg", "ShowScrollbar": "true",
            "Items": '''SortByColumns(Filter('DBAC Requirements', 'Action Code' = varAccion.Code), "sanic_dbac_rq_orden", SortOrder.Ascending)'''},
          [rect("recECard", 16, 4, "Parent.TemplateWidth - 32", "Parent.TemplateHeight - 8", "Color.White"),
           lbl("lblEReq", 'ThisItem.Label & If(ThisItem.Required, "  (obligatorio)", "  (opcional)")', 32, 8, "Parent.TemplateWidth - 64", 36, bold=True),
           lbl("lblEAyuda", "ThisItem.Help", 32, 42, "Parent.TemplateWidth - 64", 30, size="cFsSm", color="cMuted"),
           # foto: vista previa + dos metodos de captura
           C("imgEFoto", IDS["Image"], {"X": 32, "Y": 78, "Width": 150, "Height": 112, "Visible": 'StartsWith(ThisItem.Slot, "foto")',
                                   "Image": "LookUp(colFotos, slot = ThisItem.Slot).foto", "ImagePosition": "ImagePosition.Fit"}),
           btn("btnECam", '"Camera"', 196, 78, "Parent.TemplateWidth - 228", 52, 'Set(varSlot, ThisItem.Slot); Set(varMetodo, "Camera"); Navigate(scrCaptura, ScreenTransition.None)',
               visible='StartsWith(ThisItem.Slot, "foto")', size="cFsSm"),
           btn("btnEAdd", '"Add picture"', 196, 136, "Parent.TemplateWidth - 228", 52, 'Set(varSlot, ThisItem.Slot); Set(varMetodo, "AddMedia"); Navigate(scrCaptura, ScreenTransition.None)',
               fill="cTealDark", visible='StartsWith(ThisItem.Slot, "foto")', size="cFsSm"),
           lbl("lblEGps", 'If(IsBlank(Location.Latitude), "Sin señal GPS todavía (se toma sola al guardar)", "GPS listo: " & Text(Location.Latitude, "0.00000", "en-US") & ", " & Text(Location.Longitude, "0.00000", "en-US"))',
               32, 78, "Parent.TemplateWidth - 64", 60, size="cFsSm", color='If(IsBlank(Location.Latitude), cWarn, cOk)', visible='ThisItem.Slot = "gps"',
               extra={"VerticalAlign": "VerticalAlign.Top"}),
           lbl("lblEComentario", '"Escribilo abajo, en el campo Comentario."', 32, 78, "Parent.TemplateWidth - 64", 40, size="cFsSm", color="cMuted", visible='ThisItem.Slot = "comentario"')],
          "Vertical"),
        rect("recEPie", 0, "Parent.Height - 330", "Parent.Width", 330, "Color.White"),
        C("txtEComentario", "Classic/TextInput@2.3.2", {"Default": '""', "X": 20, "Y": "Parent.Height - 318", "Width": "Parent.Width - 40", "Height": 90, "Mode": "TextMode.MultiLine",
                                                         "HintText": '"Comentario"', "Size": "cFsSm", "Font": "Font.'Segoe UI'", "BorderColor": "cLine", "BorderThickness": "1",
                                                         "Visible": 'CountRows(Filter(\'DBAC Requirements\', \'Action Code\' = varAccion.Code && Slot = "comentario")) > 0'}),
        lbl("lblEMsg", "varMsg", 20, "Parent.Height - 222", "Parent.Width - 40", 76, size="cFsSm", color="If(StartsWith(varMsg, \"✓\"), cOk, cBad)", extra={"VerticalAlign": "VerticalAlign.Top"}),
        btn("btnEGuardar", '"Guardar acción"', 20, "Parent.Height - 140", "Parent.Width - 40", 84, '''// 1) anticipo del cliente (el servidor igual valida: manda el servidor)
Set(varFalta, Concat(
    Filter(Filter('DBAC Requirements', 'Action Code' = varAccion.Code && Required = true),
        (StartsWith(Slot, "foto") && IsBlank(LookUp(colFotos, slot = Slot).foto))
        || (Slot = "gps" && IsBlank(Location.Latitude))
        || (Slot = "comentario" && IsBlank(Trim(txtEComentario.Text)))),
    Label, "; "));
If(!IsBlank(varFalta),
    Set(varMsg, "Falta: " & varFalta),
    With({ cid: Text(GUID()), ahora: Now() },
        // 2) Patch del evento con las fotos (se escribe en la base local del teléfono; el reproductor lo sube al sincronizar)
        IfError(
            Patch('DBAC Events', Defaults('DBAC Events'), {
                Name: varAsig.Reference & " · " & varAccion.Code & " · " & Text(ahora, "hhmmss"),
                'Client Id': cid,
                Assignment: varAsig,
                Action: varAccion,
                'Action Code': varAccion.Code,
                Latitude: Location.Latitude,
                Longitude: Location.Longitude,
                Comment: txtEComentario.Text,
                'Device Time': ahora,
                Device: varDispositivo,
                'Photos Declared': CountRows(colFotos),
                'Capture Methods': Concat(colFotos, slot & "=" & metodo, ";"),
                Photo1: With({f: LookUp(colFotos, slot = "foto1").foto}, If(IsBlank(f), Blank(), {Full: f, Value: f})),
                Photo2: With({f: LookUp(colFotos, slot = "foto2").foto}, If(IsBlank(f), Blank(), {Full: f, Value: f})),
                Photo3: With({f: LookUp(colFotos, slot = "foto3").foto}, If(IsBlank(f), Blank(), {Full: f, Value: f})),
                Validation: 'Validation (DBAC Events)'.Pending
            });
            Collect(colIntentos, {cid: cid, nombre: varAsig.Reference & " · " & varAccion.Code & " · " & Text(ahora, "hhmmss"), accion: varAccion.Code, hora: ahora, nfotos: CountRows(colFotos)});
            IfError(SaveData(colIntentos, "dbacIntentos"), Blank());
            Clear(colFotos);
            Reset(txtEComentario);
            Set(varMsg, "✓ Guardado en el teléfono. Se sube cuando haya conexión.");
            Navigate(scrLista, ScreenTransition.None),
            Set(varMsg, "No se pudo guardar: " & FirstError.Message)
        )
    )
)'''),
    ]
    return pantalla("scrEjecutar", {"Fill": "cBg", "OnVisible": "Set(varMsg, \"\")"}, h)


# ---------------------------------------------------------------- scrCaptura
def scr_captura():
    h = cabecera("C", '"Capturar " & varSlot & " · " & varMetodo', volver="Navigate(scrEjecutar, ScreenTransition.None)")
    h += [
        lbl("lblCAyuda", '''If(varMetodo = "Camera", "Control Camera: tocá la imagen para sacar la foto (máx. 640x480).",
    "Control Add picture: se abre el diálogo del sistema (puede ofrecer galería).")''', 20, 124, "Parent.Width - 40", 70, size="cFsSm", color="cMuted", extra={"VerticalAlign": "VerticalAlign.Top"}),
        C("camCaptura", IDS["Camera"], {"X": 20, "Y": 200, "Width": "Parent.Width - 40", "Height": "(Parent.Width - 40) * 0.75", "Visible": 'varMetodo = "Camera"',
                                   "OnSelect": '''If(!IsBlank(Self.Photo),
    RemoveIf(colFotos, slot = varSlot);
    Collect(colFotos, {slot: varSlot, foto: Self.Photo, metodo: "Camera", kb: 0});
    Navigate(scrEjecutar, ScreenTransition.None))'''}),
        C("addCaptura", IDS["AddMedia"], {"X": 20, "Y": 200, "Width": "Parent.Width - 40", "Height": 90, "Visible": 'varMetodo = "AddMedia"',
                                     "Text": '"Tomar / elegir foto"', "UseMobileCamera": "false",
                                     "OnChange": '''If(!IsBlank(Self.Media),
    RemoveIf(colFotos, slot = varSlot);
    Collect(colFotos, {slot: varSlot, foto: Self.Media, metodo: "AddMedia", kb: 0});
    Navigate(scrEjecutar, ScreenTransition.None))'''}),
        lbl("lblCNota", '"La foto queda solo en memoria de la app hasta guardar la acción. No se guarda en la galería desde esta app (si el sistema la guarda es lo que mide la prueba I1)."',
            20, "Parent.Height - 150", "Parent.Width - 40", 130, size="cFsSm", color="cMuted", extra={"VerticalAlign": "VerticalAlign.Top"}),
    ]
    return pantalla("scrCaptura", {"Fill": "cBg"}, h)


# ---------------------------------------------------------------- scrComparar
def scr_comparar():
    h = cabecera("M", '"Comparar: Camera vs Add picture"', volver="Navigate(scrLista, ScreenTransition.None)")
    h += [
        lbl("lblMInfo", '"Fotografiá el mismo documento de PRUEBA con los dos controles y compará la nitidez. Nada de esto se guarda ni se sube."',
            20, 124, "Parent.Width - 40", 80, size="cFsSm", color="cMuted", extra={"VerticalAlign": "VerticalAlign.Top"}),
        lbl("lblMT1", '"1) Control Camera (tocá la imagen para sacar la foto)"', 20, 206, "Parent.Width - 40", 34, size="cFsSm", color="cTeal", bold=True),
        C("camComparar", IDS["Camera"], {"X": 20, "Y": 242, "Width": 300, "Height": 225, "OnSelect": "Set(varMCam, Self.Photo); Set(varMCamKB, Round(Len(JSON(Self.Photo, JSONFormat.IncludeBinaryData)) * 0.75 / 1024, 0))"}),
        C("imgMCam", IDS["Image"], {"X": 336, "Y": 242, "Width": "Parent.Width - 356", "Height": 225, "Image": "varMCam", "ImagePosition": "ImagePosition.Fit"}),
        lbl("lblMCamInfo", 'If(IsBlank(varMCam), "Sin foto todavía", "Camera: ~" & varMCamKB & " KB (máx. 640x480 px)")',
            20, 470, "Parent.Width - 40", 34, size="cFsSm", color="cMuted"),
        lbl("lblMT2", '"2) Control Add picture (abre el diálogo del sistema)"', 20, 512, "Parent.Width - 40", 34, size="cFsSm", color="cTeal", bold=True),
        C("addComparar", IDS["AddMedia"], {"X": 20, "Y": 548, "Width": 300, "Height": 80, "Text": '"Add picture"', "UseMobileCamera": "false", "OnChange": "Set(varMAdd, Self.Media); Set(varMAddKB, Round(Len(JSON(Self.Media, JSONFormat.IncludeBinaryData)) * 0.75 / 1024, 0))"}),
        C("imgMAdd", IDS["Image"], {"X": 336, "Y": 548, "Width": "Parent.Width - 356", "Height": 225, "Image": "varMAdd", "ImagePosition": "ImagePosition.Fit"}),
        lbl("lblMAddInfo", 'If(IsBlank(varMAdd), "Sin foto todavía", "Add picture: ~" & varMAddKB & " KB (resolución completa del teléfono)")',
            20, 780, "Parent.Width - 40", 34, size="cFsSm", color="cMuted"),
        lbl("lblMQ", '"¿Se lee el texto pequeño de cada foto? Anotalo en resultados/registro.md."', 20, 820, "Parent.Width - 40", 60, size="cFsSm", color="cInk"),
    ]
    return pantalla("scrComparar", {"Fill": "cBg", "OnVisible": "Set(varMCam, Blank()); Set(varMAdd, Blank()); Set(varMCamKB, 0); Set(varMAddKB, 0)"}, h)


# ---------------------------------------------------------------- scrEstado
def scr_estado():
    h = cabecera("S", '"Estado de envíos"', volver="Navigate(scrLista, ScreenTransition.None)")
    h += [
        C("txtSDispositivo", "Classic/TextInput@2.3.2", {"X": 20, "Y": 130, "Width": "Parent.Width - 40", "Height": 56, "Default": "varDispositivo",
                                                          "HintText": '"Nombre de este teléfono (ej. Android-Pixel / iPhone-12)"', "Size": "cFsSm", "Font": "Font.'Segoe UI'",
                                                          "BorderColor": "cLine", "BorderThickness": "1",
                                                          "OnChange": '''Set(varDispositivo, Self.Text);
ClearCollect(colPrefs, {dispositivo: Self.Text});
IfError(SaveData(colPrefs, "dbacPrefs"), Blank())'''}),
        lbl("lblSPend", '"▲ Sin confirmar por el servidor: " & CountRows(Filter(\'DBAC Events\', Validation = \'Validation (DBAC Events)\'.Pending))', 20, 200, "Parent.Width - 40", 44, color="cWarn", bold=True),
        lbl("lblSEsp", '"✓ Aceptados por el servidor: " & CountRows(Filter(\'DBAC Events\', Validation = \'Validation (DBAC Events)\'.Accepted))', 20, 246, "Parent.Width - 40", 44, color="cMuted", bold=True),
        lbl("lblSOk", '"✓ Sincronizados y aceptados: " & CountRows(Filter(\'DBAC Events\', Validation = \'Validation (DBAC Events)\'.Accepted))', 20, 292, "Parent.Width - 40", 44, color="cOk", bold=True),
        lbl("lblSRej", '"✖ Rechazados (marcados por el servidor): " & CountRows(Filter(\'DBAC Events\', Validation = \'Validation (DBAC Events)\'.Rejected))', 20, 338, "Parent.Width - 40", 44, color="cBad", bold=True),
        lbl("lblSRev", '''"✖ Rechazados y revertidos en el teléfono: " & CountRows(Filter(colIntentos, DateDiff(hora, Now(), TimeUnit.Minutes) > 2 && CountRows(Filter('DBAC Events', 'Client Id' = cid)) = 0))
    & If(gblSync = "ok", "", "  (se confirma cuando termina de sincronizar)")''', 20, 384, "Parent.Width - 40", 70, color="cBad", bold=True, extra={"VerticalAlign": "VerticalAlign.Top"}),
        btn("btnSDevice", '"Abrir estado del dispositivo / errores de sincronización"', 20, 462, "Parent.Width - 40", 76, "ShowHostInfo(HostInfo.OfflineSync)", fill="cTealDark", size="cFsSm"),
        lbl("lblSLista", '"Eventos en el teléfono"', 20, 548, "Parent.Width - 40", 34, size="cFsSm", color="cTeal", bold=True),
        C("galSEventos", "Gallery@2.15.0", {
            "X": 0, "Y": 584, "Width": "Parent.Width", "Height": "Parent.Height - 584 - 8", "TemplateSize": 96, "TemplatePadding": 4, "Fill": "cBg", "ShowScrollbar": "true",
            "Items": 'SortByColumns(\'DBAC Events\', "sanic_dbac_ev_fechadispositivo", SortOrder.Descending)'},
          [rect("recSCard", 16, 2, "Parent.TemplateWidth - 32", "Parent.TemplateHeight - 4", "Color.White"),
           lbl("lblSENombre", "ThisItem.Name", 28, 4, "Parent.TemplateWidth - 56", 32, size="cFsSm", bold=True),
           lbl("lblSEEstado", 'If(ThisItem.Validation = \'Validation (DBAC Events)\'.Accepted, "✓ aceptado", If(ThisItem.Validation = \'Validation (DBAC Events)\'.Rejected, "✖ rechazado", "▲ sin confirmar"))',
               28, 36, "Parent.TemplateWidth - 56", 28, size="cFsSm", color="cMuted"),
           lbl("lblSEMotivo", "ThisItem.'Reject Reason'", 28, 62, "Parent.TemplateWidth - 56", 28, size="cFsSm", color="cBad", visible="!IsBlank(ThisItem.'Reject Reason')")],
          "Vertical"),
    ]
    return pantalla("scrEstado", {"Fill": "cBg"}, h)


def main():
    os.makedirs(SRC, exist_ok=True)
    for viejo in os.listdir(SRC):
        if viejo.endswith(".pa.yaml"):
            os.remove(os.path.join(SRC, viejo))
    archivos = {"App.pa.yaml": APP_YAML, "scrLista.pa.yaml": scr_lista(), "scrDetalle.pa.yaml": scr_detalle(), "scrEjecutar.pa.yaml": scr_ejecutar(),
                "scrCaptura.pa.yaml": scr_captura(), "scrComparar.pa.yaml": scr_comparar(), "scrEstado.pa.yaml": scr_estado()}
    for n, c in archivos.items():
        open(os.path.join(SRC, n), "w", encoding="utf-8").write(c)
    print(f"generados {len(archivos)} archivos en {SRC}")


if __name__ == "__main__":
    sys.exit(main())
