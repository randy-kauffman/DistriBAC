#!/usr/bin/env python3
"""Chequeo estatico de la fuente de la app (sin Studio): parsea cada .pa.yaml y comprueba que los nombres que usan las formulas
existan en el entorno (nombres visibles en ingles de tablas, columnas, lookups y choices).

    python3 herramientas/verificar_app.py

Es una red de seguridad, no un compilador de Power Fx: detecta una columna renombrada/inexistente ANTES de importar la app
(con `pac canvas pack` una formula con un nombre mal escrito entra igual y recien Studio la marca en rojo).
"""
import os
import re
import sys

import yaml

from lib import *  # noqa: F401,F403
from modelo import TABLAS_DEF, LOOKUPS, etiqueta_de  # noqa: F401

SRC = os.path.join(os.path.dirname(AQUI), "app", "Src")
SISTEMA = {"Created On", "Modified On", "Owner", "Status", "Status Reason", "Created By", "Modified By"}
LIBRES = {"Segoe UI"}  # nombres de fuente y similares que no son datos


def en(label):
    for l in label["LocalizedLabels"]:
        if l["LanguageCode"] == 1033:
            return l["Label"]


def nombres_validos():
    tablas, columnas, choices = set(), set(), set()
    for t, d in TABLAS_DEF.items():
        tablas.add(d["plural_en"])
        for c in [d["primaria"]] + d["columnas"]:
            columnas.add(en(c["DisplayName"]))
            if c.get("OptionSet") and c["AttributeType"] == "Picklist":
                choices.add(f"{en(c['DisplayName'])} ({d['plural_en']})")
    for _, _, _, es, en_, _ in LOOKUPS:
        columnas.add(en_)
    return tablas, columnas, choices


def citados(texto):
    out = set()
    for linea in texto.splitlines():
        linea = re.sub(r'"(?:[^"]|"")*"', '""', linea)
        linea = linea.split("//", 1)[0]
        out.update(m.replace("''", "'") for m in re.findall(r"'((?:[^']|'')+)'", linea))
    return out


def main():
    tablas, columnas, choices = nombres_validos()
    validos = tablas | columnas | choices | SISTEMA | LIBRES
    errores, total = [], 0
    for f in sorted(os.listdir(SRC)):
        if not f.endswith(".pa.yaml"):
            continue
        ruta = os.path.join(SRC, f)
        texto = open(ruta, encoding="utf-8").read()
        try:
            yaml.compose(texto, Loader=yaml.SafeLoader)
        except yaml.YAMLError as e:
            errores.append(f"{f}: YAML invalido ({str(e).splitlines()[0]})")
            continue
        # nombres de control repetidos (deben ser unicos en toda la app)
        for n in re.findall(r"^\s+- (\w+):\s*$", texto, re.M):
            total += 1
        for n in sorted(citados(texto)):
            if n not in validos:
                errores.append(f"{f}: el nombre '{n}' no existe en el modelo (tablas, columnas, lookups o choices)")
    todos = []
    for f in sorted(os.listdir(SRC)):
        if f.endswith(".pa.yaml"):
            todos += re.findall(r"^\s+- (\w+):\s*$", open(os.path.join(SRC, f), encoding="utf-8").read(), re.M)
    repetidos = sorted({n for n in todos if todos.count(n) > 1})
    if repetidos:
        errores.append(f"nombres de control repetidos: {repetidos}")
    # palabras sueltas que se usan como columnas
    sueltas = ["Customer", "Last4", "Reference", "Zone", "Open", "Name", "Code", "Label", "Required", "Slot", "Help", "Validation",
               "Assignment", "Action", "Latitude", "Longitude", "Comment", "Device", "Photo1", "Photo2", "Photo3"]
    faltan = [w for w in sueltas if w not in columnas]
    if faltan:
        errores.append(f"columnas usadas sin definicion en el modelo: {faltan}")
    for e in errores:
        print("  ERROR", e)
    return salida("ok" if not errores else "difiere", "verificar_app", f"{len(todos)} controles, {len(errores)} problemas")


if __name__ == "__main__":
    sys.exit(main())
