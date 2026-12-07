# -*- coding: utf-8 -*-
"""Pestana 'Bridges': TCO (ONNET) e INCLA (ATP) pendientes de todo el equipo (bridges.py).

Para terminar el bridge sin volver a buscar: serial, MAC, nombre de la ONT con BRIDGE, IP bridge y el
direccionamiento final, cada uno con «Copiar». Se filtra por texto, estado y red; se marca resuelto (queda quien y
cuando) o se vuelve a dejar pendiente."""
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from . import bridges
from . import panel as P

ESTADOS = ("Pendientes", "Resueltos", "Todos")
REDES = ("Todas", "ATP", "ONNET")
URL = {"TCO": "https://oncoprod.service-now.com/customer", "INCLA": "https://atpsitesfiber.atlassian.net/"}


class PanelBridges(tk.Frame):
    COLS = ("Caso", "Red", "Solicitud", "Cuenta RR", "IP bridge", "Creó", "Creado", "Días", "Estado")

    def __init__(self, padre, servicio):
        super().__init__(padre, bg=P.C["bg"])
        self.sv = servicio
        tk.Label(self, text="Bridges pendientes (TCO / INCLA)", bg=P.C["bg"], fg=P.C["txt"],
                 font=(P.SERIF, 17, "bold")).pack(anchor="w")
        P._ayuda(self, "Cuentas de red neutra con bridge que se cerraron Exitosas pero tienen el caso abierto: TCO "
                 "(ONNET, ServiceNow) o INCLA (ATP, JIRA). Se registran solas al escribir el número en el botón «Bridge» de "
                 "la plantilla. Lo ve todo el equipo. Seleccione uno para ver los datos de la ONT y el direccionamiento.")
        f = P.ad.Flujo(self, P.C["bg"], hueco=6)
        f.pack(fill="x")
        self.q = P._entry(f, width=26)
        self.q.pack(side="left", ipady=4)
        self.q.bind("<Return>", lambda e: self.refrescar())
        self.cb_estado = ttk.Combobox(f, values=ESTADOS, state="readonly", width=12, style="HZ.TCombobox")
        self.cb_estado.set(ESTADOS[0])
        self.cb_estado.pack(side="left")
        self.cb_red = ttk.Combobox(f, values=REDES, state="readonly", width=8, style="HZ.TCombobox")
        self.cb_red.set(REDES[0])
        self.cb_red.pack(side="left")
        for cb in (self.cb_estado, self.cb_red):
            cb.bind("<<ComboboxSelected>>", lambda e: self.refrescar())
        P.BOTON(f, "Buscar", self.refrescar, True, 9).pack(side="left")
        m, self.t = P._tabla(self, self.COLS, (130, 70, 90, 110, 120, 150, 120, 50, 90), alto=8)
        m.pack(fill="both", expand=True, pady=8)
        self.t.tag_configure("pendiente", foreground=P.C["warn"])
        self.t.tag_configure("viejo", foreground=P.C["err"])
        self.t.tag_configure("resuelto", foreground=P.C["mut"])
        self.t.bind("<<TreeviewSelect>>", lambda e: self._detalle())
        # detalle
        card = tk.Frame(self, bg=P.C["card"], highlightbackground=P.C["line"], highlightcolor=P.C["line"],
                        highlightthickness=1)
        card.pack(fill="x")
        self.lbl_caso = tk.Label(card, text="Seleccione un caso", bg=P.C["card"], fg=P.C["mut"],
                                 font=(P.FONT, 10, "bold"), anchor="w")
        self.lbl_caso.pack(fill="x", padx=16, pady=(10, 4))
        rejilla = tk.Frame(card, bg=P.C["card"])
        rejilla.pack(fill="x", padx=16)
        rejilla.columnconfigure(1, weight=1)
        self.campos = {}
        for i, (clave, titulo) in enumerate((("serial", "Serial"), ("mac", "MAC"), ("ont", "ONT (con BRIDGE)"),
                                             ("ip_bridge", "IP bridge"))):
            tk.Label(rejilla, text=titulo, bg=P.C["card"], fg=P.C["mut"], font=(P.FONT, 9),
                     anchor="w").grid(row=i, column=0, sticky="w", padx=(0, 10), pady=2)
            e = tk.Entry(rejilla, bg=P.C["card2"], fg=P.C["txt"], relief="flat", font=("Consolas", 10),
                         readonlybackground=P.C["card2"], state="readonly")
            e.grid(row=i, column=1, sticky="ew", pady=2, ipady=3)
            b = P.BOTON(rejilla, "Copiar", lambda c=clave: self._copiar(c), True, 7)
            b.grid(row=i, column=2, padx=(6, 0), pady=2)
            self.campos[clave] = e
        tk.Label(card, text="Direccionamiento final", bg=P.C["card"], fg=P.C["mut"], font=(P.FONT, 9),
                 anchor="w").pack(fill="x", padx=16, pady=(8, 2))
        self.txt = tk.Text(card, height=7, bg=P.C["card2"], fg=P.C["txt"], relief="flat", font=("Consolas", 10),
                           wrap="none")
        self.txt.pack(fill="x", padx=16)
        self.txt.config(state="disabled")
        bar = P.ad.Flujo(card, P.C["card"], hueco=6)
        bar.pack(fill="x", padx=16, pady=10)
        P.BOTON(bar, "Copiar direccionamiento", lambda: self._copiar("direccionamiento"), True, 22).pack(side="left")
        P.BOTON(bar, "✓ Marcar resuelto", lambda: self._estado(True), True, 16).pack(side="left")
        P.BOTON(bar, "Volver a pendiente", lambda: self._estado(False), False, 17).pack(side="left")
        P.BOTON(bar, "Abrir ServiceNow / JIRA", self._abrir, False, 22).pack(side="left")
        self.lbl = tk.Label(self, text="", bg=P.C["bg"], fg=P.C["mut"], font=(P.FONT, 9), anchor="w", justify="left")
        self.lbl.pack(fill="x", pady=(6, 0))
        P.ad.envolver(self.lbl)
        self.regs = {}
        self._tarea = None
        self.refrescar()

    def _carpeta(self):
        return (self.sv.ajustes.get("carpeta_equipo") or "").strip()

    def filtros(self):
        e = {"Pendientes": bridges.PENDIENTE, "Resueltos": bridges.RESUELTO}.get(self.cb_estado.get(), "")
        r = "" if self.cb_red.get() == "Todas" else self.cb_red.get()
        return e, self.q.get().strip(), r

    def refrescar(self):
        if not self.winfo_exists():
            return
        if self._tarea:
            try:
                self.after_cancel(self._tarea)
            except Exception:
                pass
        carpeta = self._carpeta()
        sel = self.t.selection()
        for i in self.t.get_children():
            self.t.delete(i)
        self.regs = {}
        if not carpeta:
            self.lbl.config(text="Configure la carpeta del equipo en Ajustes para ver los casos bridge.",
                            fg=P.C["warn"])
        else:
            estado, texto, red = self.filtros()
            regs = bridges.listar(carpeta, estado, texto, red)
            pend = 0
            for r in regs:
                dias = bridges.dias(r)
                if r.get("estado") == bridges.RESUELTO:
                    tag = "resuelto"
                else:
                    pend += 1
                    tag = "viejo" if dias >= 2 else "pendiente"
                iid = r["_archivo"]
                self.regs[iid] = r
                self.t.insert("", "end", iid=iid, tags=(tag,), values=(
                    "%s %s" % (r.get("tipo"), r.get("numero")), r.get("red"), r.get("solicitud") or "—",
                    r.get("rr") or "—", r.get("ip_bridge") or "—", r.get("creado_por") or "—",
                    bridges.fecha_corta(r.get("creado_en")), dias, r.get("estado")))
            if sel and self.t.exists(sel[0]):
                self.t.selection_set(sel[0])
            self.lbl.config(text="%d caso(s) · %d pendiente(s) · en rojo: 2 días o más pendiente · se actualiza "
                                 "cada 30 s" % (len(regs), pend), fg=P.C["mut"])
        self._detalle()
        self._tarea = self.after(30000, self.refrescar)

    def _actual(self):
        sel = self.t.selection()
        return self.regs.get(sel[0]) if sel else None

    def _poner(self, e, valor):
        e.config(state="normal")
        e.delete(0, "end")
        e.insert(0, valor or "")
        e.config(state="readonly")

    def _detalle(self):
        r = self._actual() or {}
        if r:
            txt = "%s %s · red %s · solicitud %s · cuenta %s · creó %s" % (
                r.get("tipo"), r.get("numero"), r.get("red"), r.get("solicitud") or "—", r.get("rr") or "—",
                r.get("creado_por") or "—")
            if r.get("estado") == bridges.RESUELTO:
                txt += " · resuelto por %s el %s" % (r.get("resuelto_por") or "—",
                                                     bridges.fecha_corta(r.get("resuelto_en")))
            self.lbl_caso.config(text=txt, fg=P.C["txt"])
        else:
            self.lbl_caso.config(text="Seleccione un caso", fg=P.C["mut"])
        for k, e in self.campos.items():
            self._poner(e, r.get(k, ""))
        self.txt.config(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", r.get("direccionamiento") or ("(sin direccionamiento guardado)" if r else ""))
        self.txt.config(state="disabled")

    def _copiar(self, clave):
        r = self._actual()
        if not r or not r.get(clave):
            self.lbl.config(text="Nada que copiar.", fg=P.C["warn"])
            return
        self.clipboard_clear()
        self.clipboard_append(r[clave])
        self.update()
        self.lbl.config(text="Copiado: %s" % r[clave].splitlines()[0], fg=P.C["ok"])

    def _estado(self, resuelto):
        r = self._actual()
        if not r:
            return
        if resuelto and not messagebox.askyesno(
                "Marcar resuelto", "¿El bridge del %s %s (solicitud %s) ya quedó configurado?" % (
                    r.get("tipo"), r.get("numero"), r.get("solicitud") or "—"), parent=self.winfo_toplevel()):
            return
        quien = (self.sv.ajustes.get("pem_nombre") or "").strip() or "—"
        try:
            bridges.cambiar_estado(self._carpeta(), r["_archivo"], resuelto, quien)
        except (ValueError, OSError) as e:
            messagebox.showerror("Bridges", str(e), parent=self.winfo_toplevel())
            return
        self.refrescar()

    def _abrir(self):
        r = self._actual()
        webbrowser.open(URL.get((r or {}).get("tipo"), URL["INCLA"]))
