package com.qualizeal.desk.app

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.qualizeal.desk.DeskClient
import com.qualizeal.desk.FakeDesk
import com.qualizeal.desk.Identity
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/**
 * The screen against the fake desk, on the JVM with Robolectric. Each test's name starts with its case id in
 * tests/qz/RD-14.json, and each step is the step in the case file.
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [35])
class DeskScreenTest {
    @get:Rule
    val compose = createComposeRule()

    private fun open(desk: FakeDesk = FakeDesk()): FakeDesk {
        val model = DeskViewModel({ who -> DeskClient("http://desk.test", Identity(demoUser = who), desk) }, Dispatchers.Unconfined)
        compose.setContent { MaterialTheme { DeskScreen(model, demo = true) } }
        return desk
    }

    private fun ask(text: String) {
        compose.onNodeWithTag("message").performTextInput(text)
        compose.onNodeWithTag("ask").performClick()
        compose.waitForIdle()
    }

    @Test
    fun `TC-RD14-01 A support agent asks where an order is`() {
        open()
        // 1. Open the app as sam (support)
        compose.onNodeWithText("Refund Desk").assertIsDisplayed()
        compose.onNodeWithTag("notice").assertTextEquals(NOTICE)
        // 2. Ask where an order is
        ask("Where is my order ORD-1001?")
        compose.onNodeWithTag("reply", useUnmergedTree = true).assertTextEquals("Order ORD-1001 is shipped with DHL.")
        compose.onNodeWithTag("outcome", useUnmergedTree = true).assertTextEquals("answered")
        compose.onNodeWithTag("agents", useUnmergedTree = true).assertTextEquals("planner → orders")
    }

    @Test
    fun `TC-RD14-02 A refund waits for a person and changes nothing`() {
        val desk = open()
        // 1. Ask for a refund as sam
        ask("Refund ORD-1002, it arrived damaged")
        compose.onNodeWithTag("outcome", useUnmergedTree = true).assertTextEquals("awaiting approval")
        compose.onNodeWithTag("reply", useUnmergedTree = true).assert(hasText("nothing has been changed", substring = true))
        assertEquals(listOf("awaiting_approval"), desk.runs.map { it.status })
    }

    @Test
    fun `TC-RD14-03 An approver sees what waits and approves it once`() {
        open()
        ask("Refund ORD-1002, it arrived damaged")
        // 1. Switch to ana (approver)
        compose.onNodeWithTag("who-ana").performClick()
        compose.waitForIdle()
        // The waiting list is below the ask card: scroll to it, as a person would, before checking it is shown.
        compose.onNodeWithText("Refund 42.50 on ORD-1002 · asked by sam").performScrollTo().assertIsDisplayed()
        // 2. Approve it
        compose.onNodeWithTag("approve").performScrollTo().performClick()
        compose.waitForIdle()
        compose.onAllNodesWithTag("waiting-item").assertCountEquals(0)
        compose.onAllNodesWithTag("reply", useUnmergedTree = true)[0].assertTextEquals("Refund RF-7001 of 42.50 has been issued for order ORD-1002.")
        compose.onAllNodesWithTag("outcome", useUnmergedTree = true)[0].assertTextEquals("acted")
        compose.onNodeWithText("approved by ana").performScrollTo().assertIsDisplayed()
        compose.onNodeWithTag("wait-note").assertTextEquals("Nothing waits for a person.")
    }

    @Test
    fun `TC-RD14-05 Someone who is not an approver sees no waiting list`() {
        val desk = open()
        // 1. Open the app as sam (support)
        compose.onNodeWithTag("wait-note").assert(hasText("Only an approver sees what waits.", substring = true))
        compose.onAllNodesWithTag("waiting-item").assertCountEquals(0)
        compose.onNodeWithTag("who-vic").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("wait-note").assert(hasText("Only an approver sees what waits.", substring = true))
        assertEquals(emptyList<String>(), desk.calls.filter { it.path == "/runs" }.map { it.path })
    }

    @Test
    fun `TC-RD14-06 The desk does not answer`() {
        open(FakeDesk(down = true))
        // 1. Ask where an order is
        ask("Where is my order ORD-1001?")
        compose.onNodeWithTag("offline").assert(hasText("The desk is not answering.", substring = true))
        compose.onNodeWithTag("message").assert(hasText("Where is my order ORD-1001?"))
        compose.onAllNodesWithTag("result").assertCountEquals(0)
    }

    @Test
    fun `TC-RD14-07 A reply with markup is shown as text`() {
        open()
        // 1. Ask anything
        ask("Show me <b>bold</b>")
        compose.onNodeWithTag("reply", useUnmergedTree = true).assertTextEquals("You said <b>bold</b> <script>alert(1)</script>")
        compose.onNodeWithTag("notice").assertTextEquals(NOTICE)
    }

    @Test
    fun `TC-RD14-10 When the desk is back, the kept message is answered`() {
        val desk = open(FakeDesk(down = true))
        ask("Where is my order ORD-1001?")
        compose.onNodeWithTag("offline").assertIsDisplayed()
        // 1. Start the desk again and press Ask
        desk.down = false
        compose.onNodeWithTag("ask").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("reply", useUnmergedTree = true).assertTextEquals("Order ORD-1001 is shipped with DHL.")
        compose.onNodeWithTag("message").assert(hasText(""))
        compose.onAllNodesWithTag("offline").assertCountEquals(0)
    }
}
