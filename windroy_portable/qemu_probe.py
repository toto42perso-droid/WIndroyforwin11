"""Experimental QEMU launcher: local virtual disk, no networking or hypervisor."""
from pathlib import Path
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import (available_memory_mb, create_qemu_disk, diagnose_qemu_disk,
                  emulator_environment, memory_shortfall, qemu_command, serial_log_note)

ROOT = Path(__file__).resolve().parent.parent




class Probe(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Essai QEMU — Android portable')
        self.geometry('760x680')
        self.proc = None
        self.log = None
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.qemu = tk.StringVar(value=str(ROOT / 'qemu' / 'qemu-system-x86_64.exe'))
        self.iso = tk.StringVar()
        self.boot = tk.StringVar(value='live')
        self.allow_reboot = tk.BooleanVar(value=False)
        self.serial_debug = tk.BooleanVar(value=False)
        self.memory = tk.StringVar(value='2048')
        self.cores = tk.StringVar(value='2')
        self.disk = ROOT / 'donnees-qemu' / 'android.qcow2'
        self.status = tk.StringVar(value='Choisissez QEMU et une image Android ISO pour PC.')
        outer = ttk.Frame(self, padding=12); outer.pack(fill='both', expand=True)
        ttk.Label(outer, text='Essai expérimental : sans hyperviseur ni réseau. Le disque virtuel est un fichier du projet.', wraplength=690).pack(anchor='w')
        for label, variable, types in [('QEMU', self.qemu, [('Exécutable QEMU', '*.exe')]), ('Image Android', self.iso, [('Image ISO', '*.iso')])]:
            row = ttk.Frame(outer); row.pack(fill='x', pady=6)
            ttk.Label(row, text=label, width=14).pack(side='left')
            ttk.Entry(row, textvariable=variable).pack(side='left', fill='x', expand=True)
            ttk.Button(row, text='Parcourir…', command=lambda v=variable, t=types: self.select(v, t)).pack(side='left', padx=4)
        ttk.Label(outer, text='Disque : donnees-qemu/android.qcow2 (16 Go maximum, fichier évolutif)', wraplength=690).pack(anchor='w', pady=4)
        ttk.Button(outer, text='1. Créer le disque virtuel', command=self.make_disk).pack(anchor='w')
        ttk.Button(outer, text='Diagnostiquer le disque en lecture seule', command=self.diagnose_disk).pack(anchor='w')
        for label, value in [('Live : pas de disque', 'live'), ('Installation depuis l’ISO sur le disque virtuel', 'install'), ('Démarrer le disque virtuel installé', 'disk')]:
            ttk.Radiobutton(outer, text=label, variable=self.boot, value=value).pack(anchor='w')
        resources = ttk.Frame(outer); resources.pack(anchor='w', pady=3)
        ttk.Label(resources, text='Mémoire invitée (Mio) :').pack(side='left')
        ttk.Combobox(resources, textvariable=self.memory, values=('1024', '1536', '2048', '3072'), state='readonly', width=6).pack(side='left', padx=5)
        ttk.Label(resources, text='Cœurs émulés :').pack(side='left')
        ttk.Combobox(resources, textvariable=self.cores, values=('1', '2', '4'), state='readonly', width=4).pack(side='left', padx=5)
        ttk.Checkbutton(outer, text='Autoriser le redémarrage automatique (test)', variable=self.allow_reboot).pack(anchor='w')
        ttk.Checkbutton(outer, text='Enregistrer la sortie série pour diagnostic (expérimental)', variable=self.serial_debug).pack(anchor='w')
        ttk.Button(outer, text='2. Démarrer QEMU', command=self.start).pack(anchor='w', pady=3)
        ttk.Label(outer, textvariable=self.status, wraplength=700).pack(anchor='w', pady=8)
        actions = ttk.LabelFrame(outer, text='Pendant l’essai QEMU', padding=6)
        actions.pack(fill='x', pady=2)
        ttk.Button(actions, text='Arrêter QEMU', command=self.stop).pack(side='left')
        ttk.Button(actions, text='Ouvrir le journal QEMU', command=self.open_log).pack(side='left', padx=6)
        ttk.Button(actions, text='Ouvrir le dossier des données', command=self.open_data).pack(side='left')

    def select(self, variable, types):
        path = filedialog.askopenfilename(filetypes=types)
        if path: variable.set(path)

    def make_disk(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showerror('QEMU en cours', 'Fermez QEMU avant de créer un disque.'); return
        if self.disk.exists():
            messagebox.showinfo('Disque déjà présent', 'Le disque existe déjà et ne sera pas écrasé.'); return
        if not messagebox.askyesno('Créer le disque', 'Créer un disque virtuel évolutif de 16 Go maximum dans le dossier du projet ? Aucun disque physique ne sera attaché.'):
            return
        try:
            # Resolve the destination to refuse a data-directory symlink outside the project.
            if not self.disk.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError('Le dossier du disque doit être dans le dossier du projet.')
            exe = Path(self.qemu.get()).resolve()
            if not exe.is_relative_to(ROOT.resolve()):
                raise ValueError('Placez QEMU dans le dossier du projet.')
            create_qemu_disk(exe.parent / 'qemu-img.exe', self.disk, emulator_environment(ROOT))
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror('Création impossible', str(exc)); return
        self.boot.set('install')
        self.status.set('Disque créé. Sélectionnez Installation, puis démarrez QEMU.')

    def diagnose_disk(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showerror('QEMU en cours', 'Fermez QEMU avant le diagnostic.'); return
        try:
            exe = Path(self.qemu.get()).resolve()
            disk = self.disk.resolve()
            runtime = (ROOT / '.runtime').resolve()
            if not all(path.is_relative_to(ROOT.resolve()) for path in (exe, disk, runtime)):
                raise ValueError('QEMU, le disque et .runtime doivent rester dans le projet.')
            env = emulator_environment(ROOT)
            report = diagnose_qemu_disk(exe.parent / 'qemu-img.exe', disk, env, runtime / 'temp')
            report_path = runtime / 'diagnostic-disque.txt'
            report_path.write_text(report, encoding='utf-8')
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            messagebox.showerror('Diagnostic impossible', str(exc)); return
        self.status.set('Diagnostic terminé : .runtime/diagnostic-disque.txt')
        messagebox.showinfo('Diagnostic terminé', 'Envoyez le fichier .runtime/diagnostic-disque.txt. Le disque n’a pas été modifié.')

    def open_log(self):
        path = ROOT / '.runtime' / 'qemu-test.log'
        if not path.exists():
            messagebox.showinfo('Journal absent', 'Aucun journal : démarrez d’abord QEMU.'); return
        self.reveal(path)

    def open_data(self):
        directory = ROOT / 'donnees-qemu'
        directory.mkdir(parents=True, exist_ok=True)
        self.reveal(directory)

    def reveal(self, path):
        import os
        try:
            os.startfile(str(path))
        except (AttributeError, OSError) as exc:
            messagebox.showerror('Ouverture impossible', str(exc))

    def start(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showinfo('En cours', 'Fermez la fenêtre QEMU avant de relancer.'); return
        self.serial_log = None
        try:
            exe = Path(self.qemu.get()).resolve()
            if not exe.is_relative_to(ROOT.resolve()):
                raise ValueError('Placez QEMU dans le dossier du projet.')
            mode = self.boot.get()
            iso = None
            if mode != 'disk':
                if not self.iso.get().strip():
                    raise ValueError('Sélectionnez une image ISO pour ce mode.')
                iso = Path(self.iso.get()).resolve()
                if not iso.is_relative_to(ROOT.resolve()):
                    raise ValueError('Placez l’ISO dans le dossier du projet.')
            if not self.disk.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError('Le disque doit rester dans le dossier du projet.')
            env = emulator_environment(ROOT)
            serial_log = ROOT / '.runtime' / 'qemu-serial.log' if self.serial_debug.get() else None
            self.serial_log = serial_log
            warning = memory_shortfall(int(self.memory.get()), available_memory_mb())
            if warning and not messagebox.askyesno('Mémoire insuffisante', warning + '\n\nContinuer quand même ?'):
                self.status.set('Lancement annulé pour éviter de saturer la mémoire.');
                return
            cmd = qemu_command(exe, iso, self.disk, self.boot.get(),
                               allow_reboot=self.allow_reboot.get(), serial_log=serial_log,
                               memory_mb=int(self.memory.get()), cores=int(self.cores.get()))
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

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.status.set('Arrêt de QEMU demandé…')
        else:
            self.status.set('QEMU n’est pas lancé.')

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
            message = f'QEMU est arrêté (code {code}). Journal : .runtime/qemu-test.log'
            if code == 0:
                message += ('\nCode 0 : QEMU s’est arrêté normalement. Cela ne prouve pas '
                            'qu’Android a démarré ; un invité qui redémarre ou s’arrête '
                            'produit aussi ce code.')
            if self.serial_log is not None:
                note = serial_log_note(self.serial_log)
                message += '\n' + (note or 'Le journal série contient des données : .runtime/qemu-serial.log')
            self.status.set(message)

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
