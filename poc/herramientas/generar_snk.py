#!/usr/bin/env python3
"""Genera la clave de nombre seguro (.snk) para firmar el ensamblado de plugins, SIN la herramienta `sn.exe`.
La clave se guarda FUERA del arbol del proyecto (por defecto ~/.local/share/distribac-poc/distribac.snk, modo 600) y nunca se imprime.
Dataverse rechaza actualizar un ensamblado con una clave distinta de la registrada: conservar este archivo.
Imprime solo el PublicKeyToken (dato publico).
"""
import hashlib
import os
import struct
import sys

from cryptography.hazmat.primitives.asymmetric import rsa

RUTA = os.path.expanduser(os.environ.get("DISTRIBAC_SNK", "~/.local/share/distribac-poc/distribac.snk"))


def _le(n, largo):
    return n.to_bytes(largo, "little")


def blob_privado(priv):
    pn = priv.private_numbers()
    pub = pn.public_numbers
    bits = pub.n.bit_length()
    bits = (bits + 7) // 8 * 8
    n8, h8 = bits // 8, bits // 16
    cab = struct.pack("<BBHI", 0x07, 0x02, 0, 0x2400)
    rsa2 = struct.pack("<III", 0x32415352, bits, pub.e)
    return cab + rsa2 + _le(pub.n, n8) + _le(pn.p, h8) + _le(pn.q, h8) + _le(pn.dmp1, h8) + _le(pn.dmq1, h8) + _le(pn.iqmp, h8) + _le(pn.d, n8)


def token_publico(priv):
    pub = priv.private_numbers().public_numbers
    bits = (pub.n.bit_length() + 7) // 8 * 8
    blob = struct.pack("<BBHI", 0x06, 0x02, 0, 0x2400) + struct.pack("<III", 0x31415352, bits, pub.e) + _le(pub.n, bits // 8)
    clave = struct.pack("<III", 0x2400, 0x8004, len(blob)) + blob
    return hashlib.sha1(clave).digest()[-8:][::-1].hex()


def token_de_archivo(ruta=RUTA):
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateNumbers, RSAPublicNumbers
    d = open(ruta, "rb").read()
    bits = struct.unpack_from("<I", d, 12)[0]
    e = struct.unpack_from("<I", d, 16)[0]
    o = 20
    def lee(l):
        nonlocal o
        v = int.from_bytes(d[o:o + l], "little"); o += l; return v
    n = lee(bits // 8); p = lee(bits // 16); q = lee(bits // 16); dp = lee(bits // 16); dq = lee(bits // 16); iq = lee(bits // 16); dd = lee(bits // 8)
    return token_publico(RSAPrivateNumbers(p, q, dd, dp, dq, iq, RSAPublicNumbers(e, n)).private_key())


def main():
    if os.path.exists(RUTA):
        print(f"ya existe {RUTA} (no se pisa). PublicKeyToken: {token_de_archivo()}")
        return 0
    os.makedirs(os.path.dirname(RUTA), exist_ok=True)
    priv = rsa.generate_private_key(65537, 2048)
    fd = os.open(RUTA, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(blob_privado(priv))
    print(f"clave creada en {RUTA}. PublicKeyToken: {token_publico(priv)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
