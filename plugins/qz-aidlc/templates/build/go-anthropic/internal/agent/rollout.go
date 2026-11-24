package agent

// Trust before automation: how far the agent may act on its own. One setting, RolloutDefault (or AGENT_ROLLOUT):
//
//	shadow  The agent proposes and nothing runs. What it would have done is kept as a proposal, and a person records
//	        what they did (POST /runs/{thread}/decided), so the agent builds a record against people before it acts.
//	assist  Every action that changes something waits for a person: the default, and where every agent starts.
//	auto    An action runs without a person only when every rule below holds; otherwise it waits, as in assist:
//	          - the tool may run on its own at all, within its amount limit (AutoLimits)
//	          - the order numbers and amounts in its arguments came from the person or a tool, none made up
//	          - neither filter found anything in the message (no masked number, no secret)
//	          - the role may act on its own (AutoRoles)
//	          - on this tool, people agreed with the agent's proposals at least AutoMatchFloor of the time over at
//	            least AutoMinCases decisions (the last AutoWindow of them)
//
// Before any of that, at the gate: a call whose arguments fail their schema (ToolArgs) is refused there and then, so a
// person is never asked to approve it and nothing runs.
//
// Each proposal, and what a person decided about it, is a row in the state database's decisions table: approve or
// decline in assist, a person's record in shadow, and "auto" where the rules let it run, which never counts as a
// person agreeing.

import (
	"fmt"
	"math"
	"os"
	"slices"
	"strings"
)

// Rollout is what the rollout did with a run: the mode, whether the rules let it act alone, and why not.
type Rollout struct {
	Mode string   `json:"mode"`
	Auto *bool    `json:"auto,omitempty"`
	Why  []string `json:"why,omitempty"`
}

// Record is the agent's record on one tool: how many of its last proposals people decided, and how many they agreed with.
type Record struct {
	Tool    string   `json:"tool"`
	Cases   int      `json:"cases"`
	Matched int      `json:"matched"`
	Rate    *float64 `json:"rate"`
}

const (
	shadowText  = "Proposed for a person to decide: %s. Nothing has been changed; the proposal is kept with this run, and a person records what they did."
	refusedText = "That was refused before anything ran: %s. Nothing has been changed."
)

// Mode is the rollout mode now: AGENT_ROLLOUT, else RolloutDefault. Anything else is treated as assist (fail safe).
func Mode() string {
	m := strings.ToLower(strings.TrimSpace(os.Getenv("AGENT_ROLLOUT")))
	if m == "" {
		m = RolloutDefault
	}
	if m == "shadow" || m == "assist" || m == "auto" {
		return m
	}
	return "assist"
}

func shortName(name string) string {
	if i := strings.LastIndex(name, "__"); i >= 0 {
		return name[i+2:]
	}
	return name
}

func describe(calls []Call) string {
	out := []string{}
	for _, c := range calls {
		args := []string{}
		for _, k := range sortedKeys(c.Args) {
			if k == "reason" {
				continue
			}
			if f, ok := number(c.Args[k]); ok && f != math.Trunc(f) {
				args = append(args, fmt.Sprintf("%s %.2f", k, f))
			} else {
				args = append(args, fmt.Sprintf("%s %v", k, c.Args[k]))
			}
		}
		if len(args) > 0 {
			out = append(out, shortName(c.Name)+" ("+strings.Join(args, ", ")+")")
		} else {
			out = append(out, shortName(c.Name))
		}
	}
	if len(out) == 0 {
		return "an action"
	}
	return strings.Join(out, "; ")
}

func sortedKeys(m map[string]any) []string {
	keys := make([]string, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	slices.Sort(keys)
	return keys
}

// AtGate settles a run that stopped at the approval gate, before it is kept: a call with arguments that fail their
// schema is refused here (nobody is asked); in shadow, every waiting call becomes a proposal and the run ends. In assist
// and auto the run still waits; afterWait (agent.go) decides whether auto may answer it.
func AtGate(res *Result) {
	var pending []int
	for i, c := range res.ToolCalls {
		if c.Status == "pending" {
			pending = append(pending, i)
		}
	}
	if len(pending) == 0 {
		return
	}
	no := false
	why := []string{}
	for _, i := range pending {
		if bad := CheckArgs(res.ToolCalls[i].Name, res.ToolCalls[i].Args); len(bad) > 0 {
			res.ToolCalls[i].Error = strings.Join(bad, "; ")
			why = append(why, shortName(res.ToolCalls[i].Name)+": "+res.ToolCalls[i].Error)
		}
	}
	if len(why) > 0 {
		for _, i := range pending {
			if res.ToolCalls[i].Error != "" {
				res.ToolCalls[i].Status = "invalid"
			} else {
				res.ToolCalls[i].Status = "denied" // never asked: the run stops with nothing done
			}
		}
		res.AwaitingApproval, res.AIGenerated = false, false
		res.Output = fmt.Sprintf(refusedText, strings.Join(why, "; "))
		if res.Guard == nil {
			res.Guard = &Guard{Input: []string{}, Output: []string{}}
		}
		res.Guard.Arguments = why
		res.Rollout = &Rollout{Mode: Mode(), Auto: &no}
		return
	}
	m := Mode()
	res.Rollout = &Rollout{Mode: m}
	if m != "shadow" {
		return
	}
	calls := []Call{}
	for _, i := range pending {
		calls = append(calls, res.ToolCalls[i])
	}
	_ = Propose(res.Thread, calls, "shadow") // a person's record of what they did settles it later
	for _, i := range pending {
		res.ToolCalls[i].Status = "proposed"
	}
	res.AwaitingApproval, res.Proposed, res.AIGenerated = false, true, false
	res.Output = fmt.Sprintf(shadowText, describe(calls))
}

// Propose records the agent's proposals for a thread.
func Propose(thread string, calls []Call, mode string) error {
	db, err := OpenState()
	if err != nil {
		return err
	}
	defer db.Close()
	for _, c := range calls {
		if _, err := db.Exec("INSERT INTO decisions (thread, tool, args, mode, proposed) VALUES (?, ?, ?, ?, ?)",
			thread, shortName(c.Name), toJSON(c.Args), mode, now()); err != nil {
			return err
		}
	}
	return nil
}

// Decide records what a person (or the rules, how "auto") decided about a thread's open proposals; it returns how many
// it settled.
func Decide(thread string, approve bool, by, how string) (int64, error) {
	db, err := OpenState()
	if err != nil {
		return 0, err
	}
	defer db.Close()
	yes := 0
	if approve {
		yes = 1
	}
	r, err := db.Exec("UPDATE decisions SET decided = ?, approve = ?, by = ?, how = ? WHERE thread = ? AND decided IS NULL", now(), yes, by, how, thread)
	if err != nil {
		return 0, err
	}
	return r.RowsAffected()
}

// OpenProposals are a thread's proposals nobody has decided yet.
func OpenProposals(thread string) ([]string, error) {
	db, err := OpenState()
	if err != nil {
		return nil, err
	}
	defer db.Close()
	rows, err := db.Query("SELECT tool FROM decisions WHERE thread = ? AND decided IS NULL", thread)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []string{}
	for rows.Next() {
		var t string
		if err := rows.Scan(&t); err != nil {
			return nil, err
		}
		out = append(out, t)
	}
	return out, rows.Err()
}

// RecordOf is the agent's record on one tool, from people's decisions only.
func RecordOf(tool string) (Record, error) {
	rec := Record{Tool: shortName(tool)}
	db, err := OpenState()
	if err != nil {
		return rec, err
	}
	defer db.Close()
	rows, err := db.Query("SELECT approve FROM decisions WHERE tool = ? AND decided IS NOT NULL AND how IN ('person', 'shadow') ORDER BY id DESC LIMIT ?",
		rec.Tool, AutoWindow)
	if err != nil {
		return rec, err
	}
	defer rows.Close()
	for rows.Next() {
		var a int
		if err := rows.Scan(&a); err != nil {
			return rec, err
		}
		rec.Cases++
		if a == 1 {
			rec.Matched++
		}
	}
	if rec.Cases > 0 {
		r := math.Round(float64(rec.Matched)/float64(rec.Cases)*10000) / 10000
		rec.Rate = &r
	}
	return rec, rows.Err()
}

func argFacts(args map[string]any) string {
	out := []string{}
	for _, k := range sortedKeys(args) {
		if k == "reason" {
			continue
		}
		if f, ok := number(args[k]); ok {
			out = append(out, fmt.Sprintf("%.2f", f))
		} else {
			out = append(out, fmt.Sprint(args[k]))
		}
	}
	return strings.Join(out, " ")
}

// Reasons says why a call may not run on its own; empty when every rule holds.
func Reasons(c Call, res Result, message, role string) []string {
	name := shortName(c.Name)
	why := []string{}
	limit, ok := AutoLimits[name]
	switch {
	case !ok:
		why = append(why, name+" never runs on its own (AutoLimits)")
	case limit >= 0:
		if amount, isNum := number(c.Args["amount"]); !isNum || amount > limit {
			why = append(why, fmt.Sprintf("the amount %v is over the limit for acting alone (%.2f)", c.Args["amount"], limit))
		}
	}
	if !slices.Contains(AutoRoles, role) {
		why = append(why, fmt.Sprintf("the role '%s' does not act on its own (AutoRoles)", role))
	}
	if res.Guard != nil && len(res.Guard.Input)+len(res.Guard.Output) > 0 {
		why = append(why, "a filter found something in the message: "+strings.Join(append(append([]string{}, res.Guard.Input...), res.Guard.Output...), ", "))
	}
	sources := []string{message, System}
	for _, x := range res.ToolCalls {
		if x.Result != nil {
			sources = append(sources, toJSON(x.Result))
		}
	}
	if bad := Ungrounded(argFacts(c.Args), sources); len(bad) > 0 {
		why = append(why, "not grounded in what the person wrote or a tool returned: "+strings.Join(bad, ", "))
	}
	rec, err := RecordOf(name)
	switch {
	case err != nil:
		why = append(why, "the agent's record could not be read: "+err.Error())
	case rec.Cases < AutoMinCases:
		why = append(why, fmt.Sprintf("people have decided %d of its proposals on %s; acting alone needs %d", rec.Cases, name, AutoMinCases))
	case *rec.Rate < AutoMatchFloor:
		why = append(why, fmt.Sprintf("people agreed with %d%% of its proposals on %s; acting alone needs %d%%", int(math.Round(*rec.Rate*100)), name,
			int(math.Round(AutoMatchFloor*100))))
	}
	return why
}
