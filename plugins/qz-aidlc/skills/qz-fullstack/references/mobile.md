# Mobile: Android, iOS and React Native

For `qz-mobile-developer` and anyone changing a mobile app. The Studio's three apps (`qz build mobile react-native |
android | ios`) are working examples of everything below: the Refund Desk on a phone, a client of an agent's HTTP
interface, with story RD-14's cases and tests named by case.

## The rules every app keeps

`qz mobile check .` enforces the first seven; CI runs it on every pull request.

1. **A client, never an agent.** The app calls the agent's interface (`POST /ask`, `GET /runs`, approve or decline).
   The agent's guards, limits, approvals and audit decide; the app only shows what they decided.
2. **No key in the app.** Anything shipped in an app can be read out of it. No model, provider, cloud or signing key;
   no keystore, `.p12`, `.p8`, provisioning profile, `google-services.json` or `GoogleService-Info.plist` in the source.
3. **No model SDK and no provider host.** No Anthropic, OpenAI, Gemini, Mistral, Cohere or LangChain package; no call to
   their APIs. A model call from a phone has no gateway, no budget, no guard and no audit.
4. **The AI notice on screen**, word for word: "You're chatting with an AI assistant, not a person." (EU AI Act,
   Article 50). It stays visible while replies are.
5. **Replies as plain text.** React Native `<Text>`; Compose `Text`; SwiftUI `Text(verbatim:)` or `Text(String)`, never
   a string literal with Markdown. No web view, `dangerouslySetInnerHTML`, `Html.fromHtml` or `AttributedString(markdown:)`.
6. **Nothing logged that a person typed**, nor a reply or a token, in debug or release.
7. **https outside a laptop.** Android: `network_security_config.xml` refuses cleartext in `src/main`, allows only
   `10.0.2.2`, `localhost` and `127.0.0.1` in `src/debug`. iOS: App Transport Security on, `NSAllowsLocalNetworking`
   only. Expo: never `usesCleartextTraffic`.
8. **Who is asking comes from the identity provider**: OAuth 2.0 with PKCE (AppAuth on Android and iOS,
   expo-auth-session in React Native), the token in the Keychain or Android Keystore (expo-secure-store), sent as
   `Authorization: Bearer`. Demo users (`X-Demo-User`) only in a debug build; the agent refuses them in production.

## Shape: three layers, two of them testable without a device

| Layer | Android | iOS | React Native |
|---|---|---|---|
| Client of the interface | Kotlin on `HttpURLConnection` in a JVM module (`core/`), kotlinx.serialization | Swift package (`DeskKit`) on `URLSession`, `Codable` | `src/desk.ts`, `fetch` |
| Screen state | `ViewModel` with Compose state, calls on `Dispatchers.IO` | `@Observable @MainActor` model in the package | React state in the screen |
| Screen | Jetpack Compose, Material 3, `testTag` on what tests touch | SwiftUI, `accessibilityIdentifier` | React Native components, `testID` |

The client takes a transport (`Transport`, `fetch`): the app passes the real one, the tests a fake desk with the real
interface's replies. Keep the client and the state free of UI frameworks: then the JVM, `swift test` on Linux and Jest
run them in seconds, on any laptop and in CI.

## Platform notes

**Android (Kotlin, Java).** Gradle with the wrapper pinned to its checksum, a version catalog
(`gradle/libs.versions.toml`), the Android plugin declared at the root beside the Kotlin plugins and applied by the
app module alone, so the core module builds and tests without the SDK. Java and Kotlin mix freely in one module;
keep Java for code the team already has (the Studio's example: `AmountFormat.java`). `minSdk` 26, `targetSdk` 37 and
`compileSdk` 37.1 (`release(37) { minorApiLevel = 1 }`): the Compose and AndroidX versions in the catalog refuse to
build against less; release builds minified with R8.
Screen tests: Robolectric with `createComposeRule()` on the JVM (`./gradlew :app:testDebugUnitTest`); instrumented
Espresso tests only for what needs a real device.

**iOS (Swift, Objective-C).** The project is generated from `project.yml` with XcodeGen, so it is reviewed as text and
never merged by hand. Swift 6 language mode with strict concurrency; `@MainActor` on UI state. Objective-C stays for
code the team already has, called through the bridging header (the example: `QZAmountFormatter`); new code is
Swift. Tests: XCTest in the package (`swift test`), XCTest for Objective-C units in the app's test target, XCUITest
for the screens, with screenshots attached (`XCTAttachment`).

**React Native (TypeScript, JavaScript).** Expo, with the versions its SDK bundles (`npx expo install` picks them);
TypeScript strict. `EXPO_PUBLIC_*` variables are compiled into the app: never a secret in one. Tests: Jest with
`jest-expo` and Testing Library (`await render(...)`, `await fireEvent...` in version 14), `jest-junit` for the report.
Device flows in Maestro YAML.

## Release

Store builds, signing and provisioning live in the team's pipeline (EAS Build, Fastlane, Xcode Cloud or their CI) with
the keys in its secret store. The repository holds the build configuration only. Version names follow the release;
crash reporting and analytics collect no message text.

## Done, for a mobile change

- [ ] A failing test first, named by its case id; the case exists in `tests/qz/` and `qz test check` reads READY.
- [ ] The platform's tests pass here where they can run, and the rest is named as CI-only or device-only.
- [ ] `qz mobile check .` passes.
- [ ] Accessibility: every control has a label, targets are at least 44 by 44 points (48 dp), text scales.
- [ ] No new permission, SDK or network host without saying why in the pull request.
