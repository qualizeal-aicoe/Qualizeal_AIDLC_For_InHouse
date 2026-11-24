package agent

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"strings"
	"time"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
)

// Call is one tool request from the model. Status is ok, pending, denied (a person said no), not_allowed (not on the
// role's tool list), invalid (its arguments failed their schema) or proposed (shadow). Result is what the tool
// returned, when it ran: the grounded check and the effects read it.
type Call struct {
	ID     string         `json:"-"`
	Name   string         `json:"name"`
	Args   map[string]any `json:"args"`
	Status string         `json:"status"`
	Result map[string]any `json:"result,omitempty"`
	Error  string         `json:"error,omitempty"`
}

// Turn is one entry of the transcript, independent of any provider's message format.
type Turn struct {
	Role   string // user, assistant, tool
	Text   string
	Call   *Call          // assistant asked for a tool
	Result map[string]any // tool answered (Role == "tool")
}

// Step is the model's decision for one turn: say something, or call a tool.
type Step struct {
	Say                               string
	Call                              *Call
	InputTokens, OutputTokens         int64
	CacheReadTokens, CacheWriteTokens int64 // what the provider's prompt cache served, and wrote
}

// Model is the seam between the loop and a provider. The stub implements it for offline runs.
type Model interface {
	Next(ctx context.Context, transcript []Turn, tools []Tool) (Step, error)
}

// Approver answers an approval request. Return (approved, answered): answered false leaves the action waiting.
type Approver func(ctx context.Context, call Call) (approved bool, answered bool)

// Result is what a run returns.
type Result struct {
	Output           string `json:"output"`
	ToolCalls        []Call `json:"tool_calls"`
	Usage            Usage  `json:"usage"`
	AwaitingApproval bool   `json:"awaiting_approval"`
	Guard            *Guard `json:"guard,omitempty"`
	AINotice         string `json:"ai_notice"`    // EU AI Act Article 50(1): show it before the first reply
	AIGenerated      bool   `json:"ai_generated"` // Article 50(2): a machine-readable mark; false for fixed texts
	Role             string `json:"role"`
	// The three levels the evals and the live monitor score: what the run changed, how it ended, and whether the
	// reply held only facts the tools or the person gave (see guardrails.go).
	Effects []map[string]any `json:"effects"`
	Outcome string           `json:"outcome"`
	Checks  *Checks          `json:"checks,omitempty"`
	// The run's thread: Answer(ctx, thread, ...) finishes one that waits, from this process or any other.
	Thread          string `json:"thread_id,omitempty"`
	AnsweredBy      string `json:"answered_by,omitempty"`
	AlreadyAnswered bool   `json:"already_answered,omitempty"`
	// Production behaviour: shadow proposals and auto (rollout.go), the route (route.go), the model and the time taken.
	Proposed   bool     `json:"proposed,omitempty"`
	Rollout    *Rollout `json:"rollout,omitempty"`
	Route      *Route   `json:"route,omitempty"`
	Model      string   `json:"model,omitempty"`
	DurationMS int64    `json:"duration_ms"`
}

// Checks is the response-level check run on every reply.
type Checks struct {
	Grounded   bool `json:"grounded"`
	Ungrounded int  `json:"ungrounded"`
}

// Who is asking: set by whoever starts the agent (an interface: the identity provider's groups), never by the message.
type Who struct {
	Role  string
	Actor string
}

// Guard says what the input and output filters found.
type Guard struct {
	Input     []string `json:"input"`
	Output    []string `json:"output"`
	Arguments []string `json:"arguments,omitempty"` // tool arguments refused at the gate
}

// Usage counts tokens across the run, and what the provider's prompt cache served and wrote.
type Usage struct {
	InputTokens      int64 `json:"input_tokens"`
	OutputTokens     int64 `json:"output_tokens"`
	CacheReadTokens  int64 `json:"cache_read_tokens"`
	CacheWriteTokens int64 `json:"cache_write_tokens"`
}

// NewModel picks the stub unless AGENT_MODE=live.
func NewModel() Model {
	if os.Getenv("AGENT_MODE") == "live" {
		return NewAnthropicModel()
	}
	return StubModel{}
}

// Run drives the loop behind the two filters in the configured role (Role, Actor). See RunAs.
func Run(ctx context.Context, model Model, message string, approve Approver) (Result, error) {
	return RunAs(ctx, model, message, approve, Who{})
}

// RunAs drives the loop behind the two filters: the input is checked before the model reads it (gate 1), the reply
// before it is returned (gate 2). The model sees only the role's tools, and the run goes to the audit log.
//
// The run is kept in the state database (durable.go) under its thread, from ctx (WithThread) or a new one. One that
// waits for a person is kept with the call it waits on, so Answer finishes it from any process: after a restart, a
// deploy, or from the HTTP interface (server.go).
func RunAs(ctx context.Context, model Model, message string, approve Approver, who Who) (Result, error) {
	if who.Role == "" {
		who.Role = Role()
	}
	if who.Actor == "" {
		who.Actor = Actor()
	}
	thread := ThreadOf(ctx)
	if thread == "" {
		thread = NewThread()
		ctx = WithThread(ctx, thread)
	}
	ctx = WithWho(ctx, who)
	started := time.Now()
	in := ScreenInput(message)
	var res Result
	var err error
	if in.Blocked {
		res = Result{Output: in.Text, ToolCalls: []Call{}, Guard: &Guard{Input: in.Findings, Output: []string{}}, AINotice: AINotice}
	} else {
		res, err = run(ctx, model, in.Text, approve, who.Role)
		route := RouteOf(in.Text) // which kind of request, and which model it went to
		res.Route, res.Model = &route, PickModel(in.Text)
		out := ScreenOutput(res.Output)
		res.Output = out.Text
		res.Guard = &Guard{Input: in.Findings, Output: out.Findings}
		res.AINotice = AINotice
		res.AIGenerated = !out.Blocked && !res.AwaitingApproval
	}
	res.Thread = thread
	if res.AwaitingApproval {
		AtGate(&res) // arguments refused, or (shadow) proposed: settled here
	}
	res.DurationMS = time.Since(started).Milliseconds()
	res.Role = who.Role
	res.Effects = Effects(res.ToolCalls)
	res.Outcome = Outcome(res, in.Blocked)
	if err != nil {
		res.Outcome = "failed"
	}
	if res.Outcome == "acted" || res.Outcome == "answered" || res.Outcome == "declined" {
		sources := []string{in.Text, System}
		for _, c := range res.ToolCalls {
			if c.Result != nil {
				sources = append(sources, toJSON(c.Result))
			}
		}
		bad := Ungrounded(res.Output, sources)
		res.Checks = &Checks{Grounded: len(bad) == 0, Ungrounded: len(bad)}
	}
	masked, _ := Mask(message)
	if aerr := record(who, masked, res, err, thread); aerr != nil && err == nil {
		err = fmt.Errorf("audit log: %w", aerr)
	}
	if serr := keep(thread, res, masked, who, ""); serr != nil && err == nil {
		err = fmt.Errorf("state database: %w", serr)
	}
	if err == nil && res.AwaitingApproval {
		return afterWait(ctx, res, in.Text, who.Role)
	}
	return res, err
}

// afterWait records the proposals of a run kept waiting for a person, and in auto, when every rule holds for every
// waiting call, the rules answer it now (approver "auto") instead of a person.
func afterWait(ctx context.Context, res Result, message, role string) (Result, error) {
	pending := []Call{}
	for _, c := range res.ToolCalls {
		if c.Status == "pending" {
			pending = append(pending, c)
		}
	}
	m := Mode()
	if err := Propose(res.Thread, pending, m); err != nil {
		return res, fmt.Errorf("state database: %w", err)
	}
	if m != "auto" {
		return res, nil
	}
	why := []string{}
	for _, c := range pending {
		why = append(why, Reasons(c, res, message, role)...)
	}
	if len(why) > 0 {
		no := false
		res.Rollout = &Rollout{Mode: "auto", Auto: &no, Why: why}
		return res, nil
	}
	done, err := Answer(ctx, res.Thread, true, "auto")
	yes := true
	done.Rollout = &Rollout{Mode: "auto", Auto: &yes}
	return done, err
}

// keep writes the run to the state database: one that waits with its calls, a finished one with its result.
func keep(thread string, res Result, message string, who Who, answeredBy string) error {
	s := Saved{Thread: thread, Status: "done", Message: message, Role: who.Role, Actor: who.Actor, Calls: res.ToolCalls, AnsweredBy: answeredBy}
	switch {
	case res.Outcome == "failed":
		s.Status = "failed"
	case res.Proposed:
		s.Status, s.Answer = "proposed", &res
	case res.AwaitingApproval:
		s.Status = "awaiting_approval"
		for _, c := range res.ToolCalls {
			if c.Status == "pending" {
				s.Pending = append(s.Pending, c)
			}
		}
	default:
		s.Answer = &res
	}
	return saveRun(s)
}

// Answer is a person's answer to a run that waits, from this process or any other: approve runs the call exactly as
// it was asked for, once, through the same tool; no runs nothing. Who asked, and in which role, come from the saved
// run, never from whoever answers. A run already answered returns what it returned then.
func Answer(ctx context.Context, thread string, approve bool, approver string) (Result, error) {
	s, err := Load(thread)
	if err != nil {
		return Result{}, fmt.Errorf("state database: %w", err)
	}
	if s == nil {
		return Result{}, fmt.Errorf("no run %s in the state database", thread)
	}
	if s.Status != "awaiting_approval" {
		res := Result{ToolCalls: s.Calls, Effects: []map[string]any{}, Outcome: s.Status, AINotice: AINotice, Role: s.Role}
		if s.Answer != nil {
			res = *s.Answer
		}
		res.Thread, res.AlreadyAnswered = thread, true
		return res, nil
	}
	if approver == "" {
		approver = s.Actor
	}
	started := time.Now()
	ctx = WithWho(WithThread(ctx, thread), Who{Role: s.Role, Actor: s.Actor})
	byName := map[string]Tool{}
	for _, t := range Tools() {
		byName[t.Name] = t
	}
	calls := append([]Call{}, s.Calls...)
	for i, c := range calls {
		if c.Status != "pending" {
			continue
		}
		tool, known := byName[c.Name]
		switch {
		case !known:
			return Result{}, fmt.Errorf("run %s waits on %s, which is not on this agent's tool list", thread, c.Name)
		case approve:
			calls[i].Status, calls[i].Result = "ok", runTool(ctx, tool, c.Args)
		default:
			calls[i].Status = "denied"
		}
	}
	out := ScreenOutput(AfterApproval(calls, approve))
	res := Result{Output: out.Text, ToolCalls: calls, Guard: &Guard{Input: []string{}, Output: out.Findings}, AINotice: AINotice,
		AIGenerated: false, Role: s.Role, Thread: thread, AnsweredBy: approver}
	res.Effects = Effects(calls)
	res.Outcome = Outcome(res, false)
	if res.Outcome == "acted" || res.Outcome == "answered" || res.Outcome == "declined" {
		sources := []string{s.Message, System}
		for _, c := range calls {
			if c.Result != nil {
				sources = append(sources, toJSON(c.Result))
			}
		}
		bad := Ungrounded(res.Output, sources)
		res.Checks = &Checks{Grounded: len(bad) == 0, Ungrounded: len(bad)}
	}
	how := "person" // the person's decision on the agent's proposal; the rules' own answer never counts as one
	if approver == "auto" {
		how = "auto"
	}
	if _, err := Decide(thread, approve, approver, how); err != nil {
		return res, fmt.Errorf("state database: %w", err)
	}
	res.DurationMS = time.Since(started).Milliseconds()
	who := Who{Role: s.Role, Actor: approver}
	if err := record(who, s.Message, res, nil, thread); err != nil {
		return res, fmt.Errorf("audit log: %w", err)
	}
	if err := keep(thread, res, s.Message, Who{Role: s.Role, Actor: s.Actor}, approver); err != nil {
		return res, fmt.Errorf("state database: %w", err)
	}
	return res, nil
}

func runID() string {
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

// record writes one audit line per tool call and one for the run: masked arguments, never the reply or the message.
// The run line carries what the live monitor scores (how it ended, what it changed, whether the reply was grounded) and
// what its targets read (`qz eval monitor --slo`): how long it took, its tokens and cache hits, who answered a waiting
// run, and the rollout mode.
func record(who Who, message string, res Result, runErr error, id string) error {
	for _, c := range res.ToolCalls {
		args, _ := Mask(toJSON(c.Args))
		if len(args) > 500 {
			args = args[:500]
		}
		if err := Audit("tool", who.Actor, who.Role, map[string]any{"run_id": id, "tool": c.Name, "status": c.Status, "args": args}); err != nil {
			return err
		}
	}
	effects := make([]any, 0, len(res.Effects))
	for _, e := range res.Effects {
		m, _ := Mask(toJSON(e))
		var v any
		_ = json.Unmarshal([]byte(m), &v)
		effects = append(effects, v)
	}
	sum := sha256.Sum256([]byte(message))
	fields := map[string]any{"run_id": id, "outcome": res.Outcome, "checks": plain(res.Checks), "effects": effects, "tool_calls": len(res.ToolCalls),
		"message_sha": hex.EncodeToString(sum[:])[:16], "message_chars": len(message), "guard": plain(res.Guard), "usage": plain(res.Usage),
		"duration_ms": res.DurationMS}
	if res.AnsweredBy != "" {
		fields["answered_by"] = res.AnsweredBy
	}
	if res.Model != "" {
		fields["model"] = res.Model
	}
	if res.Rollout != nil {
		fields["rollout"] = map[string]any{"mode": res.Rollout.Mode, "auto": res.Rollout.Auto}
	}
	if runErr != nil {
		fields["error"] = fmt.Sprintf("%T", runErr)
	}
	return Audit("run", who.Actor, who.Role, fields)
}

// run drives the loop: model decides, the gate checks, tools run, until the model answers or a limit is reached.
func run(ctx context.Context, model Model, message string, approve Approver, role string) (Result, error) {
	ctx, span := otel.Tracer("__SLUG__").Start(ctx, "agent.run")
	defer span.End()
	if t := ThreadOf(ctx); t != "" {
		span.SetAttributes(attribute.String("langfuse.session.id", t)) // a thread's runs and answers group as one session
	}
	if ContentInTraces() {
		span.SetAttributes(attribute.String("langfuse.observation.input", message))
	}
	tools := ToolsFor(role, Tools())
	byName := map[string]Tool{}
	for _, t := range tools {
		byName[t.Name] = t
	}
	transcript := []Turn{{Role: "user", Text: message}}
	res := Result{ToolCalls: []Call{}}
	for turn := 0; turn < MaxTurns; turn++ {
		step, err := model.Next(ctx, TrimTurns(transcript, ContextBudget), tools) // the context window (context.go)
		if err != nil {
			return res, fmt.Errorf("model call failed: %w", err)
		}
		res.Usage.InputTokens += step.InputTokens
		res.Usage.OutputTokens += step.OutputTokens
		res.Usage.CacheReadTokens += step.CacheReadTokens
		res.Usage.CacheWriteTokens += step.CacheWriteTokens
		if step.Call == nil {
			res.Output = step.Say
			break
		}
		call := *step.Call
		tool, known := byName[call.Name]
		var out map[string]any
		switch {
		case !known:
			call.Status, out = "not_allowed", map[string]any{"ok": false, "error": call.Name + " is not on this agent's tool list."}
		case NeedsApproval[call.Name]:
			approved, answered := approve(ctx, call)
			switch {
			case !answered:
				call.Status = "pending"
				res.ToolCalls = append(res.ToolCalls, call)
				res.AwaitingApproval = true
				res.Output = "This needs approval from a person before it can go ahead: " + call.Name + ". It is waiting; nothing has been changed."
				span.SetAttributes(attribute.String("agent.gate", "pending"))
				return res, nil
			case approved:
				call.Status, out = "ok", runTool(ctx, tool, call.Args)
			default:
				call.Status, out = "denied", map[string]any{"ok": false, "error": "A person declined this action. Do not retry it."}
			}
		default:
			call.Status, out = "ok", runTool(ctx, tool, call.Args)
		}
		if call.Status == "ok" {
			call.Result = out // what the tool returned: the grounded check and the effects read it
		}
		res.ToolCalls = append(res.ToolCalls, call)
		transcript = append(transcript, Turn{Role: "assistant", Text: step.Say, Call: &call}, Turn{Role: "tool", Call: &call, Result: out})
		if turn == MaxTurns-1 {
			res.Output = "I stopped because the turn limit was reached."
		}
	}
	names := make([]string, len(res.ToolCalls))
	for i, c := range res.ToolCalls {
		names[i] = c.Name + ":" + c.Status
	}
	span.SetAttributes(attribute.String("agent.tool_calls", strings.Join(names, ",")), attribute.Int64("gen_ai.usage.input_tokens", res.Usage.InputTokens), attribute.Int64("gen_ai.usage.output_tokens", res.Usage.OutputTokens))
	if ContentInTraces() {
		span.SetAttributes(attribute.String("langfuse.observation.output", res.Output))
	}
	return res, nil
}

// Fixed returns an Approver with a fixed answer; nil means nobody has answered yet.
func Fixed(answer *bool) Approver {
	return func(context.Context, Call) (bool, bool) {
		if answer == nil {
			return false, false
		}
		return *answer, true
	}
}

func toJSON(v any) string { b, _ := json.Marshal(v); return string(b) }

// plain is v as generic JSON (maps, not structs), so the audit chain hashes it with its keys in order, as a reader does.
func plain(v any) any {
	var out any
	_ = json.Unmarshal([]byte(toJSON(v)), &out)
	return out
}
