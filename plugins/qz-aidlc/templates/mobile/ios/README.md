# __NAME__

The Refund Desk on iPhone, in SwiftUI with one Objective-C class: ask the desk about an order as support, and answer the
refunds that wait as an approver. The app is a client of the desk's HTTP interface (the crew starter, `crewai-a2a`):
it holds no key and calls no model, and the desk's own guards decide.

Made with the QualiZeal AI-DLC Studio (`qz build mobile ios`). __VERIFIED__

## Run it

```sh
cd DeskKit && swift test             # the client and the screen's state: on a Mac, or on Linux with Swift 6
brew install xcodegen && xcodegen    # then open RefundDesk.xcodeproj in Xcode and run it on a simulator
```

Start a desk first: in the crew project, `uv run python -m agent.server`. The simulator reaches it at
`http://127.0.0.1:8080` (the `DESK_URL` build setting); a phone needs an address it can reach, over https.

## What is in it

| Part | Where |
|---|---|
| The client of the desk's interface, and the screen's state (`@Observable`), with no UI framework in them | `DeskKit/Sources/DeskKit/` |
| A fake desk with the real desk's replies, for the tests and the UI tests | `DeskKit/Sources/DeskKitTesting/` |
| The screen (SwiftUI), and who is asking (the identity provider's token in a release build) | `App/` |
| Money as the desk writes it, in Objective-C, called from Swift through the bridging header | `App/QZAmountFormatter.m` |
| Story RD-14: 6 acceptance criteria, 8 test cases | `tests/qz/RD-14.json` |
| The tests: DeskKit (XCTest, one per case), the Objective-C formatter, and the UI on a simulator (XCUITest) | `DeskKit/Tests/`, `AppTests/`, `AppUITests/` |
| CI: DeskKit, the checks and the package on Linux for every pull request; the app on a Mac on main | `.github/workflows/ci.yml` |

## Test it, and package the evidence

```sh
(cd DeskKit && swift test --parallel --xunit-output ../reports/deskkit.xml)
python3 .claude/qz/scripts/qz.py test check --file tests/qz/RD-14.json
python3 .claude/qz/scripts/qz.py test pack --cases tests/qz --junit reports/deskkit.xml --out reports/suite --name "RD-14 on iOS"
python3 .claude/qz/scripts/qz.py mobile check .
```

## Before it reaches people

- Sign people in with the client's identity provider (AppAuth with PKCE) and return the token from
  `Config.accessToken`; keep it in the Keychain. The desk checks it.
- Set `DESK_URL` to the desk over https. Release builds never send a demo user, and the fake desk is in debug builds
  only.
- Signing certificates and provisioning profiles stay out of the repository; the team's pipeline holds them.
