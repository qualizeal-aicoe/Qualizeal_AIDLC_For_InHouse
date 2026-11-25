package com.qualizeal.desk

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/** What the desk's HTTP interface sends back. Every text here is data: the screen shows it as text. */
@Serializable
data class Step(val agent: String, val did: String? = null)

@Serializable
data class Result(
    val output: String? = null,
    val error: String? = null,
    val outcome: String? = null,
    val agents: List<Step> = emptyList(),
    @SerialName("thread_id") val threadId: String? = null,
    @SerialName("answered_by") val answeredBy: String? = null,
)

@Serializable
data class Action(val name: String = "", val args: JsonObject? = null)

@Serializable
data class Waiting(
    val thread: String,
    @SerialName("asked_by") val askedBy: String? = null,
    val message: String? = null,
    @SerialName("waiting_for") val waitingFor: List<Action> = emptyList(),
)

@Serializable
internal data class WaitingList(val waiting: List<Waiting> = emptyList())

@Serializable
internal data class Health(val waiting: Int = 0)

@Serializable
internal data class Ask(val message: String)

@Serializable
internal data class Problem(val error: String? = null)

/** Who is asking: the identity provider's token when there is one, else a demo user (debug builds only). */
data class Identity(val demoUser: String? = null, val token: () -> String? = { null })
