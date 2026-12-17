pluginManagement {
    repositories {
        google()
        // Maven Central, by its CDN hostname. Gradle's mavenCentral()
        // shorthand resolves to repo.maven.apache.org, which some networks
        // do not allow through; this is the same artifacts either way.
        maven { url = uri("https://repo1.maven.org/maven2") }
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        google()
        maven { url = uri("https://repo1.maven.org/maven2") }
        mavenCentral()
    }
}

rootProject.name = "weatherornot"

include(":core")
include(":app")

// :core stays a plain Kotlin/JVM library on purpose - it has no Android
// dependency, so its 830 conformance checks run on any JVM in a couple of
// seconds rather than needing an emulator. Everything that can be decided
// without a screen lives down there: the rules, the engine, the settings
// file, and the schedule the app is told to set.
