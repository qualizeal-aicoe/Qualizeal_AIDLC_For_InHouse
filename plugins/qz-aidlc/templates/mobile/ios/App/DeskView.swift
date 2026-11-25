import DeskKit
import SwiftUI

let notice = "You're chatting with an AI assistant, not a person. Answers are written by AI: check them before you act."

/// Replies are Text built from a String, which SwiftUI shows verbatim: never Markdown, HTML or a web view. The AI
/// notice stays on screen.
struct DeskView: View {
    @Bindable var model: DeskModel
    let demo: Bool

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("Refund Desk").font(.largeTitle.bold()).accessibilityAddTraits(.isHeader)
                Text("Ask the desk about an order, and answer the refunds that wait for a person.").foregroundStyle(.secondary)
                if demo {
                    Picker("Asking as", selection: Binding(get: { model.who }, set: { p in Task { await model.choose(p) } })) {
                        Text("sam · support").tag("sam")
                        Text("ana · approves refunds").tag("ana")
                        Text("vic · viewer").tag("vic")
                    }
                    .pickerStyle(.segmented)
                    .accessibilityIdentifier("who")
                }
                Text(verbatim: notice)
                    .padding(10)
                    .background(Color.blue.opacity(0.12), in: RoundedRectangle(cornerRadius: 8))
                    .accessibilityIdentifier("notice")
                if model.offline {
                    Text(verbatim: "\(notAnswering) Start it on your computer, then try again.")
                        .foregroundStyle(.red)
                        .accessibilityIdentifier("offline")
                }
                GroupBox("Ask the desk") {
                    VStack(alignment: .leading, spacing: 10) {
                        TextField("Where is my order ORD-1001?", text: $model.text, axis: .vertical)
                            .textFieldStyle(.roundedBorder)
                            .accessibilityLabel("Your request")
                            .accessibilityIdentifier("message")
                        Button(model.busy ? "Asking…" : "Ask") { Task { await model.ask() } }
                            .buttonStyle(.borderedProminent)
                            .disabled(model.busy)
                            .accessibilityIdentifier("ask")
                        ForEach(model.cards) { c in
                            VStack(alignment: .leading, spacing: 4) {
                                if !c.question.isEmpty { Text(verbatim: c.question).font(.footnote).foregroundStyle(.secondary) }
                                Text(verbatim: c.result.output ?? c.result.error ?? "").accessibilityIdentifier("reply")
                                HStack {
                                    Text(verbatim: (c.result.outcome ?? "error").replacingOccurrences(of: "_", with: " ")).accessibilityIdentifier("outcome")
                                    if let a = c.result.agents, !a.isEmpty { Text(verbatim: chain(a)).accessibilityIdentifier("agents") }
                                    if let e = c.extra { Text(verbatim: e) }
                                }
                                .font(.footnote)
                            }
                        }
                    }
                }
                GroupBox("Waiting for a person") {
                    VStack(alignment: .leading, spacing: 10) {
                        Text(verbatim: model.waitNote).accessibilityIdentifier("wait-note")
                        ForEach(model.waiting, id: \.thread) { w in
                            VStack(alignment: .leading, spacing: 6) {
                                Text(verbatim: describe(w, amount: { QZAmountFormatter.twoPlaces($0) })).accessibilityIdentifier("waiting-item")
                                if let m = w.message { Text(verbatim: "“\(m)”").font(.footnote) }
                                HStack {
                                    Button("Approve") { Task { await model.answer(w, approve: true) } }
                                        .buttonStyle(.borderedProminent).accessibilityIdentifier("approve")
                                    Button("Decline", role: .destructive) { Task { await model.answer(w, approve: false) } }
                                        .buttonStyle(.bordered).accessibilityIdentifier("decline")
                                }
                                if let e = model.errors[w.thread] { Text(verbatim: e).foregroundStyle(.red).accessibilityIdentifier("error") }
                            }
                        }
                    }
                }
            }
            .padding()
        }
        .task { await model.loadWaiting() }
    }
}
