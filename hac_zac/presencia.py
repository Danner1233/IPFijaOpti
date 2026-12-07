# -*- coding: utf-8 -*-
"""Quien esta en linea en el equipo, sin servidor: cada aplicacion deja su estado en una carpeta compartida
(OneDrive / SharePoint sincronizada en todos los PC) y lee la de los demas.

* ACTIVO   : uso el COMPUTADOR (mouse o teclado, en cualquier programa) en los ultimos 5 minutos, o tiene un
             proceso corriendo.
* AUSENTE  : la aplicacion esta abierta pero el computador lleva 5 minutos sin uso.
* EN PAUSA : el mismo PEM se puso en pausa (razon opcional y tiempo); vuelve solo al cumplirse.
* DESCONECTADO: su archivo no se actualiza hace mas de 3 minutos (aplicacion cerrada, PC apagado o sin red).

Tambien se suman los minutos EN LINEA del dia (para medir tiempo).
Archivo por persona: <carpeta_equipo>/presencia/<Nombre>.json  (sin datos de clientes).
"""
import json
import os
import re
import socket
from datetime import datetime

AUSENTE_S = 5 * 60          # 5 minutos sin usar el computador
DESCONECTADO_S = 3 * 60     # archivo sin actualizar (la app escribe cada 60 s; OneDrive puede tardar)
TICK_MAX_S = 120            # si el PC durmio, no se suman horas de golpe


def _iso(d):
    return d.isoformat(timespec="seconds")


def _dt(s):
    try:
        return datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def carpeta(carpeta_equipo):
    return os.path.join(carpeta_equipo, "presencia")


def archivo(carpeta_equipo, nombre):
    seguro = re.sub(r"[^A-Za-z0-9_\- ]", "_", " ".join(str(nombre).split())).strip() or "sin_nombre"
    return os.path.join(carpeta(carpeta_equipo), seguro + ".json")


def _plano(t):
    import unicodedata
    return " ".join(unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower().split())


def limpiar_copias(carpeta_equipo, nombre):
    """OneDrive crea COPIAS EN CONFLICTO del archivo ('Juan Gutierrez-DESKTOP-XXXX.json', 'Juan Gutierrez (1).json')
    cuando dos PC lo tocan a la vez. Quedan viejas y el PEM salia dos veces (una 'desconectado'). Cada PEM borra
    las suyas al publicar. Devuelve cuantas borro."""
    principal = archivo(carpeta_equipo, nombre)
    base = os.path.splitext(os.path.basename(principal))[0]
    n = 0
    try:
        nombres = os.listdir(carpeta(carpeta_equipo))
    except OSError:
        return 0
    for f in nombres:
        stem, ext = os.path.splitext(f)
        if ext.lower() != ".json" or stem == base or not stem.startswith(base) or stem[len(base):][:1] not in "-_ (":
            continue
        ruta = os.path.join(carpeta(carpeta_equipo), f)
        if _plano(_leer(ruta).get("nombre")) != _plano(nombre):
            continue
        try:
            os.remove(ruta)
            n += 1
        except OSError:
            pass
    return n


def ultimo_uso_pc(ahora=None):
    """Cuando se uso por ultima vez el computador (mouse o teclado en cualquier programa), por GetLastInputInfo
    de Windows. None si no se puede saber (otro sistema)."""
    import ctypes
    from datetime import timedelta
    try:
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        ms = (ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
    except Exception:
        return None
    return (ahora or datetime.now()) - timedelta(milliseconds=ms)


def ultima_actividad(en_app, ahora=None):
    """La mas reciente entre el uso de la app y el uso del computador."""
    pc = ultimo_uso_pc(ahora)
    if en_app and pc:
        return max(en_app, pc)
    return pc or en_app


def estado_propio(ultima_actividad, ocupado, ahora):
    if ocupado or (ultima_actividad and (ahora - ultima_actividad).total_seconds() < AUSENTE_S):
        return "en_linea"
    return "ausente"


def _leer(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------------------------------------- pausa
# El PEM se pone EN PAUSA (almuerzo, reunion...) con razon opcional y un tiempo: no se le reparte ni se autoasigna.
# Al cumplirse el tiempo vuelve solo a recibir. Se guarda en los datos locales (pausa.json) y se publica al equipo.
MOTIVOS_PAUSA = ("Almuerzo", "Pausa activa", "Reunión", "Capacitación", "Asuntos personales")
MINUTOS_PAUSA = (7, 15, 60)


def pausa_vigente(pausa, ahora=None):
    """{'hasta','razon','desde'} si la pausa sigue corriendo, si no None."""
    if not isinstance(pausa, dict):
        return None
    hasta = _dt(pausa.get("hasta"))
    if not hasta or (ahora or datetime.now()) >= hasta:
        return None
    return pausa


def mi_pausa(ahora=None):
    from . import cola
    return pausa_vigente(cola._leer("pausa.json", {}), ahora)


# ---------------------------------------------------------------- «Asignarme ya» (saltar el descanso entre cuentas)
# Tras cerrar una, el reparto deja descansar al PEM (reparto_equipo.RITMO). Es a gusto: si no quiere descansar
# pulsa «⚡ Asignarme ya» y el reparto lo toma de una. Vale hasta que reciba la siguiente (o SIN_DESCANSO_S).
SIN_DESCANSO_S = 300
MARGEN_DESCANSO_S = 20          # SharePoint marca el cierre (Modified) unos segundos despues que la app


def marcar_cierre(ahora=None):
    """La app cerro una solicitud: empieza mi descanso (y se olvida un «Asignarme ya» anterior)."""
    from . import cola
    cola._escribir("ultimo_cierre.json", {"hora": _iso(ahora or datetime.now())})
    cola._escribir("sin_descanso.json", {})


def en_mi_descanso(ritmo=None, ahora=None):
    """True si acabo de cerrar una y aun puedo estar descansando (el mayor de mis tiempos entre cuentas)."""
    from . import cola, reparto_equipo
    ahora = ahora or datetime.now()
    cierre = _dt(cola._leer("ultimo_cierre.json", {}).get("hora"))
    seg = max(dict(reparto_equipo.RITMO, **(reparto_equipo.normalizar_ritmo(ritmo) or {})).values())
    if not cierre or not seg:
        return False
    return 0 <= (ahora - cierre).total_seconds() < seg + MARGEN_DESCANSO_S


def saltar_descanso(ahora=None):
    """El PEM pulso «Asignarme ya»."""
    from . import cola
    cola._escribir("sin_descanso.json", {"desde": _iso(ahora or datetime.now())})


def sin_descanso_vigente(caso="", ahora=None):
    """Hora en que pulso «Asignarme ya» si sigue valiendo (sin solicitud abierta y hace menos de SIN_DESCANSO_S)."""
    from . import cola
    ahora = ahora or datetime.now()
    d = _dt(cola._leer("sin_descanso.json", {}).get("desde"))
    if not d or caso or not 0 <= (ahora - d).total_seconds() < SIN_DESCANSO_S:
        return None
    return d


def poner_pausa(minutos, razon="", ahora=None, carpeta_equipo="", nombre=""):
    from datetime import timedelta
    from . import cola
    ahora = ahora or datetime.now()
    cerrar_pausa_vencida(carpeta_equipo, nombre, ahora)          # una anterior que vencio con la app cerrada
    p = {"desde": _iso(ahora), "hasta": _iso(ahora + timedelta(minutes=int(minutos))),
         "razon": " ".join(str(razon or "").split())[:80]}
    cola._escribir("pausa.json", p)
    return p


def quitar_pausa(carpeta_equipo="", nombre="", ahora=None):
    """El PEM pulso Reanudar: queda en el reporte de pausas (si ya habia vencido, como 'Se cumplio el tiempo')."""
    from . import cola, reportes
    ahora = ahora or datetime.now()
    p = cola._leer("pausa.json", {})
    if p.get("desde"):
        hasta = _dt(p.get("hasta"))
        vencida = hasta and ahora >= hasta
        reportes.registrar_pausa(carpeta_equipo, nombre, p, hasta if vencida else ahora,
                                 reportes.SE_CUMPLIO if vencida else reportes.REANUDO)
    cola._escribir("pausa.json", {})


def cerrar_pausa_vencida(carpeta_equipo, nombre, ahora=None):
    """Si la pausa ya se cumplio, la registra en el reporte y la borra. True si cerro una."""
    from . import cola
    ahora = ahora or datetime.now()
    with cola._bloqueo():                                # dos ventanas en el mismo PC: una sola fila
        p = cola._leer("pausa.json", {})
        if not p.get("desde") or pausa_vigente(p, ahora):
            return False
        quitar_pausa(carpeta_equipo, nombre, ahora)
        return True


def texto_pausa(pausa):
    """'⏸ En pausa: Almuerzo (hasta 13:30)'."""
    h = _dt(pausa.get("hasta"))
    hasta = " (hasta %s)" % h.strftime("%H:%M") if h else ""
    return ETIQUETA["pausa"] + (": " + pausa["razon"] if pausa.get("razon") else "") + hasta


def publicar(carpeta_equipo, nombre, ultima_actividad, ocupado, ahora=None, pausa=None, caso="", extra=None,
             descanso=None, tiempo=None, soporte=None, sin_descanso=None):
    """Escribe mi estado y suma mis minutos en linea de hoy. Devuelve el registro escrito.
    Si hay dos ventanas abiertas en este PC (script y centro de control), se toma la actividad mas reciente y el
    tiempo no se cuenta doble (se suma desde el ultimo 'tick' guardado, no por ventana)."""
    ahora = ahora or datetime.now()
    ruta = archivo(carpeta_equipo, nombre)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    previo = _leer(ruta)
    pc = socket.gethostname()
    hoy = ahora.date().isoformat()
    if previo.get("pc") == pc:
        otra = _dt(previo.get("ultima_actividad"))
        if otra and (not ultima_actividad or otra > ultima_actividad):
            ultima_actividad = otra
    estado = estado_propio(ultima_actividad, ocupado, ahora)
    segundos = float(previo.get("en_linea_hoy_s") or 0) if previo.get("fecha") == hoy else 0.0
    tick = _dt(previo.get("tick"))
    if previo.get("estado") == "en_linea" and tick and tick.date() == ahora.date():
        segundos += min(max(0.0, (ahora - tick).total_seconds()), TICK_MAX_S)
    reg = {"nombre": " ".join(str(nombre).split()), "estado": estado, "pc": pc, "fecha": hoy,
           "ultima_actividad": _iso(ultima_actividad) if ultima_actividad else "",
           "tick": _iso(ahora), "actualizado": _iso(ahora), "en_linea_hoy_s": int(segundos)}
    if caso:
        reg["caso"] = str(caso)                 # solicitud en proceso (para que el equipo vea quien trabaja)
        if isinstance(tiempo, dict) and tiempo.get("desde"):    # desde cuando corre y su limite (alerta al admin)
            reg["tiempo"] = {k: tiempo.get(k, "") for k in ("desde", "limite", "red")}
    if isinstance(soporte, dict) and (soporte.get("rr") or soporte.get("id")):     # retomada como soporte
        reg["soporte"] = {"id": str(soporte.get("id") or ""), "rr": str(soporte.get("rr") or "")}
    pausa = pausa_vigente(pausa, ahora)
    if pausa:
        reg["pausa"] = {"hasta": pausa.get("hasta", ""), "razon": pausa.get("razon", "")}
    if sin_descanso and not caso:                            # pulso «Asignarme ya»: el reparto no lo hace esperar
        reg["sin_descanso"] = sin_descanso if isinstance(sin_descanso, str) else _iso(sin_descanso)
    if isinstance(descanso, dict) and descanso:              # el tiempo entre cuentas que escogio el PEM
        reg["descanso"] = {k: descanso[k] for k in ("pocas", "cuatro", "muchas") if k in descanso}
    if isinstance(extra, dict) and extra.get("desde"):       # horas extra en curso (ver horas_extra.py)
        reg["extra"] = {k: extra.get(k, "") for k in ("tipo", "desde", "hasta", "motivo", "caso")}
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)
    limpiar_copias(carpeta_equipo, nombre)
    return reg


def _sin_descanso(r, estado, ahora):
    """«Asignarme ya» publicado y aun valido (en linea, sin solicitud, reciente); '' si no."""
    d = _dt(r.get("sin_descanso"))
    if estado != "en_linea" or r.get("caso") or not d or not 0 <= (ahora - d).total_seconds() < SIN_DESCANSO_S:
        return ""
    return r.get("sin_descanso")


def equipo(carpeta_equipo, ahora=None):
    """Lista de {'nombre','estado','ultima_actividad','en_linea_hoy_min','actualizado'} ordenada:
    en linea, ausentes, desconectados."""
    ahora = ahora or datetime.now()
    out = []
    try:
        nombres = [n for n in os.listdir(carpeta(carpeta_equipo)) if n.endswith(".json")]
    except OSError:
        return out
    for n in nombres:
        r = _leer(os.path.join(carpeta(carpeta_equipo), n))
        if not r.get("nombre"):
            continue
        act = _dt(r.get("actualizado"))
        estado = r.get("estado") or "ausente"
        pausa = None
        if not act or (ahora - act).total_seconds() > DESCONECTADO_S:
            estado = "desconectado"
        else:
            pausa = pausa_vigente(r.get("pausa"), ahora)
            if pausa:
                estado = "pausa"            # abierta pero en pausa: no se le reparte
        hoy = r.get("fecha") == ahora.date().isoformat()
        extra = r.get("extra") if estado != "desconectado" and isinstance(r.get("extra"), dict) else None
        if extra and extra.get("hasta") and (_dt(extra["hasta"]) or ahora) <= ahora:
            extra = None                        # voluntaria vencida (la app aun no publico el cierre)
        out.append({"nombre": r["nombre"], "estado": estado, "ultima_actividad": r.get("ultima_actividad") or "",
                    "actualizado": r.get("actualizado") or "",
                    "en_linea_hoy_min": int((r.get("en_linea_hoy_s") or 0) / 60) if hoy else 0,
                    "pausa": pausa, "caso": r.get("caso") or "", "extra": extra,
                    "tiempo": r.get("tiempo") if r.get("caso") and isinstance(r.get("tiempo"), dict) else None,
                    "descanso": r.get("descanso") if isinstance(r.get("descanso"), dict) else None,
                    "sin_descanso": _sin_descanso(r, estado, ahora),
                    "soporte": r.get("soporte") if estado != "desconectado" and isinstance(r.get("soporte"), dict)
                    else None})
    # Una fila por persona: si hay copias en conflicto de OneDrive, vale la MAS RECIENTE.
    unico = {}
    for x in out:
        k = _plano(x["nombre"])
        if k not in unico or (x["actualizado"] or "") > (unico[k]["actualizado"] or ""):
            unico[k] = x
    orden = {"en_linea": 0, "pausa": 1, "ausente": 2, "desconectado": 3}
    return sorted(unico.values(), key=lambda x: (orden.get(x["estado"], 3), x["nombre"].lower()))


def demora(fila, ahora=None):
    """Tiempo de la solicitud en proceso: {'minutos','limite','red','excedido','texto'} o None si no hay dato.
    El reloj corre desde la asignacion (lo publica la app del PEM), asi el admin lo ve aunque no le llegue nada."""
    t = (fila or {}).get("tiempo")
    if not (fila or {}).get("caso") or not isinstance(t, dict):
        return None
    ini = _dt(t.get("desde"))
    try:
        lim = int(t.get("limite") or 0)
    except (TypeError, ValueError):
        lim = 0
    if not ini or not lim:
        return None
    m = max(0.0, ((ahora or datetime.now()) - ini).total_seconds() / 60.0)
    exc = m > lim
    return {"minutos": m, "limite": lim, "red": t.get("red") or "", "excedido": exc,
            "texto": "%d/%d min%s" % (int(m), lim, " ⚠" if exc else "")}


def nuevas_demoras(filas, avisadas, ahora=None):
    """Para la alerta del admin: los PEM que superaron el tiempo con su solicitud y aun no se avisaron.
    `avisadas` = set de (nombre, caso) ya alertados (se actualiza). Devuelve [(nombre, caso, demora())]."""
    out = []
    for f in filas or []:
        if f.get("estado") == "desconectado":
            continue
        d = demora(f, ahora)
        if d and d["excedido"] and (f["nombre"], f["caso"]) not in avisadas:
            avisadas.add((f["nombre"], f["caso"]))
            out.append((f["nombre"], f["caso"], d))
    return out


def hace(iso, ahora=None):
    """'hace 3 min' / 'hace 2 h' / '—'."""
    d = _dt(iso)
    if not d:
        return "—"
    s = int(((ahora or datetime.now()) - d).total_seconds())
    if s < 60:
        return "hace un momento"
    if s < 3600:
        return "hace %d min" % (s // 60)
    if s < 86400:
        return "hace %d h" % (s // 3600)
    return d.strftime("%d/%m %H:%M")


ETIQUETA = {"en_linea": "● Activo", "ausente": "◐ Ausente", "desconectado": "○ Desconectado", "pausa": "⏸ En pausa"}


def texto_soporte(soporte):
    s = soporte or {}
    return "↺ Retomando cuenta %s" % (s.get("rr") or s.get("id") or "")


def situacion(estado, caso="", pausa=None, turno=None, extra=None, tiempo=None, soporte=None):
    """Lo que se muestra del PEM en Equipo/Admin: (clave, texto).
    en_proceso / disponible (activo con o sin solicitud), cierre (ultimo minuto del turno: ya no recibe),
    extra (horas extra voluntarias: recibe), fuera_turno, pausa, ausente, desconectado.
    `turno` = turnos.situacion(franja) o None. Si termino su turno con una abierta, la termina (no es hora extra)."""
    if estado == "desconectado":
        return "desconectado", ETIQUETA["desconectado"] + (" · con la %s" % caso if caso else "")
    if estado == "pausa" or pausa:
        return "pausa", texto_pausa(pausa or {})
    if soporte:                                 # retomo una cuenta como soporte: no recibe hasta documentarla
        return "soporte", texto_soporte(soporte) + (" · ausente" if estado == "ausente" else "")
    if estado == "ausente":
        return "ausente", ETIQUETA["ausente"] + (" · con la %s" % caso if caso else "")
    if caso:
        if tiempo:                              # demora(): '⏱ 18/15 min ⚠' junto a la solicitud
            caso = "%s · ⏱ %s" % (caso, tiempo["texto"])
        if extra:
            return "en_proceso", "● En proceso · %s · horas extra" % caso
        if turno in ("antes", "fuera"):
            return "en_proceso", "● En proceso · %s · terminando (turno cumplido)" % caso
        return "en_proceso", "● En proceso · %s" % caso
    if extra and extra.get("tipo") == "Voluntaria":
        h = _dt(extra.get("hasta"))
        return "extra", "⏱ Horas extra" + (" hasta %s" % h.strftime("%H:%M") if h else "") + " (recibe)"
    if turno in ("antes", "fuera"):
        return "fuera_turno", "○ Fuera de turno"
    if turno == "corte":
        return "cierre", "● Disponible · cierre de turno (ya no recibe)"
    return "disponible", "● Disponible"
