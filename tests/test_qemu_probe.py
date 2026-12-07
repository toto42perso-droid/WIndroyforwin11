import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windroy_portable'))
from core import qemu_command, create_qemu_disk
from unittest.mock import patch

class QemuProbeTest(unittest.TestCase):
    def test_isolated_tcg_live_cd(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'share').mkdir()
            (root / 'share' / 'bios-256k.bin').touch()
            exe, iso = root / 'qemu-system-x86_64.exe', root / 'android.iso'
            exe.touch(); iso.touch()
            command = qemu_command(exe, iso)
            self.assertIn('pc,accel=tcg', command)
            self.assertEqual(command[command.index('-m') + 1], '2048')
            tuned = qemu_command(exe, iso, memory_mb=1536, cores=1)
            self.assertEqual(tuned[tuned.index('-m') + 1], '1536')
            self.assertEqual(tuned[tuned.index('-smp') + 1], '1')
            with self.assertRaises(ValueError): qemu_command(exe, iso, memory_mb=0)
            with self.assertRaises(ValueError): qemu_command(exe, iso, cores=99)
            self.assertEqual(command[command.index('-L') + 1], str(root / 'share'))
            self.assertEqual(command[command.index('-nic') + 1], 'none')
            self.assertNotIn('-drive', command)
            self.assertIn('-no-reboot', command)
            self.assertNotIn('-serial', command)
            serial = root / 'serial.log'
            diagnostic = qemu_command(exe, iso, serial_log=serial)
            self.assertEqual(diagnostic[diagnostic.index('-serial') + 1], 'file:' + str(serial))
            self.assertNotIn('-drive', diagnostic)
            self.assertIn('pc,accel=tcg', diagnostic)
            reboot_command = qemu_command(exe, iso, allow_reboot=True)
            self.assertNotIn('-no-reboot', reboot_command)
            self.assertNotIn('-drive', reboot_command)
            self.assertEqual(reboot_command[reboot_command.index('-nic') + 1], 'none')
            self.assertNotIn('-enable-kvm', command)
            self.assertEqual(command[command.index('-cdrom') + 1], str(iso))
            with self.assertRaises(ValueError): qemu_command(exe, root / 'missing.iso')
            (root / 'share' / 'bios-256k.bin').unlink()
            with self.assertRaises(ValueError): qemu_command(exe, iso)
            (root / 'share' / 'qemu').mkdir()
            (root / 'share' / 'qemu' / 'bios-256k.bin').touch()
            command = qemu_command(exe, iso)
            self.assertEqual(command[command.index('-L') + 1], str(root / 'share' / 'qemu'))

    def test_install_and_disk_modes_are_local_and_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'share').mkdir()
            (root / 'share' / 'bios-256k.bin').touch()
            exe, iso, disk = root / 'qemu.exe', root / 'test.iso', root / 'a,b.qcow2'
            for path in (exe, iso, disk): path.touch()
            command = qemu_command(exe, iso, disk, 'install')
            self.assertIn('a,,b.qcow2,format=qcow2,if=ide', command[command.index('-drive') + 1])
            self.assertEqual(command[command.index('-boot') + 1], 'd')
            self.assertEqual(command[command.index('-nic') + 1], 'none')
            command = qemu_command(exe, iso, disk, 'disk')
            self.assertEqual(command[command.index('-boot') + 1], 'c')
            self.assertNotIn('-cdrom', command)
            with self.assertRaises(ValueError): qemu_command(exe, iso, root / 'missing.qcow2', 'install')

    @patch('core.subprocess.run')
    def test_disk_create_never_overwrites(self, run):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exe, disk = root / 'qemu-img.exe', root / 'disk.qcow2'
            exe.touch()
            run.return_value.returncode = 0
            create_qemu_disk(exe, disk, {})
            self.assertTrue(disk.exists())
            self.assertEqual(run.call_args.args[0][1:4], ['create', '-f', 'qcow2'])
            disk.write_bytes(b'existing data')
            with self.assertRaises(FileExistsError): create_qemu_disk(exe, disk, {})
            self.assertEqual(disk.read_bytes(), b'existing data')
            self.assertEqual(run.call_count, 1)

if __name__ == '__main__': unittest.main()
