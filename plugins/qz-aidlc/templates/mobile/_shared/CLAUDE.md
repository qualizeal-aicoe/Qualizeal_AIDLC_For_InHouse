# __NAME__: rules for coding agents

This app is a client of an agent's HTTP interface (the Refund Desk in the crew starter, or any Studio agent starter).
It is not an agent, and it must never become one.

- **No key in the app.** Nothing in this repository or the built app holds a model, provider, cloud or signing key.
  Who is asking comes from the company's identity provider as a bearer token kept by the operating system's secure
  storage (Keychain, Android Keystore); demo users exist only in debug builds. `qz mobile check` fails the build on a
  key, a keystore or a provisioning profile in the source.
- **No model SDK.** The app never calls a model; it asks the agent, whose guards, limits and audit decide. Adding an
  Anthropic, OpenAI or other model SDK fails `qz mobile check`.
- **The AI notice stays on screen**, word for word: "You're chatting with an AI assistant, not a person." Replies are
  shown as plain text: never as HTML, Markdown rendered to views, or a web view.
- **Never log a message, a reply or a token**, not even in debug.
- **Production is https.** Cleartext is allowed only to this computer from an emulator or simulator, in debug.
- **Tests are named by their case.** Each test's name starts with its id in `tests/qz/RD-14.json`, and each step in
  the test is a step in the case. Add or change a case first (`qz test check`), then its test.
- Before calling a change done: __TEST_CMD__, then `python3 .claude/qz/scripts/qz.py mobile check .`.
