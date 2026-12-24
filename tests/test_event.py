"""Production handler in a disposable mock router: both transitions and boot."""
import os, subprocess, tempfile, pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'root/usr/libexec/switchcontrol-event'
HOTPLUG = ROOT / 'root/etc/hotplug.d/button/90-switchcontrol'
GPIO_LOW = " gpio-512 (                    |mode                ) in  lo IRQ ACTIVE LOW\n"
GPIO_HIGH = GPIO_LOW.replace(' in  lo ', ' in  hi ')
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
        self.gpio = self.p / 'gpio'
        self.board = self.p / 'board_name'
        self.board.write_text('cudy,tr3000-256mb-v1\n')
        self.auto = self.p / 'autostart'
        self.running = self.p / 'running'
        self.make('forkop', '''
case "$1" in
 enabled) test -f "$AUTO"; exit $?;;
 running) test -f "$RUNNING"; exit $?;;
esac
printf "forkop %s\\n" "$1" >> "$CALLS"
if [ "${FAIL_CMD:-}" = "$1" ]; then exit 7; fi
case "$1" in
 enable) touch "$AUTO";;
 disable) rm -f "$AUTO";;
 start) touch "$RUNNING";;
 stop) rm -f "$RUNNING";;
 *) exit 1;;
esac
''')
        self.make('wifi', 'printf "wifi %s\\n" "$1" >> "$CALLS"\nexit 0\n')
        self.make('logger', 'exit 0\n')
        self.make('uci', 'case "$3" in *.enabled) echo "$ENABLED";; *.action) echo "$MODE";; *.invert) echo "$INVERT";; esac\n')
        replacements = {
            '/tmp/switchcontrol': str(self.p / 'switchcontrol'),
            '/etc/rc.button/BTN_0': str(self.legacy),
            '/etc/init.d/forkop': str(self.fork),
            '/sbin/wifi': str(self.wifi),
            '/tmp/sysinfo/board_name': str(self.board),
            '/sys/kernel/debug/gpio': str(self.gpio),
        }
        script = SCRIPT.read_text()
        for old,new in replacements.items(): script = script.replace(old,new)
        self.handler = self.p / 'handler'
        self.handler.write_text(script); self.handler.chmod(0o755)
        self.hotplug = self.p / 'hotplug'
        self.hotplug.write_text(HOTPLUG.read_text().replace('/usr/libexec/switchcontrol-event',str(self.handler)))
        self.env = os.environ | {'PATH': f'{self.bin}:'+os.environ['PATH'], 'CALLS':str(self.calls), 'AUTO':str(self.auto), 'RUNNING':str(self.running), 'ENABLED':'1','MODE':'forkop','INVERT':'0'}

    def make(self,name,body):
        f=self.bin/name
        f.write_text('#!/bin/sh\n'+body); f.chmod(0o755)

    def event(self,position='pressed', **kwargs):
        env=self.env | {'BUTTON':'BTN_0','TYPE':'switch','ACTION':position} | kwargs
        subprocess.run(['sh',str(self.hotplug)],env=env,check=True)
        return self.state.read_text().splitlines()[:3] if self.state.exists() else None

    def boot(self,**kwargs):
        subprocess.run(['sh',str(self.handler),'boot'],env=self.env | kwargs,check=True)
        return self.state.read_text().splitlines()[:3]

    def log(self): return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_positions(self):
        self.assertEqual(self.event(),['pressed','start','forkop'])
        self.assertTrue(self.auto.exists() and self.running.exists())
        self.assertEqual(self.event('released'),['released','stop','forkop'])
        self.assertFalse(self.auto.exists() or self.running.exists())
        self.assertEqual(self.log(),['forkop enable','forkop start','forkop disable','forkop stop'])
    def test_inversion(self):
        self.auto.touch(); self.running.touch()
        self.assertEqual(self.event(INVERT='1'),['pressed','stop','forkop'])
        self.assertEqual(self.event('released',INVERT='1'),['released','start','forkop'])
    def test_wifi(self):
        self.event(MODE='wifi'); self.event('released',MODE='wifi')
        self.assertEqual(self.log(),['wifi up','wifi down'])
        self.assertFalse(self.auto.exists())
    def test_ignores_unrelated_buttons_and_events(self):
        for args in [{'BUTTON':'reset'},{'BUTTON':'wps'},{'TYPE':'button'},{'ACTION':'timeout'}]:
            self.assertIsNone(self.event(**args))
        self.assertEqual(self.log(),[])
    def test_disabled_none_invalid(self):
        for args in [{'ENABLED':'0'},{'MODE':'none'},{'MODE':'rm -rf /'},{'ENABLED':''}]:
            self.assertEqual(self.event(**args)[1],'disabled')
        self.assertEqual(self.log(),[])
    def test_early_event_no_action(self):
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
        self.assertEqual(self.event(FAIL_CMD='start')[1],'error')
    def test_enable_failure_does_not_start(self):
        self.assertEqual(self.event(FAIL_CMD='enable')[1],'error')
        self.assertEqual(self.log(),['forkop enable'])
    def test_boot_turned_off_while_unpowered(self):
        self.auto.touch()
        self.gpio.write_text(GPIO_HIGH)
        self.assertEqual(self.boot(),['released','stop','forkop'])
        self.assertFalse(self.auto.exists())
        self.assertEqual(self.log(),['forkop disable'])
    def test_boot_turned_on_while_unpowered(self):
        self.gpio.write_text(GPIO_LOW)
        self.assertEqual(self.boot(),['pressed','start','forkop'])
        self.assertTrue(self.auto.exists() and self.running.exists())
        self.assertEqual(self.log(),['forkop enable','forkop start'])
    def test_boot_on_already_enabled(self):
        self.auto.touch()
        self.gpio.write_text(GPIO_LOW)
        self.assertEqual(self.boot(),['pressed','boot_enabled','forkop'])
        self.assertEqual(self.log(),[])
        self.assertTrue(self.auto.exists())
    def test_boot_inverted_off(self):
        self.auto.touch(); self.gpio.write_text(GPIO_LOW)
        self.assertEqual(self.boot(INVERT='1'),['pressed','stop','forkop'])
        self.assertFalse(self.auto.exists())
    def test_boot_does_not_guess(self):
        for unreadable in ['',GPIO_HIGH+GPIO_LOW,GPIO_LOW.replace('ACTIVE LOW','')]:
            self.gpio.write_text(unreadable)
            self.assertEqual(self.boot()[1],'unreadable')
        self.assertEqual(self.log(),[])
    def test_boot_disabled_or_wifi(self):
        self.gpio.write_text(GPIO_LOW)
        self.assertEqual(self.boot(ENABLED='0')[1],'disabled')
        self.assertEqual(self.boot(MODE='wifi')[1],'boot')
        self.assertEqual(self.log(),[])
    def test_queued_stale_event_uses_current_position(self):
        self.auto.touch(); self.running.touch()
        self.gpio.write_text(GPIO_HIGH)
        self.assertEqual(self.event('pressed')[1],'stop')
        self.assertFalse(self.auto.exists() or self.running.exists())

if __name__ == '__main__': unittest.main()
