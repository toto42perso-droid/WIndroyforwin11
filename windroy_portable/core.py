"""Small, dependency-free supervisor for an Android SDK emulator."""
import math
import os
from pathlib import Path
import subprocess


def sdk_executables(sdk, windows=os.name == 'nt'):
    suffix = '.exe' if windows else ''
    root = Path(sdk)
    return root / 'emulator' / ('emulator' + suffix), root / 'platform-tools' / ('adb' + suffix)


def emulator_environment(home, sdk=None, adb_server_port=None):
    """Redirect supported per-user state into the project for child processes only."""
    root = Path(home).resolve()
    profile = root / '.runtime' / 'profile'
    appdata = profile / 'AppData' / 'Roaming'
    localappdata = profile / 'AppData' / 'Local'
    temp = root / '.runtime' / 'temp'
    android = root / '.android'
    for directory in (profile, appdata, localappdata, temp, android / 'avd'):
        directory.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        'ANDROID_I_WANT_MY_TCG': 'yes',
        'ANDROID_USER_HOME': str(android),
        'ANDROID_AVD_HOME': str(android / 'avd'),
        'HOME': str(profile),
        'USERPROFILE': str(profile),
        'APPDATA': str(appdata),
        'LOCALAPPDATA': str(localappdata),
        'TEMP': str(temp),
        'TMP': str(temp),
    })
    if sdk is not None:
        env['ANDROID_HOME'] = env['ANDROID_SDK_ROOT'] = str(Path(sdk).resolve())
    if adb_server_port is not None:
        env['ANDROID_ADB_SERVER_PORT'] = env['ADB_SERVER_PORT'] = str(adb_server_port)
    return env


def adb_server(adb, action, env):
    if action not in ('start-server', 'kill-server'):
        raise ValueError('Action serveur ADB invalide')
    result = subprocess.run([str(adb), action], env=env, capture_output=True,
                            text=True, timeout=15,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or 'Erreur serveur ADB').strip())


def emulator_command(exe, avd, port, gpu="software"):
    if gpu not in ("software", "host"):
        raise ValueError("Mode graphique invalide")
    if not avd or any(c in avd for c in '\r\n'):
        raise ValueError('Nom AVD invalide')
    if port < 5554 or port > 5584 or port % 2:
        raise ValueError('Le port doit être pair entre 5554 et 5584')
    return [str(exe), '-avd', avd, '-port', str(port), '-accel', 'off', '-gpu', gpu, '-cores', '1', '-no-snapshot', '-verbose', '-show-kernel']


def number(value, low, high):
    n = float(value)
    if not math.isfinite(n) or not low <= n <= high:
        raise ValueError(f'Valeur attendue entre {low} et {high}')
    return format(n, '.9g')


def gps_command(latitude, longitude):
    return ['emu', 'geo', 'fix', number(longitude, -180, 180), number(latitude, -90, 90)]


def sensor_command(sensor, values):
    if sensor not in ('acceleration', 'gyroscope', 'magnetic-field', 'orientation'):
        raise ValueError('Capteur non pris en charge')
    if len(values) != 3:
        raise ValueError('Trois valeurs sont nécessaires')
    return ['emu', 'sensor', 'set', sensor, ':'.join(number(v, -100000, 100000) for v in values)]


def run_adb(adb, port, args, env, timeout=15):
    result = subprocess.run([str(adb), '-s', f'emulator-{port}', *args], env=env,
                            capture_output=True, text=True, timeout=timeout,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode or 'KO:' in result.stdout or 'error:' in result.stdout.lower():
        raise RuntimeError((result.stderr or result.stdout or 'Échec ADB').strip())
    return result.stdout.strip()


def android_ready(adb, port, env):
    """Return True only after the guest reports its boot complete."""
    if run_adb(adb, port, ['get-state'], env, timeout=5) != 'device':
        return False
    return run_adb(adb, port, ['shell', 'getprop', 'sys.boot_completed'], env, timeout=5) == '1'


def describe_exit(code):
    unsigned = code & 0xffffffff
    if unsigned == 0xc0000005:
        return '0xC0000005 : erreur d’accès mémoire dans le processus Android.'
    return f'Code {code} (0x{unsigned:08X}).'


def qemu_command(executable, iso, disk=None, boot='live', allow_reboot=False, serial_log=None, memory_mb=2048, cores=2):
    executable = Path(executable).resolve()
    if not executable.is_file():
        raise ValueError('Sélectionnez un exécutable QEMU existant.')
    if boot not in ('live', 'install', 'disk'):
        raise ValueError('Mode de démarrage invalide.')
    iso_path = None
    if boot != 'disk':
        if iso is None:
            raise ValueError('Sélectionnez un fichier ISO existant.')
        iso_path = Path(iso).resolve()
        if not iso_path.is_file():
            raise ValueError('Sélectionnez un fichier ISO existant.')
        if iso_path.suffix.lower() != '.iso':
            raise ValueError('Le fichier Android doit être une image ISO.')
    # Different QEMU packages put BIOS files in share/ or share/qemu/.
    candidates = (executable.parent / 'share', executable.parent / 'share' / 'qemu')
    firmware = next((path for path in candidates if (path / 'bios-256k.bin').is_file()), None)
    if firmware is None:
        raise ValueError('BIOS QEMU introuvable : recherchez bios-256k.bin dans share ou share/qemu à côté de l’exécutable et décompressez toute son archive.')
    if memory_mb not in (1024, 1536, 2048, 3072) or cores not in (1, 2, 4):
        raise ValueError('Mémoire ou nombre de processeurs invalide.')
    command = [str(executable), '-L', str(firmware), '-machine', 'pc,accel=tcg',
               '-cpu', 'max', '-m', str(memory_mb), '-smp', str(cores)]
    if boot != 'live':
        if disk is None or not Path(disk).is_file() or Path(disk).suffix.lower() != '.qcow2':
            raise ValueError('Le disque virtuel qcow2 est absent.')
        # QEMU -drive uses commas as separators; escape commas in the filename.
        disk_path = str(Path(disk).resolve()).replace(',', ',,')
        command += ['-drive', 'file=' + disk_path + ',format=qcow2,if=ide']
    if boot != 'disk':
        command += ['-cdrom', str(iso_path), '-boot', 'd']
    else:
        command += ['-boot', 'c']
    command += ['-nic', 'none', '-display', 'sdl']
    if serial_log is not None:
        command += ['-serial', 'file:' + str(Path(serial_log).resolve())]
    if not allow_reboot:
        command.append('-no-reboot')
    return command


def create_qemu_disk(qemu_img, destination, env):
    """Create a single new disk; never overwrite an existing path."""
    qemu_img = Path(qemu_img)
    destination = Path(destination)
    if not qemu_img.is_file():
        raise ValueError('qemu-img.exe est introuvable à côté de QEMU.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation guarantees no previously existing disk is erased.
    with destination.open('xb'):
        pass
    try:
        result = subprocess.run([str(qemu_img), 'create', '-f', 'qcow2', str(destination), '16G'],
                                env=env, capture_output=True, text=True, timeout=60,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout or 'qemu-img a échoué').strip())
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
        # Leave the new file in place for inspection; never remove a pre-existing disk.
        raise RuntimeError('Création incomplète. Le fichier créé est conservé : ' + str(destination) + ' — ' + str(exc)) from exc



def available_memory_mb():
    """Return currently available physical memory in MiB on Windows, else None."""
    try:
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                        ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                        ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                        ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return int(status.ullAvailPhys // (1024 * 1024))
    except (AttributeError, OSError, ValueError):
        return None


def memory_shortfall(memory_mb, available_mb, reserve_mb=512):
    """Return a warning when the guest leaves less than the host reserve free."""
    if available_mb is None or memory_mb + reserve_mb <= available_mb:
        return ''
    return (f'Il ne reste qu’environ {available_mb} Mio de mémoire disponible, pour '
            f'{memory_mb} Mio demandés plus la réserve de {reserve_mb} Mio. Fermez des '
            'applications, ou choisissez moins de mémoire : autrement Windows peut '
            'saturer la mémoire et tout devient très lent.')


def serial_log_note(path):
    """Explain an empty serial log without claiming the guest failed."""
    path = Path(path)
    if not path.exists():
        return 'Le journal série n’a pas été créé : Android n’a probablement rien écrit sur ce port.'
    if path.stat().st_size == 0:
        return 'Le journal série est vide : Android n’a probablement rien écrit sur ce port.'
    return ''


def diagnostic_mbr(data, virtual_size):
    """Describe only the MBR table; do not infer filesystem or GRUB health."""
    if len(data) != 512:
        raise ValueError('Lecture du premier secteur incomplète.')
    lines = ['Signature MBR 55aa : ' + ('présente' if data[510:512] == b'\x55\xaa' else 'absente')]
    if data[510:512] != b'\x55\xaa':
        return '\n'.join(lines + ['Table MBR non interprétée.'])
    found = False
    for i in range(4):
        entry = data[446 + i * 16:462 + i * 16]
        kind = entry[4]
        start = int.from_bytes(entry[8:12], 'little')
        size = int.from_bytes(entry[12:16], 'little')
        if not kind and not start and not size:
            continue
        found = True
        marker = 'oui' if entry[0] == 0x80 else ('non' if entry[0] == 0 else f'invalide 0x{entry[0]:02x}')
        bounds = 'hors disque' if (start + size) * 512 > virtual_size else 'dans le disque'
        lines.append(f'Partition MBR {i+1} : type 0x{kind:02x}, active {marker}, début LBA {start}, secteurs {size}, {bounds}.')
        if kind == 0xee:
            lines.append('Partition GPT protectrice détectée : la table GPT n’est pas analysée.')
    if not found:
        lines.append('Aucune entrée de partition MBR trouvée.')
    lines.append('La table MBR seule ne vérifie ni la configuration GRUB ni l’intégrité des fichiers.')
    return '\n'.join(lines)



def diagnostic_ext_superblock(data):
    """Decode a few ext superblock features without mounting or checking integrity."""
    if len(data) != 1024:
        raise ValueError('Lecture du superbloc incomplète.')
    if data[56:58] != b'\x53\xef':
        return 'Signature ext absente : format non identifié (ou superbloc invalide).'
    compat = int.from_bytes(data[92:96], 'little')
    incompat = int.from_bytes(data[96:100], 'little')
    ro_compat = int.from_bytes(data[100:104], 'little')
    features = [('journal', bool(compat & 0x4)), ('extents', bool(incompat & 0x40)),
                ('64bit', bool(incompat & 0x80)), ('metadata_csum', bool(ro_compat & 0x400))]
    names = ', '.join(f'{name}={"oui" if present else "non"}' for name, present in features)
    return (f'Signature ext présente ; options : {names}.\n'
            f'Flags compat=0x{compat:08x}, incompat=0x{incompat:08x}, ro_compat=0x{ro_compat:08x}.\n'
            'Signature et options seules ne prouvent ni intégrité, ni compatibilité avec ce GRUB.')


def diagnose_qemu_disk(qemu_img, disk, env, temp_dir):
    """Inspect metadata, MBR and eligible ext superblocks without modifying the disk."""
    import json
    import tempfile
    qemu_img, disk, temp_dir = Path(qemu_img), Path(disk), Path(temp_dir)
    if not qemu_img.is_file() or not disk.is_file():
        raise ValueError('qemu-img.exe ou disque virtuel introuvable.')
    def run(args):
        result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=60,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout or 'Échec de qemu-img').strip())
        return (result.stdout or '') + (result.stderr or '')
    info = json.loads(run([str(qemu_img), 'info', '--output=json', '-f', 'qcow2', str(disk)]))
    if info.get('format') != 'qcow2' or not isinstance(info.get('virtual-size'), int):
        raise ValueError('Métadonnées qcow2 inattendues.')
    if info.get('backing-filename') or info.get('full-backing-filename') or info.get('format-specific', {}).get('data', {}).get('data-file'):
        raise ValueError('Disque avec fichier externe : diagnostic refusé par sécurité.')
    temp_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='disk-diagnostic-', dir=temp_dir) as tmp:
        sector = Path(tmp) / 'sector.bin'
        run([str(qemu_img), 'dd', '-f', 'qcow2', '-O', 'raw', 'if=' + str(disk),
             'of=' + str(sector), 'bs=512', 'count=1'])
        data = sector.read_bytes()
        report = diagnostic_mbr(data, info['virtual-size'])
        if data[510:512] == b'\x55\xaa':
            for i in range(4):
                entry = data[446 + i * 16:462 + i * 16]
                start = int.from_bytes(entry[8:12], 'little')
                count = int.from_bytes(entry[12:16], 'little')
                if entry[4] != 0x83:
                    continue
                if start == 0 or count < 4 or (start + count) * 512 > info['virtual-size']:
                    report += f'\nPartition {i+1} : superbloc non lu (limites invalides).'
                    continue
                # Avoid version-dependent qemu-img dd skip/count interaction.
                # Read a bounded prefix and extract the 1024-byte superblock.
                end = (start + 4) * 512
                if end > 8 * 1024 * 1024:
                    report += f'\nPartition {i+1} : superbloc non lu (au-delà de la limite de 8 Mio).'
                    continue
                block = Path(tmp) / f'prefix-{i}.bin'
                try:
                    output = run([str(qemu_img), 'dd', '-f', 'qcow2', '-O', 'raw', 'if=' + str(disk),
                                  'of=' + str(block), 'bs=512', 'count=' + str(start + 4)])
                    prefix = block.read_bytes()
                    if len(prefix) < end:
                        # Some qemu-img builds stop early on unallocated sectors of
                        # a sparse qcow2 image. A temporary flattened copy avoids
                        # that, and still never writes to the original disk.
                        flat = Path(tmp) / 'flat.raw'
                        run([str(qemu_img), 'convert', '-f', 'qcow2', '-O', 'raw',
                             str(disk), str(flat)])
                        if flat.stat().st_size >= end:
                            prefix = flat.read_bytes()[:end]
                    if len(prefix) < end:
                        detail = ' '.join(output.split())[:200] or 'aucun détail'
                        report += (f'\nPartition {i+1} : lecture incomplète ({len(prefix)} octets sur {end}) ; '
                                   f'qemu-img indique : {detail}.')
                        continue
                    report += f'\nPartition {i+1} : ' + diagnostic_ext_superblock(prefix[(start + 2) * 512:end])
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    report += f'\nPartition {i+1} : lecture impossible : {exc}'

    return (f"Diagnostic en lecture seule du disque qcow2 (version préfixe 2)\nCapacité virtuelle : {info['virtual-size']} octets\n"
            + report + '\n')
