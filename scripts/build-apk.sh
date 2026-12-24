#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
apk_bin="${APK_BIN:-apk}"
mkdir -p dist
"$apk_bin" mkpkg --info 'name:luci-app-switchcontrol' --info 'version:1.1.0-r1' --info 'arch:noarch' \
	--info 'description:LuCI settings for the Cudy TR3000 hardware slider' \
	--info 'origin:luci-app-switchcontrol' --info 'depends:luci-base flock' \
	--info 'url:https://github.com/vladkor762/OpenWrt-Cudy-tr3000-switch-LuCi' \
	--script "post-install:scripts/post-install" --script "post-upgrade:scripts/post-install" \
	--script "pre-deinstall:scripts/pre-deinstall" --script "post-deinstall:scripts/post-deinstall" \
	--files root --output dist/luci-app-switchcontrol-1.1.0-r1.apk
