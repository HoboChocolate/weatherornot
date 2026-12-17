import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.kotlin.jvm)
}

// Target Java 17 bytecode - what Android's toolchain expects - but compile
// with whatever JDK (17 or newer) happens to be installed. Pinning a
// toolchain instead would make the build fail on a machine that has 21 and
// not 17, which helps nobody.
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

sourceSets {
    main { java.srcDirs("src/main/kotlin") }
    test { java.srcDirs("src/test/kotlin") }
}

/**
 * The conformance suite is a plain main(), not JUnit, so it runs with
 * nothing but the Kotlin compiler. This task is the Gradle way in.
 *
 *     ./gradlew :core:parity
 */
val parity by tasks.registering(JavaExec::class) {
    group = "verification"
    description = "Check the Kotlin against the Python reference answers"
    mainClass.set("com.hobochocolate.weatherornot.core.ParityTest")
    classpath = sourceSets["test"].runtimeClasspath
}

tasks.named("check") {
    dependsOn(parity)
}
