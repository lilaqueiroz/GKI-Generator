# -*- coding: utf-8 -*-
"""GKI Generator - desktop app for ArcGIS Pro (Tkinter; interface in Portuguese).

Open it with "Abrir_ICG_Calculator.bat" (uses the ArcGIS Pro Python).
Workflow:
  1. Choose a configuration file (configs/*.json) or create a new year from the previous one.
  2. Click "Gerar / atualizar ICG" (generate / update GKI).
  3. (Optional) "Validar" compares with reference rasters; "Relatorio" writes workbook, text and maps.
THE BASELINE YEAR IS ALWAYS 2024: rescale thresholds are read from configs/icg_2024_baseline.json.
"""
import os
import sys
import json
import copy
import queue
import threading
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

AQUI = os.path.dirname(os.path.abspath(__file__))          # arcgis/
RAIZ = os.path.dirname(AQUI)                               # repository root
sys.path.insert(0, os.path.join(RAIZ, "common"))
sys.path.insert(0, AQUI)
CONFIGS = os.path.join(RAIZ, "configs")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ICG Calculator – SGB (ano base 2024)")
        self.geometry("980x640")
        self.q = queue.Queue()
        self.cfg_path = tk.StringVar()
        self.ref_dir = tk.StringVar()
        self.idx = {i: tk.BooleanVar(value=True) for i in ["IGE", "IIG", "IGF", "IGQ", "IRM"]}
        self._ui()
        self.after(200, self._poll)
        cfgs = sorted(f for f in os.listdir(CONFIGS) if f.endswith(".json"))
        if cfgs:
            self.cfg_path.set(os.path.join(CONFIGS, cfgs[-1]))
            self._mostrar()

    def _ui(self):
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Índice do Conhecimento Geocientífico – geração e atualização anual",
                  font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(f, text="ICG = 2·IGE + 0,5·IIG + IGF + IGQ + IRM   |   limiares fixos do ano base 2024, teto = 10, sem regressão"
                  ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 8))
        ttk.Label(f, text="Configuração do ano:").grid(row=2, column=0, sticky="w")
        ttk.Entry(f, textvariable=self.cfg_path, width=95).grid(row=2, column=1, columnspan=2, sticky="we")
        ttk.Button(f, text="Abrir…", command=self._abrir).grid(row=2, column=3, sticky="we")
        b = ttk.Frame(f)
        b.grid(row=3, column=0, columnspan=4, sticky="w", pady=6)
        ttk.Button(b, text="⇪ Atualizar a partir de ZIP…", command=self._zip).pack(side="left", padx=2)
        ttk.Button(b, text="Novo ano a partir desta config…", command=self._novo_ano).pack(side="left", padx=2)
        ttk.Button(b, text="Editar config (bloco de notas)", command=lambda: os.startfile(self.cfg_path.get())).pack(side="left", padx=2)
        for i, v in self.idx.items():
            ttk.Checkbutton(b, text=i, variable=v).pack(side="left", padx=4)
        a = ttk.Frame(f)
        a.grid(row=4, column=0, columnspan=4, sticky="w", pady=4)
        ttk.Button(a, text="▶ Gerar / atualizar ICG", command=self._rodar).pack(side="left", padx=2)
        ttk.Label(a, text="  Pasta de referência p/ validação:").pack(side="left")
        ttk.Entry(a, textvariable=self.ref_dir, width=40).pack(side="left")
        ttk.Button(a, text="…", width=3, command=lambda: self.ref_dir.set(filedialog.askdirectory() or self.ref_dir.get())).pack(side="left")
        ttk.Button(a, text="Validar", command=self._validar).pack(side="left", padx=2)
        ttk.Button(a, text="Relatório…", command=self._relatorio).pack(side="left", padx=2)
        ttk.Button(a, text="Abrir pasta de saída", command=self._abrir_saida).pack(side="left", padx=2)
        self.info = tk.Text(f, height=7, wrap="word", bg="#f4f4f4")
        self.info.grid(row=5, column=0, columnspan=4, sticky="nsew", pady=4)
        self.log = tk.Text(f, height=18, wrap="none", bg="#111", fg="#ddd", font=("Consolas", 9))
        self.log.grid(row=6, column=0, columnspan=4, sticky="nsew")
        self.prog = ttk.Progressbar(f, mode="indeterminate")
        self.prog.grid(row=7, column=0, columnspan=4, sticky="we", pady=4)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(6, weight=1)

    def _abrir(self):
        p = filedialog.askopenfilename(initialdir=CONFIGS, filetypes=[("Config JSON", "*.json")])
        if p:
            self.cfg_path.set(p)
            self._mostrar()

    def _mostrar(self):
        try:
            c = json.load(open(self.cfg_path.get(), encoding="utf-8"))
            self.info.delete("1.0", "end")
            self.info.insert("end", f"Ano {c['ano']}  |  saída: {c['saida']}\n{c.get('_descricao', '')}\n"
                                    f"Não regressão: {c.get('nao_regressao')}  |  reaproveitar: {list((c.get('reaproveitar') or {}).keys())}\n"
                                    f"Reescala ICG: {c['ICG']['reescala']}  |  IGE: {c['IGE']['reescala']}")
        except Exception as e:
            self.info.delete("1.0", "end")
            self.info.insert("end", f"Erro lendo config: {e}")

    def _novo_ano(self):
        """Cria a config do ano N+1 copiando a do ano N: saida nova, 'anterior' = saida do ano N."""
        src = self.cfg_path.get()
        c = json.load(open(src, encoding="utf-8"))
        novo = copy.deepcopy(c)
        ano = int(c["ano"]) + 1
        suf_ant = c.get("sufixo", str(c["ano"])[-2:])
        novo["ano"] = ano
        novo["sufixo"] = str(ano)[-2:]
        novo["saida"] = c["saida"].replace(str(c["ano"]), str(ano))
        novo["nao_regressao"] = True
        novo["anterior"] = {i: f"{c['saida']}/{i.lower()}_{suf_ant}_resc.tif" for i in ["IGE", "IIG", "IGF", "IGQ", "IRM", "ICG"]}
        base = json.load(open(os.path.join(CONFIGS, "icg_2024_baseline.json"), encoding="utf-8"))
        for k in ["IGE", "IIG", "IRM", "IGQ"]:
            novo[k]["reescala"] = base[k]["reescala"]
        novo["IGF"]["reescala"] = base["IGF"]["reescala"]
        novo["ICG"]["reescala"] = base["ICG"]["reescala"]
        novo["_descricao"] = (f"ICG {ano} - criado a partir de {os.path.basename(src)}. ADICIONE os arquivos novos de {ano} "
                              f"em cada indice (listas 'fontes', 'pontos' ou 'pontos_novos'). Limiares fixos do ano base 2024.")
        novo["_PENDENTE"] = f"Inclua aqui os dados novos de {ano} antes de rodar."
        dst = os.path.join(CONFIGS, f"icg_{ano}.json")
        if os.path.exists(dst) and not messagebox.askyesno("Sobrescrever?", f"{dst} já existe. Sobrescrever?"):
            return
        json.dump(novo, open(dst, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        self.cfg_path.set(dst)
        self._mostrar()
        messagebox.showinfo("Novo ano", f"Criado {dst}.\nEdite-o para incluir os dados novos de {ano} e rode.")
        os.startfile(dst)

    def _thread(self, fn):
        def run():
            try:
                fn()
                self.q.put("__OK__")
            except Exception:
                self.q.put(traceback.format_exc())
                self.q.put("__ERRO__")
        self.prog.start(12)
        threading.Thread(target=run, daemon=True).start()

    def _zip(self):
        """ZIP com subpastas por ano (2026/, 2027/...) -> calcula todos os anos e o relatorio comparativo.
        2024 e 2025 sao fixos; dominio sem dado = igual ao ano anterior."""
        z = filedialog.askopenfilename(title="ZIP com os dados anuais (subpastas 2026/, 2027/ …)",
                                       filetypes=[("ZIP", "*.zip")])
        if not z:
            return
        padrao = os.path.join(os.path.dirname(z), "ICG_atualizacao")
        s = filedialog.askdirectory(title=f"Pasta de resultados (Cancelar = {padrao})") or padrao
        if not messagebox.askyesno("Atualizar a partir de ZIP",
                                   f"ZIP: {z}\nResultados: {s}\n\nOs anos 2024 e 2025 são fixos e não serão alterados.\n"
                                   "O processamento pode levar de 20 a 40 min por ano. Continuar?"):
            return
        import atualizar_zip

        class Fila:
            def __init__(self, q):
                self.q, self.buf = q, ""

            def write(self, t):
                self.buf += t
                while "\n" in self.buf:
                    l, self.buf = self.buf.split("\n", 1)
                    self.q.put(l)

            def flush(self):
                pass

        def go():
            import contextlib
            with contextlib.redirect_stdout(Fila(self.q)):
                out = atualizar_zip.atualizar(z, s, callback=self.q.put)
            os.startfile(out)
        self._thread(go)

    def _rodar(self):
        import icg_core
        inds = [i for i, v in self.idx.items() if v.get()]
        cfg = self.cfg_path.get()
        self._thread(lambda: icg_core.executar(cfg, inds if len(inds) < 5 else None, callback=self.q.put))

    def _validar(self):
        import icg_core, validar
        c = icg_core.carregar_config(self.cfg_path.get())
        ref = self.ref_dir.get()
        if not ref:
            messagebox.showwarning("Validação", "Escolha a pasta com os rasters de referência.")
            return
        suf = c.get("sufixo", str(c["ano"])[-2:])

        def go():
            import io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                validar.main(c["saida"], ref, suf, suf, os.path.join(c["saida"], f"validacao_{suf}.csv"))
            for l in buf.getvalue().splitlines():
                self.q.put(l)
        self._thread(go)

    def _relatorio(self):
        p = filedialog.askopenfilename(initialdir=CONFIGS, title="Config do relatório (relatorio_*.json)",
                                       filetypes=[("JSON", "relatorio*.json"), ("JSON", "*.json")])
        if not p:
            return
        import relatorio

        def go():
            import io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                relatorio.main(p)
            for l in buf.getvalue().splitlines():
                self.q.put(l)
        self._thread(go)

    def _abrir_saida(self):
        try:
            import icg_core
            os.startfile(icg_core.carregar_config(self.cfg_path.get())["saida"])
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def _poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m == "__OK__":
                    self.prog.stop()
                    self.log.insert("end", "✔ Concluído.\n")
                elif m == "__ERRO__":
                    self.prog.stop()
                    messagebox.showerror("Erro", "Falha no processamento – veja o log.")
                else:
                    self.log.insert("end", str(m) + "\n")
                self.log.see("end")
        except queue.Empty:
            pass
        self.after(200, self._poll)


if __name__ == "__main__":
    App().mainloop()
