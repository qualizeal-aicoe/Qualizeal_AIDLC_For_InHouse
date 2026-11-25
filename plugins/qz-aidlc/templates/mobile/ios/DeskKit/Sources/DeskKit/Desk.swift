import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public let notAnswering = "The desk is not answering."
public let approvers: Set<String> = ["ana"]

public struct Step: Codable, Equatable, Sendable {
    public let agent: String
    public init(agent: String) { self.agent = agent }
}

/// What the desk's HTTP interface sends back. Every text here is data: the screen shows it as text.
public struct DeskResult: Codable, Equatable, Sendable {
    public var output: String?
    public var error: String?
    public var outcome: String?
    public var agents: [Step]?
    public var threadId: String?
    public var answeredBy: String?

    public init(output: String? = nil, error: String? = nil, outcome: String? = nil, agents: [Step]? = nil,
                threadId: String? = nil, answeredBy: String? = nil) {
        (self.output, self.error, self.outcome, self.agents, self.threadId, self.answeredBy) = (output, error, outcome, agents, threadId, answeredBy)
    }

    enum CodingKeys: String, CodingKey {
        case output, error, outcome, agents
        case threadId = "thread_id"
        case answeredBy = "answered_by"
    }
}

public struct Waiting: Codable, Equatable, Sendable {
    public struct Action: Codable, Equatable, Sendable {
        public let name: String
        public let args: [String: Arg]?
    }
    /// An argument the desk sends: a string or a number.
    public enum Arg: Codable, Equatable, Sendable {
        case text(String), number(Double)
        public init(from decoder: Decoder) throws {
            let c = try decoder.singleValueContainer()
            if let d = try? c.decode(Double.self) { self = .number(d) } else { self = .text(try c.decode(String.self)) }
        }
        public func encode(to encoder: Encoder) throws {
            var c = encoder.singleValueContainer()
            switch self { case .text(let s): try c.encode(s); case .number(let d): try c.encode(d) }
        }
    }
    public let thread: String
    public let askedBy: String?
    public let message: String?
    public let waitingFor: [Action]?

    enum CodingKeys: String, CodingKey {
        case thread, message
        case askedBy = "asked_by"
        case waitingFor = "waiting_for"
    }
}

public struct DeskError: Error, Equatable, Sendable {
    public let message: String
    public let status: Int
    public init(_ message: String, status: Int) { (self.message, self.status) = (message, status) }
}

/// Who is asking: the identity provider's token when there is one, else a demo user (debug builds only).
public struct Identity: Sendable {
    public var demoUser: String?
    public var token: @Sendable () async -> String?
    public init(demoUser: String? = nil, token: @escaping @Sendable () async -> String? = { nil }) {
        (self.demoUser, self.token) = (demoUser, token)
    }
}

public struct Reply: Sendable {
    public let status: Int
    public let body: Data
    public init(status: Int, body: Data) { (self.status, self.body) = (status, body) }
}

/// One HTTP exchange. The app uses URLSession; the tests use a fake desk with the real desk's replies.
public protocol Transport: Sendable {
    func send(method: String, url: String, headers: [String: String], body: Data?) async throws -> Reply
}

public struct URLSessionTransport: Transport {
    public init() {}
    public func send(method: String, url: String, headers: [String: String], body: Data?) async throws -> Reply {
        guard let u = URL(string: url) else { throw DeskError(notAnswering, status: 0) }
        var req = URLRequest(url: u, timeoutInterval: 30)
        req.httpMethod = method
        headers.forEach { req.setValue($1, forHTTPHeaderField: $0) }
        req.httpBody = body
        return try await withCheckedThrowingContinuation { cont in
            URLSession.shared.dataTask(with: req) { data, response, error in
                if let error { cont.resume(throwing: error); return }
                cont.resume(returning: Reply(status: (response as? HTTPURLResponse)?.statusCode ?? 0, body: data ?? Data()))
            }.resume()
        }
    }
}

/// The Refund Desk's HTTP interface: ask, see what waits, answer it, and health. The app holds no key and calls no
/// model: the desk's own guards decide.
public struct DeskClient: Sendable {
    let base: String
    let who: Identity
    let transport: any Transport

    public init(base: String, who: Identity, transport: any Transport = URLSessionTransport()) {
        (self.base, self.who, self.transport) = (base, who, transport)
    }

    private struct Problem: Decodable { let error: String? }
    private struct List: Decodable { let waiting: [Waiting]? }

    private func call(_ method: String, _ path: String, body: [String: String]? = nil) async throws -> Reply {
        var headers: [String: String] = [:]
        if body != nil { headers["Content-Type"] = "application/json" }
        if let token = await who.token(), !token.isEmpty { headers["Authorization"] = "Bearer \(token)" }
        else if let demo = who.demoUser { headers["X-Demo-User"] = demo }
        let data = try body.map { try JSONEncoder().encode($0) }
        let url = String(base.reversed().drop(while: { $0 == "/" }).reversed()) + path
        do { return try await transport.send(method: method, url: url, headers: headers, body: data) }
        catch let e as DeskError { throw e }
        catch { throw DeskError(notAnswering, status: 0) }
    }

    private func problem(_ r: Reply) -> String {
        ((try? JSONDecoder().decode(Problem.self, from: r.body))?.error) ?? "The desk answered \(r.status)."
    }

    public func ask(_ message: String) async throws -> DeskResult {
        let r = try await call("POST", "/ask", body: ["message": message])
        if r.status == 200 || r.status == 202 { return try JSONDecoder().decode(DeskResult.self, from: r.body) }
        return DeskResult(error: problem(r), outcome: "error")
    }

    public func waiting() async throws -> [Waiting] {
        let r = try await call("GET", "/runs")
        guard r.status == 200 else { throw DeskError(problem(r), status: r.status) }
        return (try JSONDecoder().decode(List.self, from: r.body)).waiting ?? []
    }

    public func answer(_ thread: String, approve: Bool) async throws -> DeskResult {
        let id = thread.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed.subtracting(CharacterSet(charactersIn: "/"))) ?? thread
        let r = try await call("POST", "/runs/\(id)/\(approve ? "approve" : "decline")")
        guard r.status == 200 else { throw DeskError(problem(r), status: r.status) }
        return try JSONDecoder().decode(DeskResult.self, from: r.body)
    }
}

/// "Refund 42.50 on ORD-1002 · asked by sam": what waits, in words. The app passes its own money formatter (the
/// Objective-C QZAmountFormatter); the default writes two places and a dot.
public func describe(_ w: Waiting, amount format: (Double) -> String = { String(format: "%.2f", $0) }) -> String {
    let p = w.waitingFor?.first
    var what = p?.name.isEmpty == false ? p!.name : "an action"
    if p?.name == "issue_refund" {
        var amount = 0.0, order = "?"
        if case .number(let d)? = p?.args?["amount"] { amount = d }
        if case .text(let s)? = p?.args?["order_id"] { order = s }
        what = "Refund \(format(amount)) on \(order)"
    }
    return "\(what) · asked by \(w.askedBy ?? "?")"
}

/// The agents that handled a request, each once in a row: "planner → orders".
public func chain(_ agents: [Step]?) -> String {
    let names = (agents ?? []).map(\.agent)
    return names.enumerated().filter { $0.offset == 0 || $0.element != names[$0.offset - 1] }.map(\.element).joined(separator: " → ")
}
