// The Kotlin plugins load once, here, for every module. The Android plugin is declared by the app module alone, so a
// machine with no Android SDK builds and tests the core module without downloading it.
plugins {
    alias(libs.plugins.kotlin.jvm) apply false
    alias(libs.plugins.kotlin.serialization) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
