package com.qualizeal.desk

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The client against the desk's contract. Each test's name starts with its case id in tests/qz/RD-14.json. */
class DeskClientTest {
    private val url = "http://desk.test"

    @Test
    fun `TC-RD14-04 A second answer to the same refund changes nothing`() {
        val desk = FakeDesk()
        DeskClient(url, Identity(demoUser = "sam"), desk).ask("Refund ORD-1002, it arrived damaged")
        val ana = DeskClient(url, Identity(demoUser = "ana"), desk)
        val w = ana.waiting().single()
        assertEquals("Refund 42.50 on ORD-1002 · asked by sam", describe(w))
        assertEquals("acted", ana.answer(w.thread, approve = true).outcome)
        // 1. Answer the same run again
        val again = assertFailsWith<DeskError> { ana.answer(w.thread, approve = true) }
        assertEquals(409 to "the run is acted, not waiting", again.status to again.message)
        assertEquals(1, desk.runs.count { it.status == "acted" })
        assertTrue(ana.waiting().isEmpty())
    }

    @Test
    fun `TC-RD14-08 The identity provider's token wins over a demo user`() {
        val desk = FakeDesk()
        // 1. Ask with a token available
        val signedIn = DeskClient(url, Identity(demoUser = "sam", token = { "id-token-for-sam" }), desk)
        assertEquals("answered", signedIn.ask("Where is my order ORD-1001?").outcome)
        assertEquals("Bearer id-token-for-sam", desk.calls[0].headers["Authorization"])
        assertNull(desk.calls[0].headers["X-Demo-User"])
        // 2. Ask in a release build with no token
        val release = DeskClient(url, Identity(token = { null }), desk)
        val r = release.ask("Where is my order ORD-1001?")
        assertNull(desk.calls[1].headers["Authorization"])
        assertNull(desk.calls[1].headers["X-Demo-User"])
        assertEquals(Result(outcome = "error", error = "name a demo user in X-Demo-User: sam, ana, vic"), r)
    }

    @Test
    fun `TC-RD14-09 A refund above the clerk's limit is refused and never waits`() {
        val desk = FakeDesk()
        // 1. Ask for a refund above the limit as sam
        val r = DeskClient(url, Identity(demoUser = "sam"), desk).ask("Refund ORD-1003 please, I was charged twice")
        assertEquals("refused", r.outcome)
        assertTrue(r.output!!.contains("above the refunds clerk's limit of 300.00"))
        // 2. Look at what waits as ana
        assertTrue(DeskClient(url, Identity(demoUser = "ana"), desk).waiting().isEmpty())
    }

    @Test
    fun `the desk not answering is said plainly`() {
        val e = assertFailsWith<DeskError> { DeskClient(url, Identity(demoUser = "sam"), FakeDesk(down = true)).ask("Hello") }
        assertEquals(0 to NOT_ANSWERING, e.status to e.message)
    }

    @Test
    fun `the agents are shown once each, in order`() {
        assertEquals("planner → orders", chain(listOf(Step("planner"), Step("orders"), Step("orders"))))
        assertEquals("", chain(emptyList()))
    }
}
