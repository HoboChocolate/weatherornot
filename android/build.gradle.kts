// Deliberately empty of plugin declarations.
//
// Each module brings its own, with the version from gradle/libs.versions.toml.
// Declaring the Android plugin up here - even with `apply false` - makes
// Gradle resolve it before it can configure anything at all, which means
// :core, a plain Kotlin library with no Android in it, could no longer be
// built or tested without the Android toolchain present. Keeping this file
// empty is what lets `gradle :core:parity` run anywhere.
