pluginManagement {
    repositories {
        // Maven Central, by its CDN hostname. Gradle's mavenCentral()
        // shorthand resolves to repo.maven.apache.org, which some networks
        // do not allow through; this is the same artifacts either way.
        maven { url = uri("https://repo1.maven.org/maven2") }
        mavenCentral()
        google()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        maven { url = uri("https://repo1.maven.org/maven2") }
        mavenCentral()
        google()
    }
}

rootProject.name = "weatherornot"

include(":core")

// The Android app module will be added here as :app once there is one.
// :core stays a plain Kotlin/JVM library on purpose - it has no Android
// dependency, so its tests run on any JVM in a second rather than needing
// an emulator.
