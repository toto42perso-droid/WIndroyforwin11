import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windroy_portable'))
from core import (qemu_command, create_qemu_disk, diagnostic_mbr, diagnose_qemu_disk,
                  diagnostic_ext_superblock, memory_shortfall, serial_log_note)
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

    def test_disk_mode_needs_no_iso_and_install_still_does(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'share').mkdir(); (root / 'share' / 'bios-256k.bin').touch()
            exe, disk = root / 'qemu.exe', root / 'disk.qcow2'
            exe.touch(); disk.touch()
            # A stale or deleted ISO must not block a previously installed disk.
            command = qemu_command(exe, root / 'deleted.iso', disk, 'disk')
            self.assertNotIn('-cdrom', command)
            self.assertEqual(command[command.index('-boot') + 1], 'c')
            with self.assertRaises(ValueError): qemu_command(exe, None, disk, 'install')
            with self.assertRaises(ValueError): qemu_command(exe, None, None, 'live')

    def test_memory_and_serial_warnings(self):
        self.assertEqual(memory_shortfall(2048, None), '')
        self.assertEqual(memory_shortfall(1024, 8192), '')
        self.assertIn('512 Mio', memory_shortfall(1024, 1200))
        self.assertEqual(memory_shortfall(1024, 1536), '')
        self.assertIn('Mio', memory_shortfall(1024, 1100))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'serial.log'
            self.assertIn('n’a pas été créé', serial_log_note(path))
            path.touch()
            self.assertIn('est vide', serial_log_note(path))
            path.write_text('kernel panic', encoding='utf-8')
            self.assertEqual(serial_log_note(path), '')

    def test_mbr_diagnostic(self):
        data = bytearray(512)
        data[510:512] = b'\x55\xaa'
        data[446] = 0x80
        data[450] = 0x83
        data[454:458] = (2048).to_bytes(4, 'little')
        data[458:462] = (1024).to_bytes(4, 'little')
        result = diagnostic_mbr(bytes(data), 4096 * 512)
        self.assertIn('type 0x83, active oui', result)
        self.assertIn('dans le disque', result)
        self.assertIn('hors disque', diagnostic_mbr(bytes(data), 512))
        self.assertIn('absente', diagnostic_mbr(bytes(512), 512))
        with self.assertRaises(ValueError): diagnostic_mbr(b'', 512)

    def test_ext_superblock(self):
        data = bytearray(1024)
        self.assertIn('Signature ext absente', diagnostic_ext_superblock(data))
        data[56:58] = b'\x53\xef'
        data[92:96] = (4).to_bytes(4, 'little')
        data[96:100] = (0xc0).to_bytes(4, 'little')
        data[100:104] = (0x400).to_bytes(4, 'little')
        result = diagnostic_ext_superblock(data)
        for word in ('journal=oui', 'extents=oui', '64bit=oui', 'metadata_csum=oui'):
            self.assertIn(word, result)
        with self.assertRaises(ValueError): diagnostic_ext_superblock(b'')

    @patch('core.subprocess.run')
    def test_reads_valid_partition_superblock_only(self, run):
        import json
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exe, disk = root / 'qemu-img.exe', root / 'disk.qcow2'
            exe.touch(); disk.write_bytes(b'preserve')
            mbr = bytearray(512); mbr[510:512] = b'\x55\xaa'
            mbr[450] = 0x83; mbr[454:458] = (63).to_bytes(4, 'little')
            mbr[458:462] = (100).to_bytes(4, 'little')
            sb = bytearray(1024); sb[56:58] = b'\x53\xef'
            def fake(args, **kwargs):
                if args[1] == 'info':
                    return SimpleNamespace(returncode=0, stdout=json.dumps({'format': 'qcow2', 'virtual-size': 512*200}), stderr='')
                output = Path(next(a[3:] for a in args if a.startswith('of=')))
                self.assertFalse(any(arg.startswith('skip=') for arg in args))
                if 'count=67' in args:
                    prefix = bytearray(67 * 512)
                    prefix[:512] = mbr
                    prefix[65 * 512:67 * 512] = sb
                    output.write_bytes(prefix)
                else:
                    self.assertIn('count=1', args); output.write_bytes(mbr)
                return SimpleNamespace(returncode=0, stdout='', stderr='')
            run.side_effect = fake
            report = diagnose_qemu_disk(exe, disk, {}, root / 'temp')
            self.assertIn('Partition 1 : Signature ext présente', report)
            self.assertEqual(disk.read_bytes(), b'preserve')
            self.assertEqual(run.call_count, 3)
            mbr[458:462] = (1000).to_bytes(4, 'little')
            report = diagnose_qemu_disk(exe, disk, {}, root / 'temp')
            self.assertIn('superbloc non lu', report)
            self.assertEqual(run.call_count, 5)

    @patch('core.subprocess.run')
    def test_read_only_disk_diagnostic_and_backing_refusal(self, run):
        import json
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exe, disk = root / 'qemu-img.exe', root / 'android.qcow2'
            exe.touch(); disk.write_bytes(b'original')
            info = {'format': 'qcow2', 'virtual-size': 16384}
            def fake_run(args, **kwargs):
                if args[1] == 'info':
                    return SimpleNamespace(returncode=0, stdout=json.dumps(info), stderr='')
                output = next(a[3:] for a in args if a.startswith('of='))
                Path(output).write_bytes(bytes(510) + b'\x55\xaa')
                self.assertIn('if=' + str(disk), args)
                self.assertIn('count=1', args)
                return SimpleNamespace(returncode=0, stdout='', stderr='')
            run.side_effect = fake_run
            report = diagnose_qemu_disk(exe, disk, {}, root / 'temp')
            self.assertIn('Signature MBR 55aa : présente', report)
            self.assertEqual(disk.read_bytes(), b'original')
            self.assertEqual(list((root / 'temp').iterdir()), [])
            info['backing-filename'] = 'other.qcow2'
            with self.assertRaises(ValueError): diagnose_qemu_disk(exe, disk, {}, root / 'temp')
            self.assertEqual(run.call_count, 3)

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
