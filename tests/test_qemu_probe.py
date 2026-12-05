import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windroy_portable'))
from core import qemu_command

class QemuProbeTest(unittest.TestCase):
    def test_isolated_tcg_live_cd(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'share' / 'qemu').mkdir(parents=True)
            exe, iso = root / 'qemu-system-x86_64.exe', root / 'android.iso'
            exe.touch(); iso.touch()
            command = qemu_command(exe, iso)
            self.assertIn('pc,accel=tcg', command)
            self.assertEqual(command[command.index('-nic') + 1], 'none')
            self.assertNotIn('-drive', command)
            self.assertNotIn('-enable-kvm', command)
            self.assertEqual(command[command.index('-cdrom') + 1], str(iso))
            with self.assertRaises(ValueError): qemu_command(exe, root / 'missing.iso')

if __name__ == '__main__': unittest.main()
