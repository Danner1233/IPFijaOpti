# -*- coding: utf-8 -*-
"""Casos bridge pendientes (TCO de ONNET e INCLA de ATP), compartidos por todo el equipo.

Una cuenta de red neutra con bridge se cierra como Exitosa, pero el bridge queda pendiente del caso que crea el PEM
(TCO en ServiceNow para ONNET, INCLA en JIRA para ATP). Cada caso es un archivo propio:

    <carpeta_equipo>/bridges/<TCO|INCLA>_<numero>.json

(uno por caso: dos PC casi nunca escriben el mismo, asi OneDrive no crea copias en conflicto). Guarda lo necesario
para terminar el bridge sin volver a buscar: solicitud, cuenta RR, serial, MAC, nombre de la ONT, IP bridge y el
direccionamiento final; quien lo creo y cuando; y, al cerrarlo, quien lo marco resuelto y cuando.
"""
import json
import os
import re
from datetime import datetime

CARPETA = "bridges"
TIPO = {"ONNET": "TCO", "ATP": "INCLA"}
PENDIENTE, RESUELTO = "Pendiente", "Resuelto"
CAMPOS = ("tipo", "numero", "red", "solicitud", "rr", "cliente", "ont", "serial", "mac", "ip", "ip_bridge",
          "mascara_bridge", "gateway_bridge", "direccionamiento", "creado_por", "creado_en", "estado",
          "resuelto_por", "resuelto_en")


def _iso(d):
    return d.isoformat(timespec="seconds")


def _dt(s):
    try:
        return datetime.fromisoformat(s) if s else None
    except (ValueError, TypeError):
        return None


def carpeta(carpeta_equipo):
    return os.path.join(carpeta_equipo, CARPETA)


def limpiar_numero(numero):
    """'INCLA-1234 ' -> 'INCLA-1234' (sin espacios ni caracteres que no van en un nombre de archivo)."""
    return re.sub(r"[^\w\-]", "", " ".join(str(numero or "").split()).replace(" ", "-"))


def archivo(carpeta_equipo, tipo, numero):
    return os.path.join(carpeta(carpeta_equipo), "%s_%s.json" % (tipo, limpiar_numero(numero)))


def _leer(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _escribir(ruta, d):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def registrar(carpeta_equipo, datos, ahora=None):
    """Crea (o actualiza) el caso. Si ya existia conserva quien lo creo, cuando y su estado.
    Devuelve el registro guardado. ValueError si falta la carpeta, la red neutra o el numero."""
    if not carpeta_equipo:
        raise ValueError("Configure la carpeta del equipo en Ajustes para registrar el caso.")
    tipo = TIPO.get(str(datos.get("red") or "").upper())
    numero = limpiar_numero(datos.get("numero"))
    if not tipo:
        raise ValueError("El caso bridge solo aplica a redes ONNET (TCO) y ATP (INCLA).")
    if not numero:
        raise ValueError("Escriba el número del %s." % tipo)
    ruta = archivo(carpeta_equipo, tipo, numero)
    previo = _leer(ruta)
    reg = {k: str(datos.get(k) or "") for k in CAMPOS}
    reg.update(tipo=tipo, numero=numero, red=str(datos.get("red")).upper())
    for k in ("creado_por", "creado_en", "estado", "resuelto_por", "resuelto_en"):
        if previo.get(k):
            reg[k] = previo[k]
    reg["creado_en"] = reg["creado_en"] or _iso(ahora or datetime.now())
    reg["estado"] = reg["estado"] or PENDIENTE
    for k, v in previo.items():                  # lo que ya tenia y ahora llega vacio, se conserva
        if k in CAMPOS and v and not reg.get(k):
            reg[k] = v
    _escribir(ruta, reg)
    return reg


def listar(carpeta_equipo, estado="", texto="", red=""):
    """Casos (dict) filtrados por estado (Pendiente/Resuelto/''), red (ATP/ONNET/'') y texto (numero, solicitud,
    cuenta, serial, MAC, IP o PEM). Pendientes primero y los mas viejos arriba; luego los resueltos recientes."""
    try:
        nombres = [n for n in os.listdir(carpeta(carpeta_equipo)) if n.endswith(".json")]
    except OSError:
        return []
    t = str(texto or "").strip().lower()
    out = []
    for n in nombres:
        r = _leer(os.path.join(carpeta(carpeta_equipo), n))
        if not r.get("numero"):
            continue
        r["_archivo"] = n
        if estado and r.get("estado") != estado:
            continue
        if red and r.get("red") != red:
            continue
        if t and t not in " ".join(str(r.get(k) or "") for k in (
                "tipo", "numero", "solicitud", "rr", "serial", "mac", "ip", "ip_bridge", "creado_por", "cliente",
                "ont")).lower():
            continue
        out.append(r)
    pend = sorted((r for r in out if r.get("estado") != RESUELTO), key=lambda r: r.get("creado_en") or "")
    res = sorted((r for r in out if r.get("estado") == RESUELTO), key=lambda r: r.get("resuelto_en") or "",
                 reverse=True)
    return pend + res


def cambiar_estado(carpeta_equipo, nombre_archivo, resuelto, quien, ahora=None):
    """Marca el caso resuelto (con quien y cuando) o lo vuelve a dejar pendiente. Devuelve el registro."""
    ruta = os.path.join(carpeta(carpeta_equipo), os.path.basename(nombre_archivo))
    r = _leer(ruta)
    if not r:
        raise ValueError("No se encontró el caso (¿lo borraron de la carpeta?).")
    r.pop("_archivo", None)
    if resuelto:
        r.update(estado=RESUELTO, resuelto_por=quien, resuelto_en=_iso(ahora or datetime.now()))
    else:
        r.update(estado=PENDIENTE, resuelto_por="", resuelto_en="")
    _escribir(ruta, r)
    return r


def dias(r, ahora=None):
    """Dias que lleva pendiente (o que tardo en resolverse)."""
    ini = _dt(r.get("creado_en"))
    fin = _dt(r.get("resuelto_en")) if r.get("estado") == RESUELTO else (ahora or datetime.now())
    if not ini or not fin:
        return 0
    return max(0, (fin.date() - ini.date()).days)


def fecha_corta(iso):
    d = _dt(iso)
    return d.strftime("%d/%m/%Y %H:%M") if d else "—"


def _sol(rec):
    from . import plantilla as pl
    try:
        return pl.parsear_solicitud(rec.get("txt_sol", "")) if (rec or {}).get("txt_sol") else {}
    except Exception:
        return {}


def red_neutra(rec):
    """'ONNET' / 'ATP' si la solicitud es de red neutra (por el Capa 2 que encontro el script o, si aun no corre,
    por PROPIEDAD RED de la solicitud); '' si es de Claro u otra."""
    red = str((rec or {}).get("red") or "").upper()
    if red in TIPO:
        return red
    p = (_sol(rec).get("propiedad_red") or "").upper()
    if "ONNET" in p:
        return "ONNET"
    if "ATP" in p:
        return "ATP"
    return ""


def ids_red_neutra(rec):
    """{'red','reserva','servicio'} de la solicitud de red neutra (ID RESERVA / ID SERVICIO de su red)."""
    red = red_neutra(rec)
    s = _sol(rec)
    k = red.lower()
    return {"red": red, "reserva": s.get("id_reserva_" + k, "") if red else "",
            "servicio": s.get("id_servicio_" + k, "") if red else ""}


def plantilla_tco(rec):
    """Plantilla para crear el TCO de bridge (ONNET) con lo de la solicitud y de la ONT (ACS / script)."""
    from . import plantilla as pl
    rec = rec or {}
    s = _sol(rec)
    try:
        acs = pl.parsear_acs(rec.get("txt_acs", "")) if rec.get("txt_acs") else {}
    except Exception:
        acs = {}
    op = rec.get("operacion") or {}
    e = op.get("entrada") or {}
    rr = re.sub(r"\D", "", str(rec.get("rr") or s.get("rr") or acs.get("rr") or "").split(".")[0])
    serial = rec.get("serial") or e.get("sn") or acs.get("serial") or ""
    ip = rec.get("ip_ont") or e.get("ont_ip") or acs.get("ip") or ""
    olt = rec.get("capa2") or op.get("capa2_nombre") or ""
    return "\n".join([
        "CTA-RR/%s/CONFIGURACIÓN MODO BRIDGE" % rr,
        "",
        "Cuenta RR: %s" % rr,
        "OT: %s" % (s.get("ot") or ""),
        "ProductId: %s" % (s.get("id_servicio_onnet") or ""),
        "Serial number : %s" % serial,
        "Product class:  %s" % (acs.get("product_class") or ""),
        "OLT: %s" % olt,
        "IP: %s" % ip,
    ])


def datos_de_solicitud(rec, datos_plantilla, numero, quien):
    """Lo que se guarda de la solicitud abierta al registrar su TCO/INCLA."""
    from . import plantilla as pl
    try:
        sol = pl.parsear_solicitud(rec.get("txt_sol", "")) if rec.get("txt_sol") else {}
    except Exception:
        sol = {}
    e = (rec.get("operacion") or {}).get("entrada") or {}
    rr = rec.get("rr") or sol.get("rr", "")
    desc = e.get("descripcion") or pl.descripcion_cliente(rec.get("cliente") or sol.get("cliente", ""), rr)
    d = datos_plantilla
    try:
        direc = pl.construir_direccionamiento(d) if d.ip else ""
    except Exception:
        direc = ""
    return {"numero": numero, "red": rec.get("red", "") or red_neutra(rec), "solicitud": rec.get("id") or rec.get("key", ""), "rr": rr,
            "cliente": rec.get("cliente") or sol.get("cliente", ""), "ont": pl.con_bridge(desc),
            "serial": rec.get("serial") or sol.get("serial_ont", ""), "mac": rec.get("mac") or sol.get("mac_ont", ""),
            "ip": d.ip, "ip_bridge": d.ip_bridge, "mascara_bridge": d.mascara_bridge,
            "gateway_bridge": d.gateway_bridge, "direccionamiento": direc, "creado_por": quien}
