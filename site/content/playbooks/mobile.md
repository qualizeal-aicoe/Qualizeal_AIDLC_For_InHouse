# A mobile app, with its tests

The [Refund Desk](fullstack-demo.md) on a phone, three ways: React Native (TypeScript), Android (Kotlin, with Java)
and iOS (Swift, with Objective-C). Each is a client of the desk's HTTP interface: it holds no key and calls no model,
and the desk's guards, limits and approvals decide. Each carries story RD-14's ten test cases and a test for every
one, named by its case, so the same story is proved the same way on every platform.

Two agents do the work in Claude Code: `qz-mobile-developer` builds and fixes the app, test-first;
`qz-mobile-tester` automates the approved cases at the lowest level that proves them and packages the evidence.

## Create the app

<div class="steps" markdown="1">

### Pick the platform

```term
$ qz build mobile react-native desk-rn --name "Refund Desk"
Created /home/demo/mobile/desk-rn (react-native, com.qualizeal.refunddesk).
  Engineering kit vendored to .claude/qz/ (154 files) for qz test pack and qz mobile check.
```

`android` and `ios` work the same way. `--app-id com.client.desk` sets the bundle or application id.

| Platform | The client of the desk | The screen | Tests here, with no device |
|---|---|---|---|
| `react-native` | `src/desk.ts` | `src/DeskScreen.tsx` | Jest and Testing Library: all ten cases |
| `android` | Kotlin in `core/` (on `HttpURLConnection`), money in Java | Jetpack Compose in `app/` | JUnit on any JDK; Robolectric screen tests with the Android SDK |
| `ios` | Swift in the `DeskKit` package, `@Observable` state | SwiftUI in `App/`, money in Objective-C | `swift test`, on a Mac or on Linux: all ten cases |

### Read the cases

```term
$ python3 .claude/qz/scripts/qz.py test check --file tests/qz/RD-14.json
Test design: READY · 10 cases for 6 criteria · draft 0, reviewed 10, approved 0
```

The first draft of these cases read GAPS: three expected results nobody could see fail, a criterion tested only on
its happy path, two with no positive case. The check named each one; the cases above are the fixed ones.

### Run the tests

=== "React Native"

    ```term
    $ npm ci && npm run test:ci -- --verbose
    PASS __tests__/DeskScreen.test.tsx
      ✓ TC-RD14-01 A support agent asks where an order is
      ✓ TC-RD14-02 A refund waits for a person and changes nothing
      ✓ TC-RD14-03 An approver sees what waits and approves it once
      ✓ TC-RD14-05 Someone who is not an approver sees no waiting list
      ✓ TC-RD14-06 The desk does not answer
      ✓ TC-RD14-07 A reply with markup is shown as text
      ✓ TC-RD14-10 When the desk is back, the kept message is answered
    PASS __tests__/desk.test.ts
      ✓ TC-RD14-04 A second answer to the same refund changes nothing
      ✓ TC-RD14-08 The identity provider's token wins over a demo user
      ✓ TC-RD14-09 A refund above the clerk's limit is refused and never waits
      ✓ the agents are shown once each, in order
    Tests:       11 passed, 11 total
    ```

=== "Android"

    ```term
    $ ./gradlew :core:test
      ✓ AmountFormatTest > amountsHaveTwoPlacesAndADotInEveryLanguage
      ✓ AmountFormatTest > somethingThatIsNotAnAmountIsRefused
      ✓ DeskClientTest > the desk not answering is said plainly
      ✓ DeskClientTest > TC-RD14-09 A refund above the clerk's limit is refused and never waits
      ✓ DeskClientTest > TC-RD14-08 The identity provider's token wins over a demo user
      ✓ DeskClientTest > TC-RD14-04 A second answer to the same refund changes nothing
      ✓ DeskClientTest > the agents are shown once each, in order
    ```

    The screen's seven cases are Robolectric tests in `app/`: `./gradlew :app:testDebugUnitTest`, where the Android
    SDK is installed (Android Studio, or GitHub's runners). Without the SDK the build includes only `core/`.

=== "iOS"

    ```term
    $ cd DeskKit && swift test --parallel --xunit-output ../reports/deskkit.xml
    [1/10] Testing DeskKitTests.DeskTests/test_TC_RD14_01_a_support_agent_asks_where_an_order_is
    [2/10] Testing DeskKitTests.DeskTests/test_TC_RD14_02_a_refund_waits_for_a_person_and_changes_nothing
    [3/10] Testing DeskKitTests.DeskTests/test_TC_RD14_03_an_approver_sees_what_waits_and_approves_it_once
    [4/10] Testing DeskKitTests.DeskTests/test_TC_RD14_04_a_second_answer_to_the_same_refund_changes_nothing
    [5/10] Testing DeskKitTests.DeskTests/test_TC_RD14_05_someone_who_is_not_an_approver_sees_no_waiting_list
    [6/10] Testing DeskKitTests.DeskTests/test_TC_RD14_06_the_desk_does_not_answer
    [7/10] Testing DeskKitTests.DeskTests/test_TC_RD14_07_a_reply_with_markup_is_kept_as_text
    [8/10] Testing DeskKitTests.DeskTests/test_TC_RD14_08_the_identity_providers_token_wins_over_a_demo_user
    [9/10] Testing DeskKitTests.DeskTests/test_TC_RD14_09_a_refund_above_the_clerks_limit_is_refused_and_never_waits
    [10/10] Testing DeskKitTests.DeskTests/test_TC_RD14_10_when_the_desk_is_back_the_kept_message_is_answered
    ```

    Swift test names cannot hold a hyphen, so `test_TC_RD14_01_...` is case TC-RD14-01. The SwiftUI app, the
    Objective-C test and the UI tests need Xcode: `brew install xcodegen`, `xcodegen`, then run the scheme.

### Check the rules, and package the run

```term
$ python3 .claude/qz/scripts/qz.py mobile check .
# Mobile checks: 7 OF 7 MOBILE CHECKS MET
- PASS  No key in the app
- PASS  No signing material in the source
- PASS  No model SDK or provider call
- PASS  The AI notice on screen  (src/DeskScreen.tsx)
- PASS  Replies shown as text
- PASS  No message, reply or token logged
- PASS  https outside a laptop
$ python3 .claude/qz/scripts/qz.py test pack --cases tests/qz --junit reports/junit.xml --out reports/suite --name "RD-14 on a phone"
Test suite PASS: 10/10 cases passed (0 failed, 0 not run) · 6/6 criteria covered and passing · 0/14 steps with evidence
Package: reports/suite/index.html · zip: reports/TestSuite_RD-14_on_a_phone.zip
```

`test pack` reads JUnit from Jest, Gradle, XCTest (`swift test`, `xcbeautify`) and Maestro; give `--junit` once per
report or folder. A case run by two suites fails if either fails.

</div>

## The rules every app keeps

<!-- include: plugins/qz-aidlc/skills/qz-fullstack/references/mobile.md#The rules every app keeps -->

## How the tests are layered

<!-- include: plugins/qz-aidlc/skills/qz-ui-testing/references/mobile.md#One case, the lowest level that proves it -->

## On GitHub

Each app's `ci.yml` runs on every pull request: the tests, the mobile checks and the package. The Android job builds
a debug APK too. The iOS app on a Mac runs on main and by hand (macOS minutes cost ten times as much); its Swift
package runs on Linux on every pull request. `e2e-android.yml` runs the Maestro flows on an emulator by hand, against
the desk named in the repository variable `DESK_URL`.

## What was checked, and what was not

- <span class="pill ok">Run</span> Here, with Studio 1.10.0: React Native on Node 22 (Expo 58, React Native 0.88),
  the type check and 11 tests, all ten cases; Android's core module on JDK 21 with Gradle 9.9.2 and Kotlin 2.4.21, 7
  tests, three of the cases; iOS's package on Linux with Swift 6.4.3, all ten cases; the mobile checks on all three,
  and each failing where it must; the packages.
- <span class="pill warn">Not yet</span> The Android app and its Robolectric screen tests, which need the Android SDK
  (installing it means accepting Google's licence on the machine); GitHub's runners have it, and the Studio's CI runs
  them.
- <span class="pill warn">Not yet</span> The SwiftUI app, its Objective-C test and its UI tests, which need Xcode on a
  Mac: the Studio's CI runs them on a release branch.
- <span class="pill warn">Not run</span> Any app on a phone, an emulator or a simulator, and the Maestro flows. Steps
  with evidence (screenshots) come from those device runs, which is why the packages above show 0 of 14.
