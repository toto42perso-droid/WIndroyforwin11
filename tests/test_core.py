import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windroy_portable'))
import core

class CoreTest(unittest.TestCase):
    def test_software_only(self):
        cmd = core.emulator_command('emulator', 'PortableAndroid', 5554)
        self.assertEqual(cmd[cmd.index('-accel') + 1], 'off')
        self.assertEqual(core.emulator_environment('/tmp/test')['ANDROID_I_WANT_MY_TCG'], 'yes')
        for port in (5553, 5555, 5586):
            with self.assertRaises(ValueError): core.emulator_command('emu', 'avd', port)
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
