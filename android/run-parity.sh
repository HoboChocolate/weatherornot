#!/usr/bin/env bash
#
# Check the Kotlin port against the Python reference answers.
#
#   ./run-parity.sh
#
# Uses a Kotlin compiler directly if you have one (fastest, no network),
# and falls back to Gradle, which fetches its own. Android Studio ships a
# compiler; so does `sudo snap install --classic kotlin` on Mint.
#
# To regenerate the answers after changing a rule:
#   python3 ../tools/make_parity_vectors.py

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/build/parity"
MAIN="$HERE/core/src/main/kotlin"
TEST="$HERE/core/src/test/kotlin"
MAIN_CLASS="com.hobochocolate.weatherornot.core.ParityTest"

find_kotlinc() {
  if command -v kotlinc >/dev/null 2>&1; then
    command -v kotlinc
    return 0
  fi
  if [ -n "${KOTLIN_HOME:-}" ] && [ -x "$KOTLIN_HOME/bin/kotlinc" ]; then
    echo "$KOTLIN_HOME/bin/kotlinc"
    return 0
  fi
  # Android Studio and IntelliJ bundle one.
  for base in "$HOME/android-studio" /opt/android-studio \
              /usr/local/android-studio "$HOME/.local/share/JetBrains"/*; do
    candidate="$base/plugins/Kotlin/kotlinc/bin/kotlinc"
    [ -x "$candidate" ] && { echo "$candidate"; return 0; }
  done
  return 1
}

via_gradle() {
  cd "$HERE"
  if [ -x ./gradlew ]; then
    echo "no kotlinc found - using ./gradlew"
    exec ./gradlew --console=plain --max-workers=1 :core:parity
  fi
  if command -v gradle >/dev/null 2>&1; then
    echo "no kotlinc found - using gradle"
    exec gradle --console=plain --max-workers=1 :core:parity
  fi
  cat >&2 <<'MSG'
Found neither a Kotlin compiler nor Gradle.

Pick whichever is least bother:
  sudo snap install --classic kotlin        # Linux Mint / Ubuntu
  sdk install kotlin                        # if you use SDKMAN

Android Studio also ships one; point KOTLIN_HOME at its
plugins/Kotlin/kotlinc directory and run this again.
MSG
  exit 1
}

KOTLINC="$(find_kotlinc)" || via_gradle

echo "compiler: $KOTLINC"
rm -rf "$OUT"
mkdir -p "$OUT"

echo "compiling core + conformance suite ..."
"$KOTLINC" -nowarn -d "$OUT" \
  "$MAIN"/com/hobochocolate/weatherornot/core/*.kt \
  "$TEST"/com/hobochocolate/weatherornot/core/*.kt

STDLIB="$(dirname "$(dirname "$KOTLINC")")/lib/kotlin-stdlib.jar"
echo "running ..."
echo
java -cp "$OUT:$STDLIB" "$MAIN_CLASS"
