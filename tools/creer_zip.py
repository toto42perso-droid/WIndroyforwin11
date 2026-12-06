"""Crée une archive redistribuable du code, sans SDK ni données locales."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'Android-portable-Windows.zip'
FILES = [
    '.gitignore', 'README.md', 'TUTORIEL.txt', 'Lancer.bat', 'Preparer.bat', 'Preparer-32bits.bat', 'Test-QEMU.bat', 'setup.ps1',
    'windroy_portable/app.py', 'windroy_portable/core.py', 'windroy_portable/qemu_probe.py',
    'tests/test_core.py', 'tests/test_qemu_probe.py', 'tools/creer_zip.py',
]


def main():
    with ZipFile(OUTPUT, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name in FILES:
            info = ZipInfo('Android-portable-Windows/' + name, (2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (ROOT / name).read_bytes())
    print(f'Archive créée : {OUTPUT}')


if __name__ == '__main__':
    main()
