# CrewAI crews, each agent an A2A agent (Python)

Checked 25 Nov 2026 against `crewai` 1.15.45 and `a2a-sdk` 1.3.1 (A2A protocol 1.0). Scaffold: `crewai-a2a`. The crew
ran here on real CrewAI with a scripted model, and through the gateway's stand-in provider with CrewAI's own OpenAI
client; the A2A server ran here with an outside A2A client.

**Choose it when** the work splits into roles with different tools and limits (a planner, workers), other teams' agents
must call yours, or people need to see which agent did what. **Think twice when** one agent with a few tools passes the
gold set: a crew costs a model call per role per step.

| Need | API |
|---|---|
| Agent | `Agent(role, goal, backstory, tools=[...], llm=..., max_iter=..., allow_delegation=False)`; one per role |
| Run | `Crew(agents=[...], tasks=[Task(description="... {message}", expected_output=..., agent=...)], process=Process.sequential).kickoff(inputs={...})` |
| Model | `LLM(model="openai/<id>", base_url=..., api_key=...)` gives the native OpenAI provider (`OpenAICompletion`); extra kwargs (`prompt_cache_key`) go into each request; `interceptor=` (a `BaseInterceptor`) sees every HTTP call |
| Scripted model | subclass `BaseLLM`, `supports_function_calling()` True, `call(messages, tools, ...)` returns a string (final) or a list of OpenAI-style tool calls |
| Tools | `BaseTool` with `name`, `description`, `args_schema` (pydantic), `_run(...)` |
| Telemetry off | `CREWAI_DISABLE_TELEMETRY=true`, `CREWAI_DISABLE_TRACKING=true`, `CREWAI_TRACING_ENABLED=false`, set before import. Do not set `OTEL_SDK_DISABLED`: it also stops your own spans |
| A2A server | an `AgentExecutor` whose `execute(context, event_queue)` enqueues `new_task_from_user_message(context.message)` first, then a `TaskUpdater` (`start_work`, `requires_input`, `add_artifact`, `complete`); `DefaultRequestHandler(executor, InMemoryTaskStore(), card)`; routes from `create_agent_card_routes` and `create_jsonrpc_routes` on Starlette |
| A2A types | protobuf: `Part(text=...)`, `Part(data=Value)` (a `google.protobuf.struct_pb2.Value` from `json_format.ParseDict`), `AgentCard(..., supported_interfaces=[AgentInterface(url, protocol_binding, protocol_version)])` |
| A2A client | `A2ACardResolver(httpx_client, base).get_agent_card()`, `ClientFactory(ClientConfig(streaming=False)).create(card)`, `send_message(SendMessageRequest(message=...))` |

Rules of thumb
- Limits per agent live in code, not in the prompt: which tools each role holds, how many calls, the largest refund it
  may put to a person. A larger one is refused before anyone is asked.
- Record the agent on every tool call. The gold set then checks who did what (`agent` on tool checks, `agent_sequence`),
  and `qz board crew` shows people the same.
- A change waits for a person outside the crew: the run ends with the call pending and the state saved, and the answer
  comes from any process. Over A2A the task waits in input-required; only a caller holding the approver's token answers.
- An A2A agent off its own machine needs a caller token; the agent cards can stay public.

Not checked here: a live model, CrewAI's hosted features (Enterprise, its traces), A2A streaming and push notifications.
