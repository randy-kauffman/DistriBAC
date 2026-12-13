#!/usr/bin/env python3
"""Inyecta el codigo de la canvas app 'DistriBAC PoC' en el CASCARON que el usuario creo en Studio y la importa (patron de
cobranza-movil/scripts/pan/paso7_desplegar.py, adaptado).

    python3 herramientas/desplegar_app.py                # plan: exporta, valida y empaqueta; NO importa
    python3 herramientas/desplegar_app.py --aplicar      # ademas importa la solucion y verifica releyendo la app importada

Que hace:
 1. Comprueba que el perfil activo de pac apunta al MISMO entorno que las credenciales.
 2. Exporta la solucion de la PoC y localiza el cascaron por su nombre visible ('DistriBAC PoC'). Exige que tenga las 6 tablas DBAC
    como fuentes de datos y un Camera, un Add picture y un Image en alguna pantalla: de ahi lee los identificadores EXACTOS de esos
    controles (no se adivinan; `pac canvas pack` no valida nombres de control).
 3. Genera app/Src (generar_src.py), lo valida (YAML + nombres contra el modelo) y arma el .msapr desde el .msapp del cascaron
    (un .msapr es el .msapp descomprimido con prefijo `msapp/` mas msapr-header.json; la fuente Src va aparte).
 4. Fija ManualOfflineProfileId = perfil 'DistriBAC PoC - Oficial', empaqueta con `pac canvas pack`, reemplaza el .msapp en el zip
    de la solucion, actualiza CdsDependencies (componente 161 = perfil offline) y DatabaseReferences, e importa.
 5. Con --aplicar: guarda el estado de los pasos de plugin de la PoC y lo restaura despues (la importacion puede apagarlos), y
    re-exporta para comprobar que la app importada trae el perfil offline y exactamente las pantallas generadas.
Nunca toca otra solucion ni otra app.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import yaml

from lib import *  # noqa: F401,F403
import inst_plugin

RAIZ = os.path.dirname(AQUI)
APP_DIR = os.path.join(RAIZ, "app")
PAC = os.path.expanduser("~/.dotnet/tools/pac")
APLICAR = "--aplicar" in sys.argv
TMP = tempfile.mkdtemp(prefix="distribac-app-")
PROHIBIDAS = {"Classic/Button": {"AccessibleLabel"}, "Label": {"RadiusTopLeft", "RadiusTopRight", "RadiusBottomLeft", "RadiusBottomRight"},
              "Classic/Icon": {"RadiusTopLeft", "RadiusTopRight", "RadiusBottomLeft", "RadiusBottomRight"}}


class MsappZip:
    """Lee un .msapp normalizando las rutas: Studio las guarda con '\\' y pac con '/'."""
    def __init__(self, origen):
        self._z = zipfile.ZipFile(origen)
        self._map = {n.replace("\\", "/"): n for n in self._z.namelist()}

    def namelist(self):
        return list(self._map)

    def read(self, n):
        return self._z.read(self._map[n])


def pac(*args):
    r = subprocess.run([PAC, *args], capture_output=True, text=True)
    salida_ = (r.stdout + r.stderr).strip().splitlines()
    if r.returncode != 0 or any("error" in l.lower() for l in salida_[-3:]):
        raise SystemExit(f"pac {' '.join(args[:2])} fallo:\n" + "\n".join(salida_[-8:]))
    return salida_


def revisar_yaml(carpeta):
    errores = []
    for raiz, _, archivos in os.walk(os.path.join(carpeta, "Src")):
        for a in archivos:
            if not a.endswith(".pa.yaml"):
                continue
            ruta = os.path.join(raiz, a)
            try:
                yaml.compose(open(ruta, encoding="utf-8"), Loader=yaml.SafeLoader)
            except yaml.YAMLError as e:
                errores.append(f"{a}: YAML invalido ({str(e).splitlines()[0]})")
                continue
            ctl = None
            for n, l in enumerate(open(ruta, encoding="utf-8"), 1):
                m = re.match(r"^\s+Control: (\S+?)(@|$)", l)
                if m:
                    ctl = m.group(1)
                    continue
                m = re.match(r"^\s+(\w+): ", l)
                if m and ctl and m.group(1) in PROHIBIDAS.get(ctl, ()):
                    errores.append(f"{a}:{n} {ctl} no admite {m.group(1)}")
    if errores:
        raise SystemExit("YAML que Studio rechaza:\n  " + "\n  ".join(errores))


def ids_de_controles(textos):
    ids = set()
    for t in textos:
        ids.update(re.findall(r"^\s+Control: (\S+)", t, re.M))
    def elegir(pred):
        c = [i for i in sorted(ids) if pred(i.split("@")[0].split("/")[-1].lower())]
        return c[0] if c else None
    return {"Camera": elegir(lambda b: b == "camera"), "AddMedia": elegir(lambda b: "addmedia" in b or "addpicture" in b or b == "addmediabutton"),
            "Image": elegir(lambda b: b in ("image", "classicimage")), "_todos": sorted(ids)}


def main():
    dv = cliente()
    est, who, _ = dv.call("GET", "WhoAmI")
    exigir(est, who, "WhoAmI")
    quien = "\n".join(pac("org", "who"))
    if who["OrganizationId"].lower() not in quien.lower():
        return salida("error", "desplegar_app", "el perfil activo de pac apunta a OTRO entorno que las credenciales (pac auth select / pac auth create)")
    est, b, _ = dv.call("GET", f"mobileofflineprofiles?$select=mobileofflineprofileid&$filter=name eq '{PERFIL_OFFLINE}'")
    if not b.get("value"):
        return salida("error", "desplegar_app", f"falta el perfil offline '{PERFIL_OFFLINE}': correr instalar.py")
    perfil = b["value"][0]["mobileofflineprofileid"]

    fresco = os.path.join(TMP, "fresh.zip")
    pac("solution", "export", "--name", SOLUCION, "--path", fresco, "--managed", "false", "--overwrite")
    zin = zipfile.ZipFile(fresco)
    cust = zin.read("customizations.xml").decode("utf-8")
    bloques = re.findall(r"<CanvasApp>.*?</CanvasApp>", cust, re.S)
    mios = [x for x in bloques if re.search(rf"<DisplayName>{re.escape(APP_NOMBRE_VISIBLE)}</DisplayName>", x)]
    if len(mios) != 1:
        return salida("error", "desplegar_app", f"en la solucion {SOLUCION} hay {len(mios)} canvas apps llamadas '{APP_NOMBRE_VISIBLE}' (se espera 1): crear el cascaron segun guia/paso-a-paso.md")
    nombre = re.search(r"<Name>(.*?)</Name>", mios[0]).group(1)
    ruta_msapp = f"CanvasApps/{nombre}_DocumentUri.msapp"
    cascaron = MsappZip(__import__("io").BytesIO(zin.read(ruta_msapp)))
    print(f"cascaron: {nombre} ({len(cascaron.namelist())} entradas)")

    # fuentes de datos del cascaron
    ds = json.loads(cascaron.read("References/DataSources.json"))["DataSources"]
    logicos = {d.get("LogicalName") for d in ds if d.get("Type") == "NativeCDSDataSourceInfo"}
    faltan = [t for t in TABLAS if t not in logicos]
    if faltan:
        return salida("error", "desplegar_app", f"al cascaron le faltan fuentes de datos: {faltan} (Data -> Add data -> buscar 'DBAC')")
    # nombres visibles que Studio guardo (deben ser los del modelo)
    por_logico = {d["LogicalName"]: d["Name"] for d in ds if d.get("Type") == "NativeCDSDataSourceInfo" and d.get("LogicalName") in TABLAS}
    for t, n in por_logico.items():
        if n != TABLAS_DEF_PLURAL[t]:
            return salida("error", "desplegar_app", f"la fuente {t} se llama '{n}' en el cascaron y se esperaba '{TABLAS_DEF_PLURAL[t]}': quitarla y volver a agregarla (el esquema se refresco despues)")
    # identificadores de control
    yamls = [cascaron.read(n).decode("utf-8") for n in cascaron.namelist() if n.startswith("Src/") and n.endswith(".pa.yaml")]
    ids = ids_de_controles(yamls)
    print("controles presentes en el cascaron:", ids["_todos"])
    ausentes = [k for k in ("Camera", "AddMedia", "Image") if not ids[k]]
    if ausentes:
        return salida("error", "desplegar_app", f"el cascaron no tiene un control {ausentes}: insertar Camera, Add picture e Image en Screen1 (guia, paso del cascaron) y publicar")
    json.dump({k: ids[k] for k in ("Camera", "AddMedia", "Image")}, open(os.path.join(APP_DIR, "ids_controles.json"), "w"), indent=1)
    print("identificadores de control tomados del cascaron:", {k: ids[k] for k in ("Camera", "AddMedia", "Image")})

    # generar + validar
    sys.path.insert(0, APP_DIR)
    import importlib
    import generar_src
    importlib.reload(generar_src)
    generar_src.main()
    import verificar_app
    if verificar_app.main() != 0:
        return salida("error", "desplegar_app", "la fuente de la app no pasa verificar_app.py")

    fuentes = os.path.join(TMP, "fuentes")
    os.makedirs(os.path.join(fuentes, "Src"))
    for f in os.listdir(os.path.join(APP_DIR, "Src")):
        shutil.copy(os.path.join(APP_DIR, "Src", f), os.path.join(fuentes, "Src", f))
    pantallas = [f[:-8] for f in sorted(os.listdir(os.path.join(fuentes, "Src"))) if f.startswith("scr")]
    open(os.path.join(fuentes, "Src", "_EditorState.pa.yaml"), "w", encoding="utf-8").write(
        "EditorState:\n  ScreensOrder:\n" + "".join(f"    - {p}\n" for p in pantallas))
    revisar_yaml(fuentes)
    # msapr desde el msapp del cascaron
    props = json.loads(cascaron.read("Properties.json"))
    props["ManualOfflineProfileId"] = perfil
    msapr = os.path.join(fuentes, f"{nombre}_DocumentUri.msapr")
    with zipfile.ZipFile(msapr, "w", zipfile.ZIP_DEFLATED) as zo:
        zo.writestr("msapr-header.json", json.dumps({"MsaprStructureVersion": "0.1", "UnpackedConfiguration": {"ContentTypes": ["PaYamlSourceCode"]}}, indent=2))
        for n in cascaron.namelist():
            if n.startswith("Src/") or n == "packed.json":
                continue
            data = json.dumps(props, ensure_ascii=False, indent=2).encode("utf-8") if n == "Properties.json" else cascaron.read(n)
            zo.writestr("msapp/" + n, data)
    nuevo = os.path.join(TMP, nombre + ".msapp")
    pac("canvas", "pack", "--sources", fuentes, "--msapp", nuevo)
    pk = MsappZip(nuevo)
    en_msapp = sorted(n for n in pk.namelist() if n.startswith("Src/") and n.endswith(".pa.yaml") and n != "Src/_EditorState.pa.yaml")
    esperado = sorted("Src/" + p + ".pa.yaml" for p in pantallas) + ["Src/App.pa.yaml"]
    if sorted(en_msapp) != sorted(esperado):
        return salida("error", "desplegar_app", f"el .msapp empaquetado trae {en_msapp}, se esperaba {esperado}")
    if json.loads(pk.read("Properties.json")).get("ManualOfflineProfileId") != perfil:
        return salida("error", "desplegar_app", "el .msapp empaquetado no trae el perfil offline")
    print(f"empaquetado: {len(en_msapp)} archivos .pa.yaml, perfil offline {perfil}")

    # customizations.xml: DatabaseReferences (las deja Studio) y CdsDependencies con el perfil 161
    bloque = mios[0]
    m2 = re.search(r"<CdsDependencies>(.*?)</CdsDependencies>", bloque, re.S)
    dep = json.loads(html.unescape(m2.group(1)))
    dep["cdsdependencies"] = [d for d in dep["cdsdependencies"] if d.get("componenttype") != 161] + [{"dependencyid": perfil, "componenttype": 161}]
    bloque2 = bloque.replace(m2.group(0), "<CdsDependencies>" + html.escape(json.dumps(dep, separators=(",", ":")), quote=False) + "</CdsDependencies>")
    cust2 = cust.replace(bloque, bloque2)
    deploy = os.path.join(TMP, "deploy.zip")
    with zipfile.ZipFile(deploy, "w") as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename == "customizations.xml":
                data = cust2.encode("utf-8")
            elif it.filename == ruta_msapp:
                data = open(nuevo, "rb").read()
            zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
            zi.compress_type = it.compress_type
            zi.external_attr = it.external_attr
            zout.writestr(zi, data)
    print("deploy.zip listo:", deploy)
    if not APLICAR:
        return salida("ok", "desplegar_app(plan)", "empaquetado y validado; nada importado (repetir con --aplicar)")

    def estado_pasos():
        est, b, _ = dv.call("GET", f"sdkmessageprocessingsteps?$select=sdkmessageprocessingstepid,statecode,name&$filter=startswith(name,'{inst_plugin.NS}')")
        return {x["sdkmessageprocessingstepid"]: (x["name"], x["statecode"]) for x in b["value"]}
    antes = estado_pasos()
    try:
        for intento in range(10):
            try:
                for l in pac("solution", "import", "--path", deploy, "--force-overwrite", "--publish-changes")[-3:]:
                    print(" ", l)
                break
            except SystemExit as e:
                if "AppLeaseConflict" in str(e) and intento < 9:
                    print("  la app esta tomada en Studio (AppLeaseConflict): cerrar Studio. Reintento en 60 s")
                    time.sleep(60)
                    continue
                raise
    finally:
        despues = estado_pasos()
        for i, (n, st) in antes.items():
            if despues.get(i, (n, st))[1] != st:
                dv.call("PATCH", f"sdkmessageprocessingsteps({i})", {"statecode": st, "statuscode": 1 if st == 0 else 2})
                print(f"  paso restaurado: {n}")
    # verificacion: releer la app importada
    chk = os.path.join(TMP, "chk.zip")
    pac("solution", "export", "--name", SOLUCION, "--path", chk, "--managed", "false", "--overwrite")
    zc = zipfile.ZipFile(chk)
    ap = MsappZip(__import__("io").BytesIO(zc.read(ruta_msapp)))
    prop = json.loads(ap.read("Properties.json"))
    srcs = sorted(n for n in ap.namelist() if n.startswith("Src/") and n.endswith(".pa.yaml") and "_EditorState" not in n)
    iguales = all(ap.read(n) == pk.read(n) for n in en_msapp if n in ap.namelist())
    ok = prop.get("ManualOfflineProfileId") == perfil and srcs == en_msapp and iguales
    est, b, _ = dv.call("GET", f"canvasapps?$select=displayname,name,appversion,status&$filter=name eq '{nombre}'")
    print("  canvasapp en el entorno:", b.get("value"))
    return salida("ok" if ok else "difiere", "desplegar_app",
                  f"importada; releida: perfil offline={prop.get('ManualOfflineProfileId') == perfil}, pantallas={len(srcs)}, fuente identica={iguales}")


if __name__ == "__main__":
    from modelo import TABLAS_DEF
    TABLAS_DEF_PLURAL = {t: d["plural_en"] for t, d in TABLAS_DEF.items()}
    sys.exit(main())
