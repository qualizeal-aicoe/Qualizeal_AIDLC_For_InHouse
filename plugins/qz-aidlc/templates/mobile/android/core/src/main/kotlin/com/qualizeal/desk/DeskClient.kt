package com.qualizeal.desk

import kotlinx.serialization.json.Json
import java.io.IOException
import java.net.URLEncoder

const val NOT_ANSWERING = "The desk is not answering."
val APPROVERS = setOf("ana")

class DeskError(message: String, val status: Int) : Exception(message)

/**
 * The Refund Desk's HTTP interface: ask, see what waits, answer it, and health. The app holds no key and calls no
 * model: the desk's own guards decide. Calls block, so the app makes them off the main thread.
 */
class DeskClient(
    private val base: String,
    private val who: Identity,
    private val transport: Transport = UrlConnectionTransport(),
) {
    private val json = Json { ignoreUnknownKeys = true }

    private fun call(method: String, path: String, body: String? = null): Reply {
        val headers = buildMap {
            if (body != null) put("Content-Type", "application/json")
            val token = who.token()
            if (!token.isNullOrEmpty()) put("Authorization", "Bearer $token")
            else if (who.demoUser != null) put("X-Demo-User", who.demoUser)
        }
        return try {
            transport.send(method, base.trimEnd('/') + path, headers, body)
        } catch (e: IOException) {
            throw DeskError(NOT_ANSWERING, 0)
        }
    }

    private fun problem(r: Reply): String =
        runCatching { json.decodeFromString(Problem.serializer(), r.body).error }.getOrNull() ?: "The desk answered ${r.status}."

    fun ask(message: String): Result {
        val r = call("POST", "/ask", json.encodeToString(Ask.serializer(), Ask(message)))
        if (r.status == 200 || r.status == 202) return json.decodeFromString(Result.serializer(), r.body)
        return Result(outcome = "error", error = problem(r))
    }

    fun waiting(): List<Waiting> {
        val r = call("GET", "/runs")
        if (r.status != 200) throw DeskError(problem(r), r.status)
        return json.decodeFromString(WaitingList.serializer(), r.body).waiting
    }

    fun answer(thread: String, approve: Boolean): Result {
        val verb = if (approve) "approve" else "decline"
        val r = call("POST", "/runs/${URLEncoder.encode(thread, Charsets.UTF_8)}/$verb")
        if (r.status != 200) throw DeskError(problem(r), r.status)
        return json.decodeFromString(Result.serializer(), r.body)
    }

    fun health(): Int {
        val r = call("GET", "/health")
        if (r.status != 200) throw DeskError("The desk answered ${r.status}.", r.status)
        return json.decodeFromString(Health.serializer(), r.body).waiting
    }
}
