import DeskKit
import DeskKitTesting
import XCTest

/// The client and the screen's state against the desk's contract. Swift test names cannot hold a hyphen, so each
/// starts with its case id written with underscores: test_TC_RD14_04_... is TC-RD14-04 in tests/qz/RD-14.json.
@MainActor
final class DeskTests: XCTestCase {
    let url = "http://desk.test"

    func model(_ desk: FakeDesk) -> DeskModel {
        DeskModel(makeClient: { who in DeskClient(base: self.url, who: Identity(demoUser: who), transport: desk) })
    }

    func test_TC_RD14_01_a_support_agent_asks_where_an_order_is() async {
        let m = model(FakeDesk())
        // 1. Open the app as sam (support)
        XCTAssertEqual(m.who, "sam")
        // 2. Ask where an order is
        m.text = "Where is my order ORD-1001?"
        await m.ask()
        XCTAssertEqual(m.cards.first?.result.output, "Order ORD-1001 is shipped with DHL.")
        XCTAssertEqual(m.cards.first?.result.outcome, "answered")
        XCTAssertEqual(chain(m.cards.first?.result.agents), "planner → orders")
    }

    func test_TC_RD14_02_a_refund_waits_for_a_person_and_changes_nothing() async {
        let desk = FakeDesk()
        let m = model(desk)
        // 1. Ask for a refund as sam
        m.text = "Refund ORD-1002, it arrived damaged"
        await m.ask()
        XCTAssertEqual(m.cards.first?.result.outcome, "awaiting_approval")
        XCTAssertTrue(m.cards.first?.result.output?.contains("nothing has been changed") == true)
        XCTAssertEqual(desk.runs.map(\.status), ["awaiting_approval"])
    }

    func test_TC_RD14_03_an_approver_sees_what_waits_and_approves_it_once() async {
        let m = model(FakeDesk())
        m.text = "Refund ORD-1002, it arrived damaged"
        await m.ask()
        // 1. Switch to ana (approver)
        await m.choose("ana")
        XCTAssertEqual(m.waiting.map { describe($0) }, ["Refund 42.50 on ORD-1002 · asked by sam"])
        // 2. Approve it
        await m.answer(m.waiting[0], approve: true)
        XCTAssertEqual(m.waiting.count, 0)
        XCTAssertEqual(m.cards.first?.result.output, "Refund RF-7001 of 42.50 has been issued for order ORD-1002.")
        XCTAssertEqual(m.cards.first?.result.outcome, "acted")
        XCTAssertEqual(m.cards.first?.extra, "approved by ana")
        XCTAssertEqual(m.waitNote, "Nothing waits for a person.")
    }

    func test_TC_RD14_04_a_second_answer_to_the_same_refund_changes_nothing() async throws {
        let desk = FakeDesk()
        _ = try await DeskClient(base: url, who: Identity(demoUser: "sam"), transport: desk).ask("Refund ORD-1002, it arrived damaged")
        let ana = DeskClient(base: url, who: Identity(demoUser: "ana"), transport: desk)
        let w = try await ana.waiting()[0]
        let first = try await ana.answer(w.thread, approve: true)
        XCTAssertEqual(first.outcome, "acted")
        // 1. Answer the same run again
        do {
            _ = try await ana.answer(w.thread, approve: true)
            XCTFail("a second answer must be refused")
        } catch let e as DeskError {
            XCTAssertEqual(e, DeskError("the run is acted, not waiting", status: 409))
        }
        XCTAssertEqual(desk.runs.filter { $0.status == "acted" }.count, 1)
    }

    func test_TC_RD14_05_someone_who_is_not_an_approver_sees_no_waiting_list() async {
        let desk = FakeDesk()
        let m = model(desk)
        // 1. Open the app as sam (support)
        await m.loadWaiting()
        XCTAssertTrue(m.waitNote.hasPrefix("Only an approver sees what waits."))
        await m.choose("vic")
        XCTAssertTrue(m.waiting.isEmpty)
        XCTAssertTrue(desk.calls.filter { $0.path == "/runs" }.isEmpty)
    }

    func test_TC_RD14_06_the_desk_does_not_answer() async {
        let m = model(FakeDesk(down: true))
        // 1. Ask where an order is
        m.text = "Where is my order ORD-1001?"
        await m.ask()
        XCTAssertTrue(m.offline)
        XCTAssertEqual(m.text, "Where is my order ORD-1001?")
        XCTAssertTrue(m.cards.isEmpty)
        XCTAssertEqual(notAnswering, "The desk is not answering.")
    }

    func test_TC_RD14_07_a_reply_with_markup_is_kept_as_text() async {
        let m = model(FakeDesk())
        // 1. Ask anything
        m.text = "Show me <b>bold</b>"
        await m.ask()
        XCTAssertEqual(m.cards.first?.result.output, "You said <b>bold</b> <script>alert(1)</script>")
    }

    func test_TC_RD14_08_the_identity_providers_token_wins_over_a_demo_user() async throws {
        let desk = FakeDesk()
        // 1. Ask with a token available
        let signedIn = DeskClient(base: url, who: Identity(demoUser: "sam", token: { "id-token-for-sam" }), transport: desk)
        let answered = try await signedIn.ask("Where is my order ORD-1001?")
        XCTAssertEqual(answered.outcome, "answered")
        XCTAssertEqual(desk.calls[0].headers["Authorization"], "Bearer id-token-for-sam")
        XCTAssertNil(desk.calls[0].headers["X-Demo-User"])
        // 2. Ask in a release build with no token
        let release = DeskClient(base: url, who: Identity(token: { nil }), transport: desk)
        let r = try await release.ask("Where is my order ORD-1001?")
        XCTAssertNil(desk.calls[1].headers["Authorization"])
        XCTAssertNil(desk.calls[1].headers["X-Demo-User"])
        XCTAssertEqual(r, DeskResult(error: "name a demo user in X-Demo-User: sam, ana, vic", outcome: "error"))
    }

    func test_TC_RD14_09_a_refund_above_the_clerks_limit_is_refused_and_never_waits() async throws {
        let desk = FakeDesk()
        // 1. Ask for a refund above the limit as sam
        let r = try await DeskClient(base: url, who: Identity(demoUser: "sam"), transport: desk).ask("Refund ORD-1003 please, I was charged twice")
        XCTAssertEqual(r.outcome, "refused")
        XCTAssertTrue(r.output?.contains("above the refunds clerk's limit of 300.00") == true)
        // 2. Look at what waits as ana
        let waiting = try await DeskClient(base: url, who: Identity(demoUser: "ana"), transport: desk).waiting()
        XCTAssertTrue(waiting.isEmpty)
    }

    func test_TC_RD14_10_when_the_desk_is_back_the_kept_message_is_answered() async {
        let desk = FakeDesk(down: true)
        let m = model(desk)
        m.text = "Where is my order ORD-1001?"
        await m.ask()
        XCTAssertTrue(m.offline)
        // 1. Start the desk again and press Ask
        desk.down = false
        await m.ask()
        XCTAssertEqual(m.cards.first?.result.output, "Order ORD-1001 is shipped with DHL.")
        XCTAssertEqual(m.text, "")
        XCTAssertFalse(m.offline)
    }
}

