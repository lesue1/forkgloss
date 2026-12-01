"""Exercise the public seal and reveal commands in a fresh directory."""
import hashlib
import hmac
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name('case_commit.py')


class CaseCommitTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.case = self.root / 'private case.md'
        self.key = self.root / 'opening'
        self.case.write_bytes('width ≤ 5\r\n'.encode())

    def run_cli(self, *args, code=0):
        run = subprocess.run([sys.executable, '-B', CLI, *args], capture_output=True, text=True)
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout.strip()

    def test_seal_and_reveal(self):
        receipt = self.run_cli('seal', self.case, self.key)
        self.assertRegex(receipt, r'^fgcase1:[a-f0-9]{64}$')
        key = self.key.read_bytes()
        self.assertEqual(len(key), 32)
        expected = hmac.new(key, b'forkgloss/held-out-case/v1\0' + self.case.read_bytes(), hashlib.sha256)
        self.assertEqual(receipt, 'fgcase1:' + expected.hexdigest())
        self.assertEqual(self.run_cli('verify', self.case, self.key, receipt), 'verified')
        self.assertEqual(self.run_cli('seal', self.case, self.key, code=1), '')
        self.assertEqual(self.key.read_bytes(), key)

        other = self.root / 'other opening'
        self.assertNotEqual(self.run_cli('seal', self.case, other), receipt)
        self.assertEqual(self.run_cli('verify', self.case, other, receipt, code=2), 'mismatch')
        self.case.write_bytes(self.case.read_bytes().replace(b'\r\n', b'\n'))
        self.assertEqual(self.run_cli('verify', self.case, self.key, receipt, code=2), 'mismatch')

    def test_invalid_material(self):
        self.run_cli('seal', self.root / 'missing', self.key, code=1)
        self.assertFalse(self.key.exists())
        self.key.write_bytes(b'123')
        self.run_cli('verify', self.case, self.key, 'fgcase1:' + '0' * 64, code=1)
        self.run_cli('verify', self.case, self.key, 'wrong-format', code=1)


if __name__ == '__main__':
    unittest.main()
