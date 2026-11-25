package com.qualizeal.desk.app

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qualizeal.desk.APPROVERS
import com.qualizeal.desk.DeskClient
import com.qualizeal.desk.DeskError
import com.qualizeal.desk.Result
import com.qualizeal.desk.Waiting
import com.qualizeal.desk.describe
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class Card(val question: String, val result: Result, val extra: String? = null)

/** The screen's state. The desk is called off the main thread; messages and replies are never logged. */
class DeskViewModel(
    private val makeClient: (String) -> DeskClient,
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : ViewModel() {
    var who by mutableStateOf("sam")
        private set
    var text by mutableStateOf("")
    var busy by mutableStateOf(false)
        private set
    var offline by mutableStateOf(false)
        private set
    var waitNote by mutableStateOf("")
        private set
    var waiting by mutableStateOf<List<Waiting>>(emptyList())
        private set
    val cards = mutableStateListOf<Card>()
    val errors = mutableStateMapOf<String, String>()
    private var client = makeClient(who)
    val approver get() = who in APPROVERS

    init {
        loadWaiting()
    }

    fun choose(person: String) {
        who = person
        client = makeClient(person)
        loadWaiting()
    }

    fun loadWaiting() {
        errors.clear()
        if (!approver) {
            waiting = emptyList()
            waitNote = "Only an approver sees what waits. Ask as ana to answer it."
            return
        }
        waitNote = "Loading…"
        val c = client
        viewModelScope.launch {
            runCatching { withContext(io) { c.waiting() } }
                .onSuccess {
                    offline = false
                    waiting = it
                    waitNote = if (it.isEmpty()) "Nothing waits for a person." else "${it.size} waiting. Nobody answers a request they made."
                }
                .onFailure { e ->
                    if (e is DeskError && e.status == 0) offline = true
                    waitNote = e.message ?: "Could not load what waits."
                }
        }
    }

    fun ask() {
        val message = text.trim()
        if (message.isEmpty() || busy) return
        busy = true
        val c = client
        viewModelScope.launch {
            runCatching { withContext(io) { c.ask(message) } }
                .onSuccess {
                    offline = false
                    cards.add(0, Card(message, it))
                    text = ""
                    if (approver) loadWaiting()
                }
                .onFailure { e ->
                    if (e is DeskError && e.status == 0) offline = true
                    else cards.add(0, Card(message, Result(outcome = "error", error = e.message)))
                }
            busy = false
        }
    }

    fun answer(w: Waiting, approve: Boolean) {
        val c = client
        viewModelScope.launch {
            runCatching { withContext(io) { c.answer(w.thread, approve) } }
                .onSuccess {
                    cards.add(0, Card(describe(w), it, "${if (approve) "approved" else "declined"} by ${it.answeredBy ?: who}"))
                    loadWaiting()
                }
                .onFailure { e ->
                    if (e is DeskError && e.status == 0) offline = true
                    errors[w.thread] = e.message ?: "The desk did not answer."
                }
        }
    }
}
