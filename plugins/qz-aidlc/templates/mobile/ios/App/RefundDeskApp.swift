import DeskKit
import SwiftUI
#if DEBUG
import DeskKitTesting
#endif

@main
struct RefundDeskApp: App {
    @State private var model = DeskModel(makeClient: { who in
        DeskClient(base: Config.deskURL, who: Config.identity(for: who), transport: Config.transport())
    })

    var body: some Scene {
        WindowGroup { DeskView(model: model, demo: Config.demo) }
    }
}

/// Where the desk is, and who is asking. The app holds no key and calls no model. A release build sends only the
/// identity provider's token (AppAuth with PKCE, kept in the Keychain); demo users exist in a debug build only, and
/// the desk refuses them in production.
enum Config {
    static var deskURL: String {
        ProcessInfo.processInfo.environment["DESK_URL"] ?? (Bundle.main.object(forInfoDictionaryKey: "DeskURL") as? String) ?? "http://127.0.0.1:8080"
    }

    /// Production: return the signed-in person's access token from the client's identity provider.
    static let accessToken: @Sendable () async -> String? = { nil }

    static func identity(for who: String) -> Identity {
        demo ? Identity(demoUser: who, token: accessToken) : Identity(token: accessToken)
    }

    #if DEBUG
    static let demo = true
    /// The UI tests start the app with -qz-fake-desk (or -qz-desk-down), so they need no desk running.
    static let fake = FakeDesk(down: ProcessInfo.processInfo.arguments.contains("-qz-desk-down"))
    static func transport() -> any Transport {
        let args = ProcessInfo.processInfo.arguments
        return args.contains("-qz-fake-desk") || args.contains("-qz-desk-down") ? fake : URLSessionTransport()
    }
    #else
    static let demo = false
    static func transport() -> any Transport { URLSessionTransport() }
    #endif
}
