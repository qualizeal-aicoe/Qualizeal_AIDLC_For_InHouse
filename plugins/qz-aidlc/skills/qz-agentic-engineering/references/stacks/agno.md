# Agno (Python)

Checked 26 Nov 2026 against `agno` 3.2.1 with `openai` 2.54.0. Scaffold: `agno-py`. The agent ran here on real Agno
with a scripted model: the approval pause, an approved and a declined refund, a paused run saved as JSON and carried on
by another agent and from another process, the gold set 24 of 24 and the eight standards.

**Choose it when** a team already writes Agno, or wants one Python agent with tools, a pause for a person and a small
dependency set. **Think twice when** the work splits into roles that need their own tools and limits (`crewai-a2a`), or
a graph with checkpoints is the natural shape (`langgraph`).

| Need | API |
|---|---|
| Agent | `Agent(name=..., model=..., instructions=..., tools=[...], tool_call_limit=N, telemetry=False, markdown=False, add_history_to_context=False, retries=0)` |
| Run | `await agent.arun(message)` returns a `RunOutput` (`content`, `tools`, `metrics`, `status`, `is_paused`) |
| Tools | `@tool` from `agno.tools` on a function; its docstring is the description. `@tool(requires_confirmation=True)` pauses the run before the call |
| A person's answer | on the paused call itself: `t.confirmed = True` (or `False` with `t.confirmation_note`) for each tool in `run.tools` with `requires_confirmation`, then `await agent.acontinue_run(run_response=run)`. Given a `run_response`, Agno continues from its tools; the `requirements=` argument is read only when continuing by `run_id` from a database |
| Waiting across processes | `json.dumps(run.to_dict(), default=str)` while it waits; later `RunOutput.from_dict(json.loads(saved))` and continue with a new `Agent`. No Agno database needed |
| Model | `OpenAIChat(id, base_url, max_tokens, timeout, max_retries)` for OpenAI; `OpenAILike(id, base_url, api_key, http_client=...)` for Ollama, vLLM or the LiteLLM gateway |
| Scripted model | a `@dataclass` subclass of `agno.models.base.Model` with `invoke` (and `ainvoke`, the stream pair, `_parse_provider_response`, `_parse_provider_response_delta`) returning a `ModelResponse(role="assistant", content=... or tool_calls=[{"id", "type": "function", "function": {"name", "arguments"}}])`, usage in `response_usage` (`agno.metrics.MessageMetrics`) |
| Usage data off | `telemetry=False` on the agent and `AGNO_TELEMETRY=false` in the environment: the variable wins over the argument |

Rules of thumb
- `http_client` must be the same library the OpenAI client uses. Agno passes only an `httpx` client; with `openai` 3
  (which uses `httpx2`) it ignores yours with a warning, so the gateway's trace headers would not go. Pin `openai` 2.x
  with Agno until it supports `httpx2`.
- Metadata keys: none here, but in Agno's vector stores `doc_id` is Agno's own key (the source document's id); use
  another name for yours.
- A tool's time limit is yours to keep (`asyncio.wait_for` around the work): Agno has none per tool.
- Keep the role filter in code: give the agent only the tools the asker's role may use, before the run starts.
