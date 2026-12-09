package agent

// The agent over HTTP: ask, answer what waits for a person, and health. A waiting run lives in the state database
// (durable.go), so a restart, a deploy or a rollback does not lose it, and any instance can answer it.
//
//	GET  /health                          {"status": "ok", "waiting": n}: no sign-in, for the container check and the platform
//	POST /ask                {"message"}  the result; a run that waits says so (202), with its thread
//	GET  /runs/{thread}                   how the run stands and what waits (its asker or an approver)
//	POST /runs/{thread}/approve           the result after a person's yes
//	POST /runs/{thread}/decline           the result after a person's no
//	POST /runs/{thread}/decided {"approve"}  in shadow: what a person did about the agent's proposal (rollout.go)
//
// Who is asking comes from the identity provider, never from the body (go-live gate 1, identity.go). The role is the
// first of Access.GroupRoles the person's groups name (gate 2); approving needs one of Access.ApproverGroups, and
// nobody approves a request they made.
//
// Backpressure: at most MaxRunsAtOnce runs at once, QueueLength more waiting up to QueueWaitS for a turn, and
// RatePerMinute requests a minute for each person. Past any of them the answer is 429 with Retry-After, before a run
// starts: a refused request leaves no thread, no state and nothing changed. Every reply is checked against ReplySchema
// before it is sent; one that does not fit is never sent (500, and an audit line).

import (
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"net/http"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
)

const (
	maxBody    = 64 << 10
	maxMessage = 4000
)

var threadID = regexp.MustCompile(`^[0-9a-f]{32}$`)

var callSchema = &Schema{Type: []string{"object"}, Required: []string{"name", "status"}, Properties: map[string]*Schema{
	"name":   {Type: []string{"string"}, MaxLength: intP(200)},
	"status": {Type: []string{"string"}, Enum: []any{"ok", "pending", "denied", "invalid", "proposed", "not_allowed", "failed", "error"}}}}

// ReplySchema is what every reply of a run must fit before it is sent (OWASP LLM05: output checked before it goes on).
var ReplySchema = &Schema{Type: []string{"object"}, Required: []string{"output", "outcome", "thread_id", "tool_calls", "ai_generated"},
	Properties: map[string]*Schema{
		"output":            {Type: []string{"string"}, MaxLength: intP(20000)},
		"outcome":           {Type: []string{"string"}, Enum: []any{"acted", "answered", "refused", "withheld", "awaiting_approval", "proposed", "declined", "failed"}},
		"thread_id":         {Type: []string{"string"}, Pattern: `^[0-9a-f]{32}$`},
		"tool_calls":        {Type: []string{"array"}, MaxItems: intP(50), Items: callSchema},
		"ai_generated":      {Type: []string{"boolean"}},
		"ai_notice":         {Type: []string{"string"}},
		"awaiting_approval": {Type: []string{"boolean"}},
	}}

// Limits is backpressure for the interface: runs at once, a short queue, and a token bucket for each person.
type Limits struct {
	slots     chan struct{}
	queue     chan struct{}
	wait      time.Duration
	perMinute float64
	mu        sync.Mutex
	buckets   map[string][2]float64 // tokens, at (unix seconds)
}

// NewLimits makes the limits: runs at once, places in the queue, how long a place waits, requests a minute per person.
func NewLimits(runs, queue int, waitS float64, perMinute int) *Limits {
	return &Limits{slots: make(chan struct{}, max(1, runs)), queue: make(chan struct{}, max(0, queue)),
		wait: time.Duration(waitS * float64(time.Second)), perMinute: float64(max(1, perMinute)), buckets: map[string][2]float64{}}
}

func (l *Limits) later() int { return max(1, int(math.Ceil(l.wait.Seconds()/2))) }

// Rate is 0 when this person may ask now, else the seconds until they may.
func (l *Limits) Rate(who string) int {
	l.mu.Lock()
	defer l.mu.Unlock()
	now := float64(time.Now().UnixNano()) / 1e9
	b, seen := l.buckets[who]
	if !seen {
		b = [2]float64{l.perMinute, now}
	}
	tokens := math.Min(l.perMinute, b[0]+(now-b[1])*l.perMinute/60)
	if tokens >= 1 {
		l.buckets[who] = [2]float64{tokens - 1, now}
		return 0
	}
	l.buckets[who] = [2]float64{tokens, now}
	return max(1, int(math.Ceil((1-tokens)*60/l.perMinute)))
}

// Enter is 0 with a turn taken (Leave gives it back), else the seconds to wait before trying again.
func (l *Limits) Enter() int {
	select {
	case l.slots <- struct{}{}:
		return 0
	default:
	}
	select {
	case l.queue <- struct{}{}:
	default:
		return l.later()
	}
	defer func() { <-l.queue }()
	t := time.NewTimer(l.wait)
	defer t.Stop()
	select {
	case l.slots <- struct{}{}:
		return 0
	case <-t.C:
		return l.later()
	}
}

// Leave gives a turn back.
func (l *Limits) Leave() { <-l.slots }

func (l *Limits) busy(who string) int {
	if w := l.Rate(who); w > 0 {
		return w
	}
	return l.Enter()
}

func tooMany(w http.ResponseWriter, wait int) {
	w.Header().Set("Retry-After", strconv.Itoa(wait))
	send(w, http.StatusTooManyRequests, map[string]any{"error": "too many requests: try again shortly"})
}

// reply sends a run's result only when it fits ReplySchema.
func reply(w http.ResponseWriter, status int, res Result, who Caller) {
	var v any
	b, _ := json.Marshal(res)
	_ = json.Unmarshal(b, &v)
	if bad := Validate(v, ReplySchema, "reply"); len(bad) > 0 {
		_ = Audit("schema", who.User, res.Role, map[string]any{"run_id": res.Thread, "problems": bad[:min(5, len(bad))]})
		send(w, http.StatusInternalServerError, map[string]any{"error": "the reply did not match its schema, so it was not sent"})
		return
	}
	send(w, status, res)
}

func roleOf(groups []string) string {
	for _, gr := range Access.GroupRoles {
		if slices.Contains(groups, gr[0]) {
			return gr[1]
		}
	}
	return ""
}

func isApprover(groups []string) bool {
	for _, g := range Access.ApproverGroups {
		if slices.Contains(groups, g) {
			return true
		}
	}
	return false
}

func send(w http.ResponseWriter, status int, body any) {
	b, err := json.Marshal(body)
	if err != nil {
		status, b = http.StatusInternalServerError, []byte(`{"error":"the reply could not be written"}`)
	}
	h := w.Header()
	h.Set("Content-Type", "application/json")
	h.Set("X-Content-Type-Options", "nosniff")
	h.Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_, _ = w.Write(b)
}

func fail(w http.ResponseWriter, err error) {
	var r Refused
	if errors.As(err, &r) {
		send(w, r.Status, map[string]any{"error": r.Reason})
		return
	}
	send(w, http.StatusInternalServerError, map[string]any{"error": fmt.Sprintf("the run failed (%T)", err)})
}

func caller(r *http.Request, keys []JWK) (Caller, error) {
	c := IdentityFromEnv()
	demo := r.Header.Get("X-Demo-User")
	if c.Mode == "demo" {
		if _, ok := Access.DemoUsers[demo]; !ok {
			names := make([]string, 0, len(Access.DemoUsers))
			for n := range Access.DemoUsers {
				names = append(names, n)
			}
			sort.Strings(names)
			return Caller{}, Refused{401, "name a demo user in X-Demo-User: " + strings.Join(names, ", ")}
		}
	}
	return Identify(r.Context(), c, r.Header, r.RemoteAddr, demo, Access.DemoUsers[demo], keys)
}

func waitingFor(calls []Call) []map[string]any {
	out := []map[string]any{}
	for _, c := range calls {
		out = append(out, map[string]any{"name": c.Name, "args": c.Args})
	}
	return out
}

// NewServer is the HTTP interface, with the limits from the policy. keys, when given, stand in for the identity
// provider's published keys (tests).
func NewServer(keys []JWK) http.Handler {
	return NewServerWith(keys, NewLimits(MaxRunsAtOnce, QueueLength, QueueWaitS, RatePerMinute))
}

// NewServerWith is NewServer with the given limits.
func NewServerWith(keys []JWK, lim *Limits) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		runs, err := Waiting()
		if err != nil {
			send(w, http.StatusServiceUnavailable, map[string]any{"status": "unavailable", "error": fmt.Sprintf("%T", err)})
			return
		}
		send(w, http.StatusOK, map[string]any{"status": "ok", "waiting": len(runs)})
	})
	mux.HandleFunc("POST /ask", func(w http.ResponseWriter, r *http.Request) {
		who, err := caller(r, keys)
		if err != nil {
			fail(w, err)
			return
		}
		role := roleOf(who.Groups)
		if role == "" {
			send(w, http.StatusForbidden, map[string]any{"error": "none of your groups may use this agent"})
			return
		}
		var body struct {
			Message string `json:"message"`
		}
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&body); err != nil {
			send(w, http.StatusBadRequest, map[string]any{"error": `send JSON: {"message": "..."}`})
			return
		}
		msg := strings.TrimSpace(body.Message)
		if msg == "" || len(msg) > maxMessage {
			send(w, http.StatusBadRequest, map[string]any{"error": fmt.Sprintf("the message must be 1 to %d characters", maxMessage)})
			return
		}
		if wait := lim.busy(who.User); wait > 0 {
			tooMany(w, wait)
			return
		}
		res, err := RunAs(r.Context(), NewModel(), msg, Fixed(nil), Who{Role: role, Actor: who.User})
		lim.Leave()
		if err != nil {
			fail(w, err)
			return
		}
		status := http.StatusOK
		if res.AwaitingApproval {
			status = http.StatusAccepted
		}
		reply(w, status, res, who)
	})
	mux.HandleFunc("GET /runs/{thread}", func(w http.ResponseWriter, r *http.Request) {
		who, err := caller(r, keys)
		if err != nil {
			fail(w, err)
			return
		}
		t := r.PathValue("thread")
		s, err := loadRun(t)
		if err != nil {
			fail(w, err)
			return
		}
		if s == nil || (s.Actor != who.User && !isApprover(who.Groups)) {
			send(w, http.StatusNotFound, map[string]any{"error": "no such run"})
			return
		}
		send(w, http.StatusOK, map[string]any{"thread": s.Thread, "status": s.Status, "asked_by": s.Actor, "role": s.Role,
			"waiting_for": waitingFor(s.Pending), "answered_by": orNull(s.AnsweredBy), "result": s.Answer})
	})
	mux.HandleFunc("POST /runs/{thread}/{verb}", func(w http.ResponseWriter, r *http.Request) {
		verb := r.PathValue("verb")
		if verb != "approve" && verb != "decline" && verb != "decided" {
			send(w, http.StatusNotFound, map[string]any{"error": "not found"})
			return
		}
		who, err := caller(r, keys)
		if err != nil {
			fail(w, err)
			return
		}
		if !isApprover(who.Groups) {
			send(w, http.StatusForbidden, map[string]any{"error": "only an approver may answer a waiting action"})
			return
		}
		t := r.PathValue("thread")
		s, err := loadRun(t)
		if err != nil {
			fail(w, err)
			return
		}
		if s == nil {
			send(w, http.StatusNotFound, map[string]any{"error": "no such run"})
			return
		}
		if s.Actor == who.User && !Access.SelfApproval {
			send(w, http.StatusForbidden, map[string]any{"error": "nobody approves a request they made: ask another approver"})
			return
		}
		if verb == "decided" { // shadow: what a person did about the agent's proposal, kept as the agent's record; nothing runs
			decided(w, r, s, who)
			return
		}
		if s.Status != "awaiting_approval" {
			send(w, http.StatusConflict, map[string]any{"error": "the run is " + s.Status + ", not waiting", "answered_by": orNull(s.AnsweredBy)})
			return
		}
		if wait := lim.busy(who.User); wait > 0 {
			tooMany(w, wait)
			return
		}
		res, err := Answer(r.Context(), t, verb == "approve", who.User)
		lim.Leave()
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, http.StatusOK, res, who)
	})
	mux.HandleFunc("/", func(w http.ResponseWriter, _ *http.Request) {
		send(w, http.StatusNotFound, map[string]any{"error": "not found"})
	})
	return mux
}

func decided(w http.ResponseWriter, r *http.Request, s *Saved, who Caller) {
	if s.Status != "proposed" {
		send(w, http.StatusConflict, map[string]any{"error": "the run is " + s.Status + ", not a proposal"})
		return
	}
	var body struct {
		Approve *bool `json:"approve"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&body); err != nil || body.Approve == nil {
		send(w, http.StatusBadRequest, map[string]any{"error": `send JSON: {"approve": true} when you did what the agent proposed, false when not`})
		return
	}
	n, err := Decide(s.Thread, *body.Approve, who.User, "shadow")
	if err != nil {
		fail(w, err)
		return
	}
	if n == 0 {
		send(w, http.StatusConflict, map[string]any{"error": "what was done about this proposal is already recorded"})
		return
	}
	_ = Audit("decided", who.User, s.Role, map[string]any{"run_id": s.Thread, "approve": *body.Approve, "mode": "shadow"})
	recorded := "decline"
	if *body.Approve {
		recorded = "approve"
	}
	send(w, http.StatusOK, map[string]any{"thread": s.Thread, "recorded": recorded, "by": who.User})
}

// loadRun is Load for a thread named in a request: anything that is not a thread is no run.
func loadRun(t string) (*Saved, error) {
	if !threadID.MatchString(t) {
		return nil, nil
	}
	return Load(t)
}

// Health is the image's health check: a server here must answer /health; with none running (the image answers one
// question or runs its gold set instead), the state database must open. 0 is healthy.
func Health(port int) int {
	client := http.Client{Timeout: 5 * time.Second}
	resp, err := client.Get(fmt.Sprintf("http://127.0.0.1:%d/health", port))
	if err != nil {
		if !errors.Is(err, syscall.ECONNREFUSED) {
			return 1
		}
		db, err := OpenState()
		if err != nil {
			return 1
		}
		_ = db.Close()
		return 0
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return 1
	}
	return 0
}
