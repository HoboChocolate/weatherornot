#!/bin/sh
#
# Run the Kotlin conformance suite against the Python's answers.
#
#     ./run-parity.sh
#
# :core is a plain Kotlin library - no Android in it at all - so this
# needs a JDK and Gradle and nothing else. No SDK, no emulator.
#
# --configure-on-demand keeps it that way: without it Gradle configures
# :app too, which means downloading the Android plugin before it will run
# a test that has nothing to do with Android.
set -e

cd "$(dirname "$0")"

if [ -x ./gradlew ]; then
    GRADLE=./gradlew
elif command -v gradle >/dev/null 2>&1; then
    GRADLE=gradle
else
    cat <<'MSG'
Found neither the Gradle wrapper nor Gradle on the PATH.

Easiest fix, if you have Android Studio: open the `android` folder in it
once and let it sync. That writes the wrapper, and after that ./gradlew
works from the command line.

Otherwise, install Gradle 9.6 or newer:

    sudo apt install gradle          # may be older than 9.6
    # or, for a current one:
    #   https://gradle.org/releases/ -> unzip -> add its bin/ to PATH

A JDK 17 or newer is needed either way:

    sudo apt install openjdk-21-jdk
MSG
    exit 1
fi

exec "$GRADLE" --console=plain --configure-on-demand :core:parity "$@"
