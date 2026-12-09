import XCTest

/// The app on a simulator against the fake desk inside it (launched with -qz-fake-desk). Swift test names cannot hold a
/// hyphen: test_TC_RD14_01_... is TC-RD14-01 in tests/qz/RD-14.json, and each step is the step in the case file.
/// XCUIApplication and its elements belong to the main actor, so in Swift 6 every method that touches them is
/// @MainActor, as in Xcode's own UI test template.
final class DeskUITests: XCTestCase {
    @MainActor var app: XCUIApplication!

    override func setUp() {
        continueAfterFailure = false
    }

    @MainActor
    func open(_ args: [String] = ["-qz-fake-desk"]) {
        app = XCUIApplication()
        app.launchArguments = args
        app.launch()
    }

    @MainActor
    func ask(_ text: String) {
        let box = app.textFields["message"].exists ? app.textFields["message"] : app.textViews["message"]
        box.tap()
        box.typeText(text)
        app.buttons["ask"].tap()
    }

    @MainActor
    func shot(_ name: String) {
        let a = XCTAttachment(screenshot: app.screenshot())
        a.name = name
        a.lifetime = .keepAlways
        add(a)
    }

    @MainActor
    func test_TC_RD14_01_a_support_agent_asks_where_an_order_is() {
        open()
        // 1. Open the app as sam (support)
        XCTAssertTrue(app.staticTexts["Refund Desk"].exists)
        XCTAssertTrue(app.staticTexts["notice"].label.hasPrefix("You're chatting with an AI assistant, not a person."))
        shot("TC-RD14-01-step-1")
        // 2. Ask where an order is
        ask("Where is my order ORD-1001?")
        XCTAssertTrue(app.staticTexts["Order ORD-1001 is shipped with DHL."].waitForExistence(timeout: 10))
        XCTAssertEqual(app.staticTexts["agents"].label, "planner → orders")
        shot("TC-RD14-01-step-2")
    }

    @MainActor
    func test_TC_RD14_03_an_approver_sees_what_waits_and_approves_it_once() {
        open()
        ask("Refund ORD-1002, it arrived damaged")
        XCTAssertTrue(app.staticTexts["awaiting approval"].waitForExistence(timeout: 10))
        // 1. Switch to ana (approver)
        app.segmentedControls["who"].buttons["ana · approves refunds"].tap()
        XCTAssertTrue(app.staticTexts["Refund 42.50 on ORD-1002 · asked by sam"].waitForExistence(timeout: 10))
        shot("TC-RD14-03-step-1")
        // 2. Approve it
        app.buttons["approve"].tap()
        XCTAssertTrue(app.staticTexts["approved by ana"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.staticTexts["waiting-item"].exists)
        shot("TC-RD14-03-step-2")
    }

    @MainActor
    func test_TC_RD14_06_the_desk_does_not_answer() {
        open(["-qz-desk-down"])
        // 1. Ask where an order is
        ask("Where is my order ORD-1001?")
        XCTAssertTrue(app.staticTexts["offline"].waitForExistence(timeout: 10))
        shot("TC-RD14-06-step-1")
    }
}
