#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
apk_bin="${APK_BIN:-apk}"
pkg="$PWD/dist/luci-app-switchcontrol-1.1.0-r1.apk"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/empty" "$tmp/root/etc/config"
"$apk_bin" mkpkg --info 'name:luci-base' --info 'version:1.0-r1' --info 'arch:noarch' --files "$tmp/empty" --output "$tmp/luci-base.apk"
"$apk_bin" mkpkg --info 'name:flock' --info 'version:1.0-r1' --info 'arch:noarch' --files "$tmp/empty" --output "$tmp/flock.apk"
"$apk_bin" --root "$tmp/root" --initdb --force-non-repository --allow-untrusted --no-scripts add "$tmp/luci-base.apk" "$tmp/flock.apk" "$pkg"
test -x "$tmp/root/usr/libexec/switchcontrol-event"
test -f "$tmp/root/usr/share/luci/menu.d/luci-app-switchcontrol.json"
test -f "$tmp/root/usr/share/rpcd/acl.d/luci-app-switchcontrol.json"
# Offline install/post-upgrade: only touch the package-owned config.
IPKG_INSTROOT="$tmp/root" sh scripts/post-install
grep -q "option enabled '0'" "$tmp/root/etc/config/switchcontrol"
sed -i "s/option enabled '0'/option enabled '1'/" "$tmp/root/etc/config/switchcontrol"
IPKG_INSTROOT="$tmp/root" sh scripts/post-install
grep -q "option enabled '1'" "$tmp/root/etc/config/switchcontrol"
"$apk_bin" --root "$tmp/root" --no-scripts del luci-app-switchcontrol
test ! -e "$tmp/root/usr/libexec/switchcontrol-event"
test ! -e "$tmp/root/usr/share/luci/menu.d/luci-app-switchcontrol.json"
IPKG_INSTROOT="$tmp/root" sh scripts/post-deinstall
test ! -e "$tmp/root/etc/config/switchcontrol"
echo "install, upgrade preservation, uninstall: OK"
