import DeskKit
import Foundation

/// A fake Refund Desk with the replies the desk's HTTP interface gives (agent/server.py in the crew starter), so the
/// client, the model and the UI tests run with no desk. Every request is kept, with its headers.
public final class FakeDesk: Transport, @unchecked Sendable {
    public struct Call: Sendable { public let method: String; public let path: String; public let headers: [String: String] }
    public struct Run: Sendable { public let thread: String; public let askedBy: String; public var status: String }

    private let lock = NSLock()
    private var _down: Bool
    /// Stop or start the fake desk, as a test stops the real one.
    public var down: Bool {
        get { lock.withLock { _down } }
        set { lock.withLock { _down = newValue } }
    }
    private var n = 0
    public private(set) var calls: [Call] = []
    public private(set) var runs: [Run] = []

    public init(down: Bool = false) { self._down = down }

    private func reply(_ status: Int, _ json: String) -> Reply { Reply(status: status, body: Data(json.utf8)) }

    private func quoted(_ s: String) -> String { String(data: try! JSONEncoder().encode(s), encoding: .utf8)! }

    public func send(method: String, url: String, headers: [String: String], body: Data?) async throws -> Reply {
        try lock.withLock { try handle(method: method, url: url, headers: headers, body: body) }
    }

    private func handle(method: String, url: String, headers: [String: String], body: Data?) throws -> Reply {
        let path = url.replacingOccurrences(of: #"^https?://[^/]+"#, with: "", options: .regularExpression)
        calls.append(Call(method: method, path: path, headers: headers))
        if _down { throw URLError(.cannotConnectToHost) }
        let user = headers["Authorization"].map { "token:" + $0.replacingOccurrences(of: "Bearer ", with: "") } ?? headers["X-Demo-User"]
        if path == "/health" { return reply(200, #"{"ok": true, "waiting": \#(runs.filter { $0.status == "awaiting_approval" }.count)}"#) }
        guard let user else { return reply(401, #"{"error": "name a demo user in X-Demo-User: sam, ana, vic"}"#) }
        if path == "/ask" {
            let message = (try? JSONDecoder().decode([String: String].self, from: body ?? Data()))?["message"] ?? ""
            n += 1
            let thread = "t" + String(format: "%011d", n)
            if message.range(of: "refund", options: .caseInsensitive) != nil, message.contains("ORD-1003") {
                return reply(200, #"{"output": "I have not done it: 310.00 is above the refunds clerk's limit of 300.00; a person in finance handles it.", "outcome": "refused", "agents": [{"agent": "planner"}, {"agent": "refunds"}], "thread_id": "\#(thread)"}"#)
            }
            if message.range(of: "refund", options: .caseInsensitive) != nil {
                runs.append(Run(thread: thread, askedBy: user, status: "awaiting_approval"))
                return reply(202, #"{"output": "This needs approval from a person before it can go ahead: issue_refund. It is waiting; nothing has been changed.", "outcome": "awaiting_approval", "agents": [{"agent": "planner"}, {"agent": "refunds"}], "thread_id": "\#(thread)"}"#)
            }
            if message.contains("<") {
                return reply(200, #"{"output": "You said <b>bold</b> <script>alert(1)</script>", "outcome": "answered", "agents": [{"agent": "planner"}], "thread_id": "\#(thread)"}"#)
            }
            return reply(200, #"{"output": "Order ORD-1001 is shipped with DHL.", "outcome": "answered", "agents": [{"agent": "planner"}, {"agent": "orders"}, {"agent": "orders"}], "thread_id": "\#(thread)"}"#)
        }
        if path == "/runs" {
            guard user == "ana" else { return reply(403, #"{"error": "only an approver sees what waits"}"#) }
            let items = runs.filter { $0.status == "awaiting_approval" }.map {
                #"{"thread": "\#($0.thread)", "asked_by": \#(quoted($0.askedBy)), "role": "support", "waiting_for": [{"name": "issue_refund", "args": {"order_id": "ORD-1002", "amount": 42.5}}]}"#
            }
            return reply(200, #"{"waiting": [\#(items.joined(separator: ","))]}"#)
        }
        let parts = path.split(separator: "/")
        guard parts.count == 3, parts[0] == "runs", ["approve", "decline"].contains(String(parts[2])),
              let i = runs.firstIndex(where: { $0.thread == String(parts[1]) }) else { return reply(404, #"{"error": "no such run"}"#) }
        guard user == "ana" else { return reply(403, #"{"error": "only an approver may answer a waiting action"}"#) }
        guard runs[i].askedBy != user else { return reply(403, #"{"error": "nobody approves a request they made: ask another approver"}"#) }
        guard runs[i].status == "awaiting_approval" else { return reply(409, #"{"error": "the run is \#(runs[i].status), not waiting", "answered_by": "ana"}"#) }
        let approve = parts[2] == "approve"
        runs[i].status = approve ? "acted" : "declined"
        return approve
            ? reply(200, #"{"output": "Refund RF-7001 of 42.50 has been issued for order ORD-1002.", "outcome": "acted", "answered_by": "\#(user)", "agents": [{"agent": "planner"}, {"agent": "refunds"}]}"#)
            : reply(200, #"{"output": "The refund for order ORD-1002 was not issued: a person declined it.", "outcome": "declined", "answered_by": "\#(user)", "agents": [{"agent": "planner"}, {"agent": "refunds"}]}"#)
    }
}
