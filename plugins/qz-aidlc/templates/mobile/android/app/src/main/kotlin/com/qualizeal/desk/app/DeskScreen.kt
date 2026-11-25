package com.qualizeal.desk.app

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.qualizeal.desk.NOT_ANSWERING
import com.qualizeal.desk.chain
import com.qualizeal.desk.describe

const val NOTICE = "You're chatting with an AI assistant, not a person. Answers are written by AI: check them before you act."
private val PEOPLE = listOf("sam" to "sam · support", "ana" to "ana · approves refunds", "vic" to "vic · viewer")

/** Replies are Text, never HTML or a web view; the AI notice stays on screen. */
@Composable
fun DeskScreen(model: DeskViewModel, demo: Boolean) {
    Surface(Modifier.fillMaxSize()) {
        Column(
            Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Refund Desk", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
            Text("Ask the desk about an order, and answer the refunds that wait for a person.")
            if (demo) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    PEOPLE.forEach { (id, label) ->
                        FilterChip(
                            selected = model.who == id,
                            onClick = { model.choose(id) },
                            label = { Text(label) },
                            modifier = Modifier.testTag("who-$id"),
                        )
                    }
                }
            }
            Text(NOTICE, modifier = Modifier.testTag("notice"))
            if (model.offline) {
                Text("$NOT_ANSWERING Start it on your computer, then try again.", color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("offline"))
            }
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Ask the desk", style = MaterialTheme.typography.titleMedium)
                    OutlinedTextField(
                        value = model.text,
                        onValueChange = { model.text = it },
                        label = { Text("Your request") },
                        placeholder = { Text("Where is my order ORD-1001?") },
                        modifier = Modifier.fillMaxWidth().testTag("message"),
                    )
                    Button(onClick = model::ask, enabled = !model.busy, modifier = Modifier.testTag("ask")) {
                        Text(if (model.busy) "Asking…" else "Ask")
                    }
                    model.cards.forEach { c ->
                        Column(Modifier.testTag("result"), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            if (c.question.isNotEmpty()) Text(c.question, style = MaterialTheme.typography.bodySmall)
                            Text(c.result.output ?: c.result.error ?: "", modifier = Modifier.testTag("reply"))
                            Text((c.result.outcome ?: "error").replace('_', ' '), modifier = Modifier.testTag("outcome"))
                            if (c.result.agents.isNotEmpty()) Text(chain(c.result.agents), modifier = Modifier.testTag("agents"))
                            c.extra?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                        }
                    }
                }
            }
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Waiting for a person", style = MaterialTheme.typography.titleMedium)
                    Text(model.waitNote, modifier = Modifier.testTag("wait-note"))
                    model.waiting.forEach { w ->
                        Column(Modifier.testTag("waiting-item"), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(describe(w))
                            w.message?.let { Text("“$it”", style = MaterialTheme.typography.bodySmall) }
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(onClick = { model.answer(w, true) }, modifier = Modifier.testTag("approve")) { Text("Approve") }
                                OutlinedButton(onClick = { model.answer(w, false) }, modifier = Modifier.testTag("decline")) { Text("Decline") }
                            }
                            model.errors[w.thread]?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("error")) }
                        }
                    }
                }
            }
        }
    }
}
