#!/usr/bin/env bash
#
# Check the Kotlin port against the Python reference answers.
#
# Needs a Kotlin compiler and nothing else - no Gradle, no network, no
# dependency resolution. If you have Android Studio, it ships one.
#
#   ./run-parity.sh
#
# To regenerate the answers after changing a rule:
#   python3 ../tools/make_parity_vectors.py

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/build/parity"
MAIN="$HERE/core/src/main/kotlin"
TEST="$HERE/core/src/test/kotlin"

find_kotlinc() {
  if command -v kotlinc >/dev/null 2>&1; then
    command -v kotlinc
    return
  fi
  if [ -n "${KOTLIN_HOME:-}" ] && [ -x "$KOTLIN_HOME/bin/kotlinc" ]; then
    echo "$KOTLIN_HOME/bin/kotlinc"
    return
  fi
  # Android Studio and IntelliJ bundle one.
  for base in "$HOME/android-studio" /opt/android-studio \
              /usr/local/android-studio "$HOME/.local/share/JetBrains"/*; do
    candidate="$base/plugins/Kotlin/kotlinc/bin/kotlinc"
    [ -x "$candidate" ] && { echo "$candidate"; return; }
  done
  return 1
}

if ! KOTLINC="$(find_kotlinc)"; then
  cat >&2 <<'MSG'
No Kotlin compiler found.

Pick whichever is least bother:

  sudo snap install --classic kotlin        # Linux Mint / Ubuntu
  sdk install kotlin                        # if you use SDKMAN
  ./gradlew :core:parity                    # if you'd rather let Gradle fetch it

Android Studio also ships one; set KOTLIN_HOME to its
plugins/Kotlin/kotlinc directory and run this again.
MSG
  exit 1
fi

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
java -cp "$OUT:$STDLIB" com.hobochocolate.weatherornot.core.ParityTest
