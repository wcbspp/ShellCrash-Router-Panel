import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'shared/lib/oom-remote.sh'
MONITOR = Path(__file__).resolve().parents[1] / 'shared/lib/oom-monitor.sh'


class OomRemote(unittest.TestCase):
 def setUp(self):
  self.tmp = tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  root = Path(self.tmp.name)
  self.root = root
  self.config = root / 'configs'
  self.config.mkdir()
  (root / 'starts').mkdir()
  (root / 'starts/resource_health.sh').write_text('resource_limits(){ rh_warning_mb=${TEST_WARNING:-16}; rh_protect_mb=${TEST_PROTECT:-12}; }\n')
  self.dest_log = root / 'dest.log'
  (root / 'starts/remote.sh').write_text(f'''
remote_transport(){{ echo webdav; }}
remote_ready(){{ return 0; }}
remote_hash(){{ sha256sum | cut -d " " -f1; }}
dav_base(){{ echo https://example.invalid/shellcrash-panel/K2P; }}
dav_mkdir(){{ return 0; }}
dav_store_file(){{ printf '%s\\n' "$2" >> "{self.dest_log}"; [ "${{TEST_FAIL:-0}}" = 0 ]; }}
''')
  self.record = root / 'record'
  self.record.write_text('oom evidence')
  bindir = root / 'bin'
  bindir.mkdir()
  awk = bindir / 'awk'
  awk.write_text('#!/bin/sh\necho "${TEST_AVAILABLE:-20000}"\n')
  awk.chmod(0o755)
  self.env = dict(os.environ, CRASHDIR=str(root), SC_OOM_RUNTIME=str(root), PATH=str(bindir) + ':' + os.environ['PATH'])

 def run_upload(self, *extra):
  return subprocess.run(['sh', str(SCRIPT), str(self.record), *extra], env=self.env, capture_output=True, text=True)

 def test_disabled_and_success(self):
  self.assertEqual(self.run_upload().stdout, '')
  (self.config / 'oom-remote-enabled').touch()
  result = self.run_upload()
  self.assertEqual(result.returncode, 0)
  digest = result.stdout.strip()
  self.assertEqual(len(digest), 64)
  self.assertEqual(self.dest_log.read_text().splitlines(), [f'https://example.invalid/shellcrash-panel/K2P/oom/{digest}.txt'])

 def test_fixed_latest_snapshot_target_and_rejection(self):
  (self.config / 'oom-remote-enabled').touch()
  result = self.run_upload('latest-snapshot.txt')
  self.assertEqual(result.returncode, 0, result.stderr)
  self.assertEqual(self.dest_log.read_text().splitlines(), ['https://example.invalid/shellcrash-panel/K2P/oom/latest-snapshot.txt'])
  bad = self.run_upload('../escape.txt')
  self.assertEqual(bad.returncode, 2)

 def test_failure_and_size_limit(self):
  (self.config / 'oom-remote-enabled').touch()
  self.env['TEST_FAIL'] = '1'
  self.assertNotEqual(self.run_upload().returncode, 0)
  self.env['TEST_FAIL'] = '0'
  self.record.write_bytes(b'x' * 65537)
  self.assertNotEqual(self.run_upload().returncode, 0)

 def test_respects_configured_memory_limit(self):
  (self.config / 'oom-remote-enabled').touch()
  self.env['TEST_AVAILABLE'] = '12287'
  self.assertEqual(self.run_upload().returncode, 3)
  self.env['TEST_AVAILABLE'] = '12288'
  self.assertEqual(self.run_upload().returncode, 0)
  self.env['TEST_PROTECT'] = '14'
  self.assertEqual(self.run_upload().returncode, 3)

 def test_monitor_scheme_a_only_uploads_snapshot_under_warning_memory(self):
  (self.config / 'oom-remote-enabled').touch()
  (self.root / 'starts/oom-store.sh').write_text('#!/bin/sh\nexit 0\n')
  (self.root / 'starts/oom-store.sh').chmod(0o755)
  calls_log = self.root / 'monitor-calls.log'
  helper = self.root / 'starts/oom-remote.sh'
  helper.write_text(f'#!/bin/sh\nprintf "%s|%s\\n" "$1" "${{2:-}}" >> "{calls_log}"\nexit "${{TEST_HELPER_RC:-0}}"\n')
  helper.chmod(0o755)
  # 1. Healthy memory (>= 16 MB) and no OOM history: zero uploads, standby status.
  self.env['TEST_AVAILABLE'] = '24000'
  r = subprocess.run(['sh', str(MONITOR)], env=self.env, capture_output=True, text=True)
  self.assertEqual(r.returncode, 0, r.stderr)
  self.assertFalse(calls_log.exists())
  self.assertEqual((self.root / 'oom-remote-status').read_text().strip(), 'standby')
  # 2. Low memory (< 16 MB, >= 12 MB): overwrites single latest-snapshot.txt.
  self.env['TEST_AVAILABLE'] = '14000'
  r = subprocess.run(['sh', str(MONITOR)], env=self.env, capture_output=True, text=True)
  self.assertEqual(r.returncode, 0, r.stderr)
  self.assertEqual(calls_log.read_text().splitlines(), [f'{self.root}/oom-monitor-current|latest-snapshot.txt'])
  self.assertEqual((self.root / 'oom-remote-status').read_text().strip(), 'saved')
  # 3. Healthy memory with persisted OOM record: uploads only OOM record, not snapshot.
  calls_log.unlink()
  (self.config / 'oom-history.b64').write_text('b29t\n')
  self.env['TEST_AVAILABLE'] = '24000'
  r = subprocess.run(['sh', str(MONITOR)], env=self.env, capture_output=True, text=True)
  self.assertEqual(r.returncode, 0, r.stderr)
  self.assertEqual(calls_log.read_text().splitlines(), [f'{self.config}/oom-history.b64|'])
  self.assertEqual((self.root / 'oom-remote-status').read_text().strip(), 'saved')


if __name__ == '__main__':
 unittest.main()
