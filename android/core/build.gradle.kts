plugins {
    kotlin("jvm")
}

kotlin {
    jvmToolchain(17)
}

sourceSets {
    main { kotlin.srcDirs("src/main/kotlin") }
    test { kotlin.srcDirs("src/test/kotlin") }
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
