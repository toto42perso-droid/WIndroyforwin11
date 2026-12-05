"""Small, dependency-free supervisor for an Android SDK emulator."""
import math
import os
from pathlib import Path
import subprocess


def sdk_executables(sdk, windows=os.name == 'nt'):
    suffix = '.exe' if windows else ''
    root = Path(sdk)
    return root / 'emulator' / ('emulator' + suffix), root / 'platform-tools' / ('adb' + suffix)


def emulator_environment(home):
    env = os.environ.copy()
    env['ANDROID_I_WANT_MY_TCG'] = 'yes'
    env['ANDROID_USER_HOME'] = str(Path(home) / '.android')
    env['ANDROID_AVD_HOME'] = str(Path(home) / '.android' / 'avd')
    return env


def emulator_command(exe, avd, port):
    if not avd or any(c in avd for c in '\r\n'):
        raise ValueError('Nom AVD invalide')
    if port < 5554 or port > 5584 or port % 2:
        raise ValueError('Le port doit être pair entre 5554 et 5584')
    return [str(exe), '-avd', avd, '-port', str(port), '-accel', 'off', '-gpu', 'software', '-no-snapshot']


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
