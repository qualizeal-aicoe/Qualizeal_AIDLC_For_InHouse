// The Kotlin and Android plugins load once, here, for every module, so they share one class loader: the Android
// plugin's built-in Kotlin creates the Kotlin plugin's Android target, which needs the Android plugin's classes, and it
// fails to apply when the Android plugin is declared only in the app module. Declared here, it is applied by the app
// module alone: a machine with no Android SDK downloads it but builds and tests the core module without the SDK.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.jvm) apply false
    alias(libs.plugins.kotlin.serialization) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
