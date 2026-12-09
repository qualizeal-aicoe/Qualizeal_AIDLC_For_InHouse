import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// The client of the desk's HTTP interface, in Kotlin with one Java class: plain JVM, so it builds and tests anywhere
// with a JDK, and the app uses it on Android. Its fake desk is a test fixture the app's tests share.
plugins {
    alias(libs.plugins.kotlin.jvm)
    alias(libs.plugins.kotlin.serialization)
    `java-library`
    `java-test-fixtures`
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
kotlin { compilerOptions { jvmTarget = JvmTarget.JVM_17 } }

dependencies {
    implementation(libs.kotlinx.serialization.json)
    testFixturesImplementation(libs.kotlinx.serialization.json)
    testImplementation(libs.kotlin.test.junit)
    testImplementation(libs.junit)
}

tasks.test {
    useJUnit()
    reports.junitXml.required = true
}
