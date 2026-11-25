# __NAME__

The Refund Desk on Android, in Kotlin with Jetpack Compose and one Java class: ask the desk about an order as support,
and answer the refunds that wait as an approver. The app is a client of the desk's HTTP interface (the crew starter,
`crewai-a2a`): it holds no key and calls no model, and the desk's own guards decide.

Made with the QualiZeal AI-DLC Studio (`qz build mobile android`). __VERIFIED__

## Run it

```sh
./gradlew :core:test                       # the client's tests, on any JDK 17 or later
./gradlew :app:testDebugUnitTest           # the screen's tests on the JVM (Robolectric): needs the Android SDK
./gradlew :app:installDebug                # on an emulator or a phone, with a desk running on this computer
```

Open the folder in Android Studio to run it with a click. Start a desk first: in the crew project,
`uv run python -m agent.server`. The emulator reaches it at `http://10.0.2.2:8080`; a phone over USB with
`adb reverse tcp:8080 tcp:8080` and `-PdeskUrl=http://127.0.0.1:8080`. Without the Android SDK, the build includes
only the core module, so its tests still run.

## What is in it

| Part | Where |
|---|---|
| The client of the desk's interface, on `HttpURLConnection` (no HTTP library) | `core/src/main/kotlin/.../DeskClient.kt` |
| Money as the desk writes it, in Java | `core/src/main/java/.../AmountFormat.java` |
| A fake desk with the real desk's replies, shared by both modules' tests | `core/src/testFixtures/` |
| The screen (Compose), its state, and who is asking (the identity provider's token in a release build) | `app/src/main/kotlin/` |
| https only in release; plain http only to this computer in debug | `app/src/*/res/xml/network_security_config.xml` |
| Story RD-14: 6 acceptance criteria, 8 test cases | `tests/qz/RD-14.json` |
| The tests: the client (JUnit) and the screen (Robolectric), one per case | `core/src/test/`, `app/src/test/` |
| CI: the tests, a debug build, the mobile checks, the test package | `.github/workflows/ci.yml` |

## Test it, and package the evidence

```sh
./gradlew :core:test :app:testDebugUnitTest
python3 .claude/qz/scripts/qz.py test check --file tests/qz/RD-14.json
python3 .claude/qz/scripts/qz.py test pack --cases tests/qz --junit core/build/test-results/test --junit app/build/test-results/testDebugUnitTest --out reports/suite --name "RD-14 on Android"
python3 .claude/qz/scripts/qz.py mobile check .
```

## Before it reaches people

- Sign people in with the client's identity provider (AppAuth for Android with PKCE) and return the token from
  `accessToken()`; keep it in the Android Keystore. The desk checks it.
- Build with `-PdeskUrl=https://...`; release builds refuse plain http and never send a demo user.
- Signing keys and `google-services.json` stay out of the repository; the team's pipeline holds them.
