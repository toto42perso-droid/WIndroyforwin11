import os
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windroy_portable'))
import core

class CoreTest(unittest.TestCase):
    def test_software_only(self):
        cmd = core.emulator_command('emulator', 'PortableAndroid', 5554)
        self.assertEqual(cmd[cmd.index('-accel') + 1], 'off')
        self.assertEqual(cmd[cmd.index('-cores') + 1], '1')
        host_cmd = core.emulator_command('emulator', 'avd', 5554, 'host')
        self.assertEqual(host_cmd[host_cmd.index('-gpu') + 1], 'host')
        self.assertEqual(host_cmd[host_cmd.index('-accel') + 1], 'off')
        with self.assertRaises(ValueError): core.emulator_command('emulator', 'avd', 5554, 'bad')
        self.assertIn('-show-kernel', cmd)
        self.assertIn('-verbose', cmd)
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(core.emulator_environment(root)['ANDROID_I_WANT_MY_TCG'], 'yes')
        for port in (5553, 5555, 5586):
            with self.assertRaises(ValueError): core.emulator_command('emu', 'avd', port)
    def test_runtime_paths_are_local_and_adb_is_isolated(self):
        with tempfile.TemporaryDirectory() as root:
            env = core.emulator_environment(root, Path(root) / 'sdk', 23456)
            for key in ('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP', 'ANDROID_USER_HOME', 'ANDROID_AVD_HOME', 'ANDROID_HOME'):
                self.assertTrue(Path(env[key]).is_relative_to(Path(root)), key)
            self.assertEqual(env['ADB_SERVER_PORT'], '23456')
            self.assertEqual(env['ANDROID_ADB_SERVER_PORT'], '23456')
            self.assertTrue(Path(env['TEMP']).is_dir())

    @patch('core.subprocess.run')
    def test_server_stops_only_isolated_server(self, run):
        run.return_value.returncode = 0
        env = {'ADB_SERVER_PORT': '23456'}
        core.adb_server('adb', 'kill-server', env)
        self.assertEqual(run.call_args.args[0], ['adb', 'kill-server'])
        self.assertEqual(run.call_args.kwargs['env'], env)
        with self.assertRaises(ValueError): core.adb_server('adb', 'other', env)

    @patch('core.run_adb')
    def test_android_ready_waits_for_boot(self, run):
        run.side_effect = ['offline']
        self.assertFalse(core.android_ready('adb', 5554, {}))
        run.side_effect = ['device', '0']
        self.assertFalse(core.android_ready('adb', 5554, {}))
        run.side_effect = ['device', '1']
        self.assertTrue(core.android_ready('adb', 5554, {}))

    def test_describe_exit(self):
        self.assertIn('0xC0000005', core.describe_exit(3221225477))
        self.assertIn('0xC0000005', core.describe_exit(-1073741819))
        self.assertIn('0x00000001', core.describe_exit(1))

    def test_gps_and_validation(self):
        self.assertEqual(core.gps_command('45', '5'), ['emu', 'geo', 'fix', '5', '45'])
        for val in ('nan', 'inf', '91'):
            with self.assertRaises(ValueError): core.gps_command(val, '0')
    def test_sensors(self):
        self.assertEqual(core.sensor_command('acceleration', ['1', '2', '3'])[-1], '1:2:3')
        with self.assertRaises(ValueError): core.sensor_command('arbitrary', ['0'] * 3)
    @patch('core.subprocess.run')
    def test_adb_is_targeted_and_rejects_console_failure(self, run):
        run.return_value.returncode = 0
        run.return_value.stdout = 'KO: unknown sensor'
        run.return_value.stderr = ''
        with self.assertRaises(RuntimeError): core.run_adb('adb', 5554, ['emu', 'sensor', 'status'], {})
        self.assertEqual(run.call_args.args[0][:3], ['adb', '-s', 'emulator-5554'])

if __name__ == '__main__': unittest.main()
