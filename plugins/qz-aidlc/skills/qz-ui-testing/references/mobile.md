# Mobile testing: levels, devices and evidence

For `qz-mobile-tester`. The Studio's three mobile apps (`qz build mobile ...`) automate story RD-14's ten cases this way.

## One case, the lowest level that proves it

| Level | Android | iOS | React Native | Proves |
|---|---|---|---|---|
| Client and state | JUnit on the JVM (`core/`) | XCTest in the Swift package (`swift test`, Linux too) | Jest | The interface's contract, identity headers, errors |
| Screen | Robolectric with Compose (`createComposeRule`) | XCTest on the `@Observable` model; XCUITest for layout | Testing Library | What a person sees and does, against a fake desk |
| Device | Espresso, or Maestro on an emulator | XCUITest on a simulator, or Maestro | Maestro | Launch, real input, the platform's own behaviour |
| Contract | One test against a running agent | same | same | The fake desk still matches the real one |

Most cases belong at the first two levels: fast, deterministic, run on every pull request. A device run proves what
only a device can (permissions, keyboard, deep links, rotation, the app being killed) and runs on main or by hand.

## Naming and steps

Each test's name starts with its case id: `TC-RD14-03 An approver...` in Jest and Kotlin (backticks), and
`test_TC_RD14_03_...` in Swift, which cannot hold a hyphen. `qz test pack` reads either. Each step is a comment,
`// 2. Approve it`, matching the case's step. One test per case per level; a case covered at two levels fails if
either fails.

## The device matrix

Do not test every device. Pairwise over: OS version (oldest supported, newest), form factor (small phone, large phone,
tablet), locale (English, one right-to-left, one with a comma decimal), theme (light, dark), text size (default,
largest). `qz test technique pairwise` gives the rows.

## Heuristics only a phone has

- Interruptions: a call, a notification, the app sent to the background and back mid-request.
- Network: offline, then back (the typed message kept and answered); slow; captive portal.
- Lifecycle: rotation, the process killed and restored; nothing typed is lost.
- Permissions: denied, then granted from settings.
- Input: the keyboard covers the field; paste; emoji; very long text.
- Accessibility: TalkBack and VoiceOver read every control with a label; largest text still fits.
- The AI notice stays on screen; replies with markup show as characters.

## Evidence

- JUnit from every runner: Gradle (`build/test-results/<task>/`), `swift test --parallel --xunit-output`,
  `jest-junit`, `xcbeautify --report junit`, `maestro test --format junit`.
- Screenshots for device steps: Maestro `takeScreenshot: TC-RD14-01-step-2`, XCUITest `XCTAttachment`, kept with
  the run.
- `qz test pack --cases tests/qz --junit <file or folder> [--junit ...]` writes one package: each criterion with its
  cases, each case with its result, time and the test that ran it.

## Flaky means broken

No sleeps: wait for the state (`findBy...`, `waitUntil`, `waitForExistence`). A test that fails once in twenty is
quarantined with an issue and its owner, never retried until green.
