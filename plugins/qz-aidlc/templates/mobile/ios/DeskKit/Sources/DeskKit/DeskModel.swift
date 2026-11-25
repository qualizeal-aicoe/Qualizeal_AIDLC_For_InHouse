import Foundation
import Observation

public struct Card: Identifiable, Equatable, Sendable {
    public let id = UUID()
    public let question: String
    public let result: DeskResult
    public let extra: String?
}

/// The screen's state, with no UI framework in it, so it is tested on Linux as well as on a Mac. Messages and
/// replies are never logged.
@MainActor
@Observable
public final class DeskModel {
    public private(set) var who = "sam"
    public var text = ""
    public private(set) var busy = false
    public private(set) var offline = false
    public private(set) var waitNote = ""
    public private(set) var waiting: [Waiting] = []
    public private(set) var cards: [Card] = []
    public private(set) var errors: [String: String] = [:]
    private let makeClient: (String) -> DeskClient
    private var client: DeskClient

    public var approver: Bool { approvers.contains(who) }

    public init(makeClient: @escaping (String) -> DeskClient) {
        self.makeClient = makeClient
        self.client = makeClient("sam")
    }

    public func choose(_ person: String) async {
        who = person
        client = makeClient(person)
        await loadWaiting()
    }

    public func loadWaiting() async {
        errors = [:]
        guard approver else {
            waiting = []
            waitNote = "Only an approver sees what waits. Ask as ana to answer it."
            return
        }
        waitNote = "Loading…"
        do {
            let list = try await client.waiting()
            offline = false
            waiting = list
            waitNote = list.isEmpty ? "Nothing waits for a person." : "\(list.count) waiting. Nobody answers a request they made."
        } catch let e as DeskError {
            if e.status == 0 { offline = true }
            waitNote = e.message
        } catch {
            waitNote = "Could not load what waits."
        }
    }

    public func ask() async {
        let message = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !message.isEmpty, !busy else { return }
        busy = true
        defer { busy = false }
        do {
            let r = try await client.ask(message)
            offline = false
            cards.insert(Card(question: message, result: r, extra: nil), at: 0)
            text = ""
            if approver { await loadWaiting() }
        } catch let e as DeskError where e.status == 0 {
            offline = true
        } catch {
            cards.insert(Card(question: message, result: DeskResult(error: "\(error)", outcome: "error"), extra: nil), at: 0)
        }
    }

    public func answer(_ w: Waiting, approve: Bool) async {
        do {
            let r = try await client.answer(w.thread, approve: approve)
            cards.insert(Card(question: describe(w), result: r, extra: "\(approve ? "approved" : "declined") by \(r.answeredBy ?? who)"), at: 0)
            await loadWaiting()
        } catch let e as DeskError {
            if e.status == 0 { offline = true }
            errors[w.thread] = e.message
        } catch {
            errors[w.thread] = "The desk did not answer."
        }
    }
}
