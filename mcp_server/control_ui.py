"""Native Windows dashboard and human approval dialog."""

import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
import json
import subprocess
import sys
import os
import consent
import pastas
import control_center as center


def show(data=None, project=None):
    w = tk.Tk()
    w.title("Google Flow MCP • Central de controle")
    w.geometry(
        f"{min(980, w.winfo_screenwidth() - 40)}x{min(730, w.winfo_screenheight() - 95)}"
    )
    w.configure(bg="#eff3f8")
    w.attributes("-topmost", True)
    w.after(1300, lambda: w.attributes("-topmost", False))
    w.bind("<Escape>", lambda _: w.destroy())
    style = ttk.Style(w)
    style.theme_use("clam")
    style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
    style.configure(
        ".", font=("Segoe UI", 10), background="#eff3f8", foreground="#182c47"
    )
    style.configure("TNotebook.Tab", padding=(15, 8))
    style.configure("TButton", padding=(12, 7))
    style.configure(
        "Go.TButton",
        foreground="white",
        background="#006b59",
        font=("Segoe UI", 10, "bold"),
    )
    style.map("Go.TButton", background=[("active", "#005246")])
    style.configure(
        "TProgressbar", background="#008571", troughcolor="#dce3eb", borderwidth=0
    )
    project = data["project"] if data else project or pastas.project()
    today = data["date"] if data else consent.day()
    title = (
        "Autorizar lote"
        if data and data["batch"]
        else "Revisar envio"
        if data
        else "Central de controle"
    )
    tk.Label(
        w,
        text=title + "    /    " + project,
        anchor="w",
        bg="#132842",
        fg="white",
        font=("Segoe UI", 16, "bold"),
        padx=20,
        pady=14,
    ).pack(fill="x")
    footer = ttk.Frame(w)
    footer.pack(side="bottom", fill="x", padx=16, pady=10)
    error = tk.StringVar()
    ttk.Label(footer, textvariable=error, foreground="#9b351c", wraplength=435).pack(
        side="left"
    )
    ttk.Button(footer, text="Cancelar" if data else "Fechar", command=w.destroy).pack(
        side="right"
    )
    book = ttk.Notebook(w)
    book.pack(fill="both", expand=True, padx=16, pady=(12, 0))

    def tab(title):
        t = ttk.Frame(book, padding=12)
        book.add(t, text=title)
        return t

    local = tab("Pedido e limites" if data else "Limites locais")
    remote = tab("Consumo real")

    def note(parent, text):
        ttk.Label(parent, text=text, wraplength=820, justify="left").pack(
            anchor="w", pady=4
        )

    if data:
        note(
            local,
            f"{data['pool']}   •   {data['quantity']} envio(s)   •   {today}   •   Falhas mantêm as reservas",
        )
        box = ScrolledText(
            local,
            height=7,
            wrap="word",
            font=("Consolas", 10),
            relief="flat",
            padx=9,
            pady=6,
        )
        box.insert(
            "1.0",
            json.dumps(data["details"], ensure_ascii=False, indent=2, default=str),
        )
        box.configure(state="disabled")
        box.pack(fill="both", expand=True)
    else:
        note(
            local,
            "Defina limites recorrentes. Dia e mês seguem o relógio local. Zero bloqueia novas reservas. Salvar preserva o uso.",
        )
        line = ttk.Frame(local)
        line.pack(fill="x", pady=7)
        names = [consent.TOTAL, *consent.SERVICES]
        scope = ttk.Combobox(line, values=names, state="readonly", width=21)
        scope.current(0)
        scope.pack(side="left")
        ttk.Label(line, text="   Projeto   ").pack(side="left")
        with consent.closing(consent.connect()) as c:
            known = [
                name[len(consent.PROJECT) :]
                for kind, name in consent.snapshot(c)
                if name.startswith(consent.PROJECT)
            ]
        proj = ttk.Combobox(
            line, values=sorted(set(known + pastas.projects() + [project])), width=26
        )
        proj.set(project)
        proj.pack(side="left")
    panel = ttk.Frame(local)
    panel.pack(fill="x", pady=6)
    panel.columnconfigure(1, weight=1)
    fields = []
    rows = []

    def render(items):
        for x in panel.winfo_children():
            x.destroy()
        fields.clear()
        rows[:] = items
        for j, name in enumerate(["Escopo", "Reservas", "Uso", "Adicionar", "Teto"]):
            ttk.Label(panel, text=name, font=("Segoe UI", 9, "bold")).grid(
                row=0, column=j, sticky="w", padx=5
            )
        for i, row in enumerate(items, 1):
            n, cap = row["used"], row["cap"]
            label = (
                {"dia": "Dia", "mes": "Mês", "ciclo": "Ciclo"}[row["kind"]]
                + " • "
                + row["key"]
            )
            ttk.Label(panel, text=label, wraplength=300).grid(
                row=i, column=0, padx=5, pady=5, sticky="w"
            )
            ttk.Progressbar(
                panel, value=min(100, 100 * n / cap) if cap else 0, length=110
            ).grid(row=i, column=1, sticky="ew", padx=5)
            ttk.Label(panel, text=f"{n} / {cap if cap is not None else '—'}").grid(
                row=i, column=2, padx=8
            )
            ttk.Label(panel, text="+" + str(row["qty"])).grid(row=i, column=3, padx=6)
            field = ttk.Entry(panel, width=10)
            if cap is not None:
                field.insert(0, str(cap))
            field.grid(row=i, column=4, pady=4, padx=4)
            fields.append(field)

    def load():
        nonlocal today
        name = (
            pastas.slug(proj.get())
            if proj.get() != pastas.NO_PROJECT
            else pastas.NO_PROJECT
        )
        if not name:
            error.set("Informe o projeto.")
            return
        today = consent.day()
        proj.set(name)
        keys = {(k, scope.get()): 0 for k in ("dia", "mes")}
        keys["mes", consent.PROJECT + name] = 0
        keys["mes", consent.CREDIT + name] = 0
        with consent.closing(consent.connect()) as c:
            for kind, key in consent.snapshot(c):
                if kind == "ciclo":
                    keys[kind, key] = 0
        render(consent.listing(keys))
        error.set("")

    if data:
        render(data["rows"])
        note(
            local,
            "Preencha todos os tetos. A aprovação também salva os valores editados. A janela expira em 10 minutos.",
        )
        w.after(600000, w.destroy)
    else:
        ttk.Button(line, text="Carregar", command=load).pack(side="left", padx=8)
        scope.bind("<<ComboboxSelected>>", lambda e: load())
        proj.bind("<<ComboboxSelected>>", lambda e: load())
        proj.bind("<Return>", lambda e: load())
        load()
        note(
            local,
            "Selecione o serviço. Para um projeto novo, digite o nome e clique em Carregar. Salve antes de mudar a seleção. Campos vazios ainda não definidos exigirão decisão no primeiro envio.",
        )
        note(
            local,
            "Os limites de projeto somam os serviços em envios. Créditos Flow valem apenas para operações com preço confirmado. Contagens diárias e de projeto começam nesta atualização.",
        )
        note(
            local,
            "Para aprovar um lote, peça ao assistente uma simulação com a lista de comandos. A janela de aprovação mostrará todos os itens de uma vez.",
        )

    def save():
        try:
            values = [int(f.get()) if f.get().strip() else None for f in fields]
            increases = [
                r["key"] + " (" + r["kind"] + ") " + str(r["cap"]) + " → " + str(v)
                for r, v in zip(rows, values)
                if r["cap"] is not None and v is not None and v > r["cap"]
            ]
            if increases and not messagebox.askyesno(
                "Aumentar limites?",
                "Confirmar aumento dos tetos locais?\n\n" + "\n".join(increases),
                parent=w,
                default="no",
            ):
                return
            if data:
                if any(
                    v is None or v > 1000000 or v < r["used"] + r["qty"]
                    for r, v in zip(rows, values)
                ):
                    raise ValueError("Confira todos os tetos e as quantidades.")
                if data["batch"] and not messagebox.askyesno(
                    "Confirmar lote",
                    f"Reservar {data['quantity']} envios para {project}? O custo pode variar. Não há repetição automática.",
                    parent=w,
                ):
                    return
                print(json.dumps(values), flush=True)
                w.destroy()
            else:
                if proj.get() != rows[2]["key"][len(consent.PROJECT) :]:
                    raise ValueError("Clique em Carregar antes de salvar.")
                consent.update(rows, values, today)
                load()
                error.set("Limites salvos. Nenhum envio.")
        except (ValueError, OverflowError) as e:
            error.set(
                str(e) if "invalid literal" not in str(e) else "Use números inteiros."
            )

    ttk.Button(
        footer,
        text=("Autorizar lote" if data["batch"] else "Autorizar este envio")
        if data
        else "Salvar limites",
        style="Go.TButton",
        command=save,
    ).pack(side="right", padx=8)
    stamp = tk.StringVar()
    ttk.Label(remote, textvariable=stamp).pack(anchor="w")
    note(
        remote,
        "Última leitura do Google. Os picos da API não são saldo. Valores desconhecidos não significam gratuidade.",
    )
    if data:
        note(
            remote,
            "Para atualizar sem disputar o Edge, cancele e use a central independente.",
        )
    tree = ttk.Treeview(remote, columns=("name", "value"), show="headings", height=13)
    tree.heading("name", text="Serviço e janela")
    tree.heading("value", text="Leitura")
    tree.column("name", width=300)
    tree.column("value", width=540)
    tree.tag_configure("even", background="#e8f3f2")
    tree.tag_configure("odd", background="white")
    scroll = ttk.Scrollbar(remote, command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)

    def display():
        try:
            when, metrics = json.loads(center.cache_path().read_text(encoding="utf8"))
            tree.delete(*tree.get_children())
            for name, value, _ in metrics:
                tree.insert(
                    "",
                    "end",
                    values=(name, value),
                    tags=("even" if len(tree.get_children()) % 2 == 0 else "odd",),
                )
            stamp.set("Consulta local em " + when)
        except (OSError, ValueError):
            stamp.set("Sem leitura salva. Atualize na central independente.")

    def refresh():
        refresh_btn.configure(state="disabled")
        stamp.set("Consultando serviços em segundo plano…")
        proc = subprocess.Popen(
            [sys.executable, "-B", center.__file__, "--refresh"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        def poll():
            if proc.poll() is None:
                w.after(500, poll)
            else:
                refresh_btn.configure(state="normal")
                if proc.returncode:
                    stamp.set("Falha na atualização. Dados anteriores mantidos.")
                else:
                    display()

        poll()

    if not data:
        refresh_btn = ttk.Button(remote, text="Atualizar pelo Edge", command=refresh)
        refresh_btn.pack(anchor="w", pady=7)
    scroll.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    display()
    w.mainloop()
