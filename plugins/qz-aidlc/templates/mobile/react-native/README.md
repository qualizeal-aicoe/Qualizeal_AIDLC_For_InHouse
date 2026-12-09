# __NAME__

The Refund Desk on a phone, in React Native with Expo and TypeScript: ask the desk about an order as support, and
answer the refunds that wait as an approver. The app is a client of the desk's HTTP interface (the crew starter,
`crewai-a2a`): it holds no key and calls no model, and the desk's own guards decide.

Made with the QualiZeal AI-DLC Studio (`qz build mobile react-native`). __VERIFIED__

## Run it

```sh
npm ci
npm test                      # the unit and screen tests, one per case in tests/qz/RD-14.json
npx expo start                # then a for Android, i for iOS, or scan the code with Expo Go
```

Start a desk first: in the crew project, `uv run python -m agent.server` (http://127.0.0.1:8080). The Android emulator
reaches it at `http://10.0.2.2:8080` and the iOS simulator at `http://127.0.0.1:8080`; a phone needs
`EXPO_PUBLIC_DESK_URL` set to an address it can reach. Demo users (sam, ana, vic) work only in a debug build and only
against a desk started for a laptop.

## What is in it

| Part | Where |
|---|---|
| The client of the desk's interface: ask, what waits, approve or decline, health | `src/desk.ts` |
| The screen: who is asking (debug only), the AI notice, the request, the results, what waits | `src/DeskScreen.tsx` |
| Where the desk is, and who is asking (the identity provider's token in a release build) | `src/config.ts` |
| Story RD-14: 6 acceptance criteria, 8 test cases | `tests/qz/RD-14.json` |
| The tests, against a fake desk with the real desk's replies (Jest and Testing Library) | `__tests__/` |
| Device flows for a running desk (Maestro) | `maestro/` |
| CI: types, tests with a JUnit report, the mobile checks, the test package | `.github/workflows/ci.yml` |
| The flows on an Android emulator, by hand, against the desk named in `DESK_URL` | `.github/workflows/e2e-android.yml` |

## Test it, and package the evidence

```sh
npm run test:ci                                    # writes reports/junit.xml
python3 .claude/qz/scripts/qz.py test check --file tests/qz/RD-14.json
python3 .claude/qz/scripts/qz.py test pack --cases tests/qz --junit reports/junit.xml --out reports/suite --name "RD-14 on a phone"
python3 .claude/qz/scripts/qz.py mobile check .
```

`reports/suite/index.html` shows each criterion with its cases, and each case with its steps, result, time and the
test that ran it.

## Before it reaches people

- Sign people in with the client's identity provider (expo-auth-session with PKCE) and return the token from
  `accessToken()` in `src/config.ts`; keep it in the operating system's secure storage. The desk checks it.
- Point `EXPO_PUBLIC_DESK_URL` at the desk over https. Release builds never send a demo user.
- Store builds and signing stay with the team's own pipeline (EAS Build or their CI); no signing key goes in this
  repository.
