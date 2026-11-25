package com.qualizeal.desk

import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull

/** "Refund 42.50 on ORD-1002 · asked by sam": what waits, in words. */
fun describe(w: Waiting): String {
    val p = w.waitingFor.firstOrNull() ?: Action()
    val what = if (p.name == "issue_refund") {
        val amount = (p.args?.get("amount") as? JsonPrimitive)?.doubleOrNull ?: 0.0
        val order = (p.args?.get("order_id") as? JsonPrimitive)?.content ?: "?"
        "Refund ${AmountFormat.twoPlaces(amount)} on $order"
    } else {
        p.name.ifEmpty { "an action" }
    }
    return "$what · asked by ${w.askedBy ?: "?"}"
}

/** The agents that handled a request, each once in a row: "planner → orders". */
fun chain(agents: List<Step>): String =
    agents.map { it.agent }.filterIndexed { i, n -> i == 0 || n != agents[i - 1].agent }.joinToString(" → ")
