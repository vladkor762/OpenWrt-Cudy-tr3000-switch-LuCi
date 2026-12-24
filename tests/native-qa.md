# Native OpenWrt QA, version 1.1.1-r1

Tested using the official x86_64 OpenWrt 25.12.6 rootfs, SHA256
55e52bb34de582a1ebe56bd50f94ff54ac7c77f5bca9cae807656d1930456da4.
It was extracted into a temporary isolated user/mount/PID/network namespace.
The apk version inside OpenWrt was 3.0.5. No real router was modified.

Passed:
- Native package install and post-install scripts; default UCI binding disabled.
- Upgrade from 1.1.0 preserving an edited UCI setting.
- Native uninstall: config, init links, hotplug handler, and LuCI files removed.
- Fresh install without an extra flock package; stock BusyBox flock works.
- Boot OFF and boot ON using real ash, awk, rc.common, UCI, and synthetically
  supplied GPIO input / an isolated mock Forkop init script.
- Native hotplug-call dispatch, OFF transition, and unrelated reset event ignored.
- 17 scenario tests in tests/test_event.py, UI smoke test, package lifecycle test.

Hardware GPIO format (mode, ACTIVE LOW) and Forkop's START=99 were separately
observed on a real Cudy TR3000 256 MB v1 running OpenWrt 25.12.6.
The rootfs test cannot prove actual cold-boot hardware behavior or actual
Forkop service operation. The isolated environment prevented opening sockets
for ubus/uHTTPd, so the real LuCI web page was not rendered. It was checked by
JS syntax and form/status/ACL smoke tests instead.

On-device acceptance: install with binding disabled; open System → Тумблер,
move the slider twice and check Last event; select Forkop and enable binding
only with local access; verify both runtime and autostart, then test cold boot
after moving the slider with the router switched off.
