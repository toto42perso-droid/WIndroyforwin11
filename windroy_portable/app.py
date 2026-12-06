"""Prototype de lanceur Windows : une fenêtre de contrôle pour un AVD local."""
import os
from pathlib import Path
import socket
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import adb_server, android_ready, describe_exit, emulator_command, emulator_environment, gps_command, run_adb, sdk_executables, sensor_command

ROOT = Path(__file__).resolve().parent.parent


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Contrôles Android portable — prototype')
        self.geometry('600x650')
        self.process = None
        self.log_file = None
        self.log_path = ROOT / ".runtime" / "emulator.log"
        self.port = 5554
        self.env = None
        self.adb_started = False
        self.adb_lock = threading.Lock()
        self.closing = False
        self.ready = False
        self.sdk = tk.StringVar(value=str(ROOT / 'sdk'))
        self.avd = tk.StringVar(value='PortableAndroid')
        self.gpu = tk.StringVar(value='software')
        self.status = tk.StringVar(value='À l’arrêt. Préparez un SDK et un AVD avant le lancement.')
        self.protocol('WM_DELETE_WINDOW', self.close)
        main = ttk.Frame(self, padding=12)
        main.pack(fill='both', expand=True)
        ttk.Label(main, text='Android portable — contrôle', font=('', 15, 'bold')).pack(anchor='w')
        ttk.Label(main, text='Émulation logicielle sans hyperviseur : très lente et non prise en charge par Google.', wraplength=560).pack(anchor='w', pady=5)
        row = ttk.Frame(main); row.pack(fill='x', pady=3)
        ttk.Label(row, text='SDK').pack(side='left')
        ttk.Entry(row, textvariable=self.sdk).pack(side='left', fill='x', expand=True, padx=5)
        ttk.Button(row, text='Parcourir', command=self.choose_sdk).pack(side='left')
        row = ttk.Frame(main); row.pack(fill='x', pady=3)
        ttk.Label(row, text='AVD').pack(side='left')
        ttk.Combobox(row, textvariable=self.avd, values=['PortableAndroid', 'PortableAndroid32']).pack(side='left', fill='x', expand=True, padx=5)
        ttk.Button(row, text='Démarrer', command=self.start).pack(side='left')
        ttk.Button(row, text='Arrêter', command=self.stop).pack(side='left', padx=4)
        graphics = ttk.Frame(main); graphics.pack(fill='x', pady=3)
        ttk.Label(graphics, text='Graphismes :').pack(side='left')
        ttk.Radiobutton(graphics, text='Logiciels', variable=self.gpu, value='software').pack(side='left', padx=5)
        ttk.Radiobutton(graphics, text='Carte du PC (essai)', variable=self.gpu, value='host').pack(side='left', padx=5)
        ttk.Label(main, textvariable=self.status, wraplength=560).pack(anchor='w', pady=8)
        actions = ttk.LabelFrame(main, text='Actions', padding=8); actions.pack(fill='x', pady=4)
        for label, key in [('Accueil', 'KEYCODE_HOME'), ('Retour', 'KEYCODE_BACK'), ('Applications', 'KEYCODE_APP_SWITCH'), ('Marche / veille', 'KEYCODE_POWER'), ('Volume +', 'KEYCODE_VOLUME_UP'), ('Volume −', 'KEYCODE_VOLUME_DOWN')]:
            ttk.Button(actions, text=label, command=lambda k=key: self.send(['shell', 'input', 'keyevent', k])).pack(side='left')
        ttk.Button(main, text='Installer un APK…', command=self.install).pack(anchor='w', pady=5)
        gps = ttk.LabelFrame(main, text='Position GPS simulée', padding=8); gps.pack(fill='x', pady=4)
        self.latitude = tk.StringVar(value='0'); self.longitude = tk.StringVar(value='0')
        for label, var in [('Latitude', self.latitude), ('Longitude', self.longitude)]:
            ttk.Label(gps, text=label).pack(side='left'); ttk.Entry(gps, textvariable=var, width=12).pack(side='left', padx=5)
        ttk.Button(gps, text='Envoyer', command=self.send_gps).pack(side='left')
        sensors = ttk.LabelFrame(main, text='Capteurs simulés (x, y, z)', padding=8); sensors.pack(fill='x', pady=4)
        self.sensor = tk.StringVar(value='acceleration')
        ttk.Combobox(sensors, textvariable=self.sensor, values=['acceleration', 'gyroscope', 'magnetic-field', 'orientation'], state='readonly', width=16).pack(side='left')
        self.axes = [tk.StringVar(value=v) for v in ('0', '0', '0')]
        for axis in self.axes: ttk.Entry(sensors, textvariable=axis, width=8).pack(side='left', padx=3)
        ttk.Button(sensors, text='Envoyer', command=self.send_sensor).pack(side='left')
        ttk.Label(main, text='Les fonctions dépendent de l’image Android et du démarrage complet de l’appareil.', wraplength=560).pack(anchor='w', pady=8)

    def choose_sdk(self):
        path = filedialog.askdirectory();
        if path: self.sdk.set(path)

    def start(self):
        if self.process and self.process.poll() is None:
            messagebox.showinfo('Déjà démarré', 'Un émulateur est déjà supervisé.'); return
        emulator, self.adb = sdk_executables(self.sdk.get())
        if not emulator.is_file() or not self.adb.is_file():
            messagebox.showerror('SDK absent', 'Emulator ou platform-tools/adb introuvable dans le SDK.'); return
        self.closing = False
        try:
            command = emulator_command(emulator, self.avd.get().strip(), self.port, self.gpu.get())
            # The emulator reserves both the console and ADB ports. Never intentionally attach to another instance.
            for port in (self.port, self.port + 1):
                with socket.socket() as s:
                    s.bind(('127.0.0.1', port))
            # Use a separate ADB server, never stop the user's standard ADB server.
            with socket.socket() as s:
                s.bind(('127.0.0.1', 0))
                adb_port = s.getsockname()[1]
            self.env = emulator_environment(ROOT, self.sdk.get(), adb_port)
            adb_server(self.adb, 'start-server', self.env)
            self.adb_started = True
            self.log_file = self.log_path.open('wb')
            self.log_file.write(('Lancement Android : ' + ' '.join(command) + '\r\n').encode('utf-8', errors='replace'))
            self.log_file.flush()
            self.process = subprocess.Popen(command, env=self.env, cwd=ROOT,
                                            stdout=self.log_file, stderr=subprocess.STDOUT)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            self.close_log()
            self.cleanup_adb()
            messagebox.showerror('Démarrage impossible', str(exc)); return
        self.ready = False
        self.status.set('Android démarre : ADB peut être hors ligne plusieurs minutes. Journal : .runtime/emulator.log')
        self.after(1000, self.watch)
        self.after(3000, self.check_ready)

    def watch(self):
        if not self.process: return
        code = self.process.poll()
        if code is not None:
            self.process = None
            self.close_log()
            self.cleanup_adb()
            messagebox.showinfo('Émulateur fermé', f'Le processus Android est terminé.\n{describe_exit(code)}\n\nJournal : {self.log_path}\nLe journal peut contenir des chemins personnels.')
            self.destroy()
        else:
            self.after(1000, self.watch)

    def check_ready(self):
        if self.closing or not self.process or self.process.poll() is not None:
            return
        def work():
            with self.adb_lock:
                if self.closing:
                    return
                try:
                    ready = android_ready(self.adb, self.port, self.env)
                except (OSError, RuntimeError, subprocess.TimeoutExpired):
                    ready = False
            def update():
                if self.closing or not self.process or self.process.poll() is not None:
                    return
                if ready:
                    self.ready = True
                    self.status.set('Android est prêt. Les commandes sont disponibles.')
                else:
                    self.status.set('Android démarre ou ADB est hors ligne. Attendez ; en cas de blocage, fermez Android Studio et réessayez.')
                    self.after(5000, self.check_ready)
            try:
                self.after(0, update)
            except RuntimeError:
                pass
        threading.Thread(target=work, daemon=True).start()

    def send(self, args):
        if not self.process or self.process.poll() is not None:
            messagebox.showerror('Arrêté', 'Démarrez d’abord l’émulateur.'); return
        if not self.ready:
            messagebox.showinfo('Android pas encore prêt', 'Attendez que le panneau indique « Android est prêt ». En émulation logicielle, le démarrage peut prendre plusieurs minutes.'); return
        def work():
            with self.adb_lock:
                if self.closing:
                    return
                try:
                    result = run_adb(self.adb, self.port, args, self.env)
                    text = result or 'Commande envoyée.'
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    text = 'Erreur : ' + str(exc)
            try: self.after(0, lambda: self.status.set(text))
            except RuntimeError: pass
        threading.Thread(target=work, daemon=True).start()

    def send_gps(self):
        try: self.send(gps_command(self.latitude.get(), self.longitude.get()))
        except ValueError as exc: messagebox.showerror('Coordonnées invalides', str(exc))

    def send_sensor(self):
        try: self.send(sensor_command(self.sensor.get(), [x.get() for x in self.axes]))
        except ValueError as exc: messagebox.showerror('Valeurs invalides', str(exc))

    def install(self):
        apk = filedialog.askopenfilename(filetypes=[('Applications Android', '*.apk')])
        if apk: self.send(['install', '-r', apk])

    def stop(self):
        if self.process and self.process.poll() is None:
            # Terminate only our own process; never send kill to a potentially unrelated ADB serial.
            self.process.terminate()
            self.status.set('Arrêt de l’émulateur…')

    def close_log(self):
        if self.log_file is not None:
            self.log_file.close()
            self.log_file = None

    def cleanup_adb(self):
        self.closing = True
        with self.adb_lock:
            if self.adb_started:
                try:
                    adb_server(self.adb, 'kill-server', self.env)
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    messagebox.showwarning('Serveur ADB', 'Arrêt du serveur ADB local impossible : ' + str(exc))
                self.adb_started = False

    def close(self):
        self.closing = True
        if self.process and self.process.poll() is None:
            self.stop()
            try: self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        self.close_log()
        self.cleanup_adb()
        self.destroy()


if __name__ == '__main__':
    App().mainloop()
