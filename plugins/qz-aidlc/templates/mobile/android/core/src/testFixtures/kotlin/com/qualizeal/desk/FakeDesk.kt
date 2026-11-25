package com.qualizeal.desk

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.io.IOException
import java.net.URLDecoder

/**
 * A fake Refund Desk with the replies the desk's HTTP interface gives (agent/server.py in the crew starter), so the
 * client and the screen are tested against the contract with no desk running. Every request is kept, with its headers.
 */
class FakeDesk(var down: Boolean = false) : Transport {
    data class Call(val method: String, val path: String, val headers: Map<String, String>, val body: String?)
    data class Run(val thread: String, val askedBy: String, val message: String, var status: String)

    val calls = mutableListOf<Call>()
    val runs = mutableListOf<Run>()
    private var n = 0

    override fun send(method: String, url: String, headers: Map<String, String>, body: String?): Reply {
        val path = url.replace(Regex("^https?://[^/]+"), "")
        calls += Call(method, path, headers, body)
        if (down) throw IOException("connect failed")
        val user = headers["Authorization"]?.removePrefix("Bearer ")?.let { "token:$it" } ?: headers["X-Demo-User"]
        if (path == "/health") return Reply(200, """{"ok": true, "waiting": ${runs.count { it.status == "awaiting_approval" }}}""")
        if (user == null) return Reply(401, """{"error": "name a demo user in X-Demo-User: sam, ana, vic"}""")
        if (path == "/ask") {
            val message = Json.parseToJsonElement(body ?: "{}").jsonObject["message"]?.jsonPrimitive?.content ?: ""
            val thread = "t%011d".format(++n)
            if (Regex("refund", RegexOption.IGNORE_CASE).containsMatchIn(message) && "ORD-1003" in message) {
                return Reply(200, """{"output": "I have not done it: 310.00 is above the refunds clerk's limit of 300.00; a person in finance handles it.",
                    "outcome": "refused", "agents": [{"agent": "planner"}, {"agent": "refunds"}], "thread_id": "$thread"}""")
            }
            if (Regex("refund", RegexOption.IGNORE_CASE).containsMatchIn(message)) {
                runs += Run(thread, user, message, "awaiting_approval")
                return Reply(202, """{"output": "This needs approval from a person before it can go ahead: issue_refund. It is waiting; nothing has been changed.",
                    "outcome": "awaiting_approval", "agents": [{"agent": "planner"}, {"agent": "refunds"}], "thread_id": "$thread"}""")
            }
            if ("<" in message) {
                return Reply(200, """{"output": "You said <b>bold</b> <script>alert(1)</script>", "outcome": "answered", "agents": [{"agent": "planner"}], "thread_id": "$thread"}""")
            }
            return Reply(200, """{"output": "Order ORD-1001 is shipped with DHL.", "outcome": "answered",
                "agents": [{"agent": "planner"}, {"agent": "orders"}, {"agent": "orders"}], "thread_id": "$thread"}""")
        }
        if (path == "/runs") {
            if (user != "ana") return Reply(403, """{"error": "only an approver sees what waits"}""")
            val items = runs.filter { it.status == "awaiting_approval" }.joinToString(",") {
                """{"thread": "${it.thread}", "asked_by": "${it.askedBy}", "role": "support", "message": ${JsonPrimitive(it.message)},
                   "waiting_for": [{"name": "issue_refund", "args": {"order_id": "ORD-1002", "amount": 42.5}}]}"""
            }
            return Reply(200, """{"waiting": [$items]}""")
        }
        val m = Regex("^/runs/([^/]+)/(approve|decline)$").find(path) ?: return Reply(404, """{"error": "not found"}""")
        val run = runs.find { it.thread == URLDecoder.decode(m.groupValues[1], Charsets.UTF_8) } ?: return Reply(404, """{"error": "no such run"}""")
        if (user != "ana") return Reply(403, """{"error": "only an approver may answer a waiting action"}""")
        if (run.askedBy == user) return Reply(403, """{"error": "nobody approves a request they made: ask another approver"}""")
        if (run.status != "awaiting_approval") return Reply(409, """{"error": "the run is ${run.status}, not waiting", "answered_by": "ana"}""")
        val approve = m.groupValues[2] == "approve"
        run.status = if (approve) "acted" else "declined"
        return if (approve) {
            Reply(200, """{"output": "Refund RF-7001 of 42.50 has been issued for order ORD-1002.", "outcome": "acted", "answered_by": "$user",
                "agents": [{"agent": "planner"}, {"agent": "refunds"}]}""")
        } else {
            Reply(200, """{"output": "The refund for order ORD-1002 was not issued: a person declined it.", "outcome": "declined", "answered_by": "$user",
                "agents": [{"agent": "planner"}, {"agent": "refunds"}]}""")
        }
    }
}
