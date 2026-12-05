"""Experimental, isolated live-CD boot probe; no guest disk or networking."""
from pathlib import Path
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import emulator_environment, qemu_command

ROOT = Path(__file__).resolve().parent.parent




class Probe(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Essai QEMU — Android en mode live')
        self.geometry('670x290')
        self.proc = None
        self.log = None
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.qemu = tk.StringVar(value=str(ROOT / 'qemu' / 'qemu-system-x86_64.exe'))
        self.iso = tk.StringVar()
        self.status = tk.StringVar(value='Choisissez QEMU et une image Android ISO pour PC.')
        outer = ttk.Frame(self, padding=12); outer.pack(fill='both', expand=True)
        ttk.Label(outer, text='Essai expérimental : sans hyperviseur, sans disque ni réseau.', wraplength=640).pack(anchor='w')
        for label, variable, types in [('QEMU', self.qemu, [('Exécutable QEMU', '*.exe')]), ('Image Android', self.iso, [('Image ISO', '*.iso')])]:
            row = ttk.Frame(outer); row.pack(fill='x', pady=6)
            ttk.Label(row, text=label, width=14).pack(side='left')
            ttk.Entry(row, textvariable=variable).pack(side='left', fill='x', expand=True)
            ttk.Button(row, text='Parcourir…', command=lambda v=variable, t=types: self.select(v, t)).pack(side='left', padx=4)
        ttk.Label(outer, text='Dans le menu de l’ISO, choisissez Live CD / Run without installation. Les données ne sont pas conservées.', wraplength=640).pack(anchor='w', pady=8)
        ttk.Button(outer, text='Démarrer l’essai', command=self.start).pack(anchor='w')
        ttk.Label(outer, textvariable=self.status, wraplength=640).pack(anchor='w', pady=8)

    def select(self, variable, types):
        path = filedialog.askopenfilename(filetypes=types)
        if path: variable.set(path)

    def start(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showinfo('En cours', 'Fermez la fenêtre QEMU avant de relancer.'); return
        try:
            cmd = qemu_command(self.qemu.get(), self.iso.get())
            env = emulator_environment(ROOT)
            log_path = ROOT / '.runtime' / 'qemu-test.log'
            self.log = log_path.open('wb')
            self.log.write(('Commande : ' + subprocess.list2cmdline(cmd) + '\r\n').encode('utf-8'))
            self.log.flush()
            self.proc = subprocess.Popen(cmd, env=env, cwd=ROOT, stdout=self.log, stderr=subprocess.STDOUT)
        except (OSError, ValueError) as exc:
            self.close_log()
            messagebox.showerror('Impossible de démarrer', str(exc)); return
        self.status.set('QEMU est lancé. Le démarrage peut être très lent. Journal : .runtime/qemu-test.log')
        self.after(1000, self.watch)

    def close_log(self):
        if self.log:
            self.log.close()
            self.log = None

    def watch(self):
        if self.proc is None: return
        code = self.proc.poll()
        if code is None:
            self.after(1000, self.watch)
        else:
            self.close_log()
            self.proc = None
            self.status.set(f'QEMU est arrêté (code {code}). Journal : .runtime/qemu-test.log')

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        self.close_log()
        self.destroy()


if __name__ == '__main__':
    Probe().mainloop()
