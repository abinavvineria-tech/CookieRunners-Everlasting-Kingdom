#!/usr/bin/env bash
# Install a minimal Android SDK into $HOME/android-sdk for Capacitor builds on Termux.
# Uses Google's official command line tools. Safe to re-run.
set -euo pipefail

SDK_ROOT="${ANDROID_SDK_ROOT:-$HOME/android-sdk}"
CMDLINE_VER="11076708"
PKG="commandlinetools-linux-${CMDLINE_VER}_latest.zip"
MIRROR="https://dl.google.com/android/repository"

export JAVA_HOME="${JAVA_HOME:-$PREFIX/lib/jvm/java-17-openjdk}"
export PATH="$JAVA_HOME/bin:$PATH"

mkdir -p "$SDK_ROOT/cmdline-tools"

if [ ! -x "$SDK_ROOT/cmdline-tools/latest/bin/sdkmanager" ]; then
  echo "==> Downloading command line tools ($PKG)"
  curl -fSL --retry 3 -o "$TMPDIR/$PKG" "$MIRROR/$PKG"
  rm -rf "$TMPDIR/cmdline-tools"
  unzip -q "$TMPDIR/$PKG" -d "$TMPDIR"
  rm -rf "$SDK_ROOT/cmdline-tools/latest"
  mv "$TMPDIR/cmdline-tools" "$SDK_ROOT/cmdline-tools/latest"
  rm -f "$TMPDIR/$PKG"
fi

export ANDROID_HOME="$SDK_ROOT"
export ANDROID_SDK_ROOT="$SDK_ROOT"
SDKM="$SDK_ROOT/cmdline-tools/latest/bin/sdkmanager"

echo "==> Accepting licenses"
yes | "$SDKM" --sdk_root="$SDK_ROOT" --licenses >/dev/null 2>&1 || true

echo "==> Installing platform-tools, platforms;android-34, build-tools;34.0.0"
"$SDKM" --sdk_root="$SDK_ROOT" \
  "platform-tools" \
  "platforms;android-34" \
  "build-tools;34.0.0" 2>&1 | tail -20

echo "==> Installed packages:"
"$SDKM" --sdk_root="$SDK_ROOT" --list_installed 2>&1 | head -20
echo "ANDROID_SDK_READY=$SDK_ROOT"
