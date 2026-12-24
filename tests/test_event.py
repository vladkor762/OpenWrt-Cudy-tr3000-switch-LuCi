"""Exercise the actual production handler with isolated mock services."""
import os, subprocess, tempfile, pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'root/usr/libexec/switchcontrol-event'
HOTPLUG = ROOT / 'root/etc/hotplug.d/button/90-switchcontrol'

class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p = pathlib.Path(self.temp.name)
        self.bin = self.p / 'bin'; self.bin.mkdir()
        self.ready = self.p / 'switchcontrol.ready'
        self.ready.touch()
        self.state = self.p / 'switchcontrol-state'
        self.calls = self.p / 'calls'
        self.legacy = self.p / 'legacy'
        self.fork = self.bin / 'forkop'
        self.wifi = self.bin / 'wifi'
        for service in ['forkop','wifi']:
            self.make(service, 'printf "%s %s\\n" "${0##*/}" "$1" >> "$CALLS"\nexit "${MOCK_RC:-0}"\n')
        self.make('logger', 'exit 0\n')
        self.make('uci', 'case "$3" in *.enabled) echo "$ENABLED";; *.action) echo "$MODE";; *.invert) echo "$INVERT";; esac\n')
        replacements = {
            '/tmp/switchcontrol': str(self.p / 'switchcontrol'),
            '/etc/rc.button/BTN_0': str(self.legacy),
            '/etc/init.d/forkop': str(self.fork),
            '/sbin/wifi': str(self.wifi)
        }
        script = SCRIPT.read_text()
        for old,new in replacements.items(): script = script.replace(old,new)
        self.handler = self.p / 'handler'
        self.handler.write_text(script); self.handler.chmod(0o755)
        self.hotplug = self.p / 'hotplug'
        self.hotplug.write_text(HOTPLUG.read_text().replace('/usr/libexec/switchcontrol-event',str(self.handler)))
        self.env = os.environ | {'PATH': f'{self.bin}:'+os.environ['PATH'], 'CALLS':str(self.calls), 'ENABLED':'1','MODE':'forkop','INVERT':'0'}

    def make(self,name,body):
        f=self.bin/name
        f.write_text('#!/bin/sh\n'+body); f.chmod(0o755)

    def event(self,position='pressed', **kwargs):
        env=self.env | {'BUTTON':'BTN_0','TYPE':'switch','ACTION':position} | kwargs
        subprocess.run(['sh',str(self.hotplug)],env=env,check=True)
        return self.state.read_text().splitlines()[:3] if self.state.exists() else None

    def log(self): return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_positions(self):
        self.assertEqual(self.event(),['pressed','start','forkop'])
        self.assertEqual(self.event('released'),['released','stop','forkop'])
        self.assertEqual(self.log(),['forkop start','forkop stop'])
    def test_inversion(self):
        self.assertEqual(self.event(INVERT='1'),['pressed','stop','forkop'])
        self.assertEqual(self.event('released',INVERT='1'),['released','start','forkop'])
    def test_wifi(self):
        self.event(MODE='wifi'); self.event('released',MODE='wifi')
        self.assertEqual(self.log(),['wifi up','wifi down'])
    def test_ignores_unrelated_buttons_and_events(self):
        for args in [{'BUTTON':'reset'},{'BUTTON':'wps'},{'TYPE':'button'},{'ACTION':'timeout'}]:
            self.assertIsNone(self.event(**args))
        self.assertEqual(self.log(),[])
    def test_disabled_none_invalid(self):
        for args in [{'ENABLED':'0'},{'MODE':'none'},{'MODE':'rm -rf /'},{'ENABLED':''}]:
            self.assertEqual(self.event(**args)[1],'disabled')
        self.assertEqual(self.log(),[])
    def test_boot_no_action(self):
        self.ready.unlink()
        self.assertEqual(self.event()[1],'boot')
        self.assertEqual(self.log(),[])
    def test_conflict(self):
        self.legacy.touch()
        self.assertEqual(self.event()[1],'conflict')
        self.assertEqual(self.log(),[])
    def test_missing_service(self):
        self.fork.unlink()
        self.assertEqual(self.event()[1],'missing')
        self.assertEqual(self.log(),[])
    def test_reports_failure(self):
        self.assertEqual(self.event(MOCK_RC='7')[1],'error')

if __name__ == '__main__': unittest.main()
