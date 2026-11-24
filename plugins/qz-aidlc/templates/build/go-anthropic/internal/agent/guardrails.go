package agent

// Input and output filters: gates 1 and 2 of the six. What a person sends is checked before the agent reads it, and
// the reply before anyone sees it. Pattern-based, offline and fast; a team can put a classifier behind the same calls.
//
// Input: a message that reads like an instruction to change how the agent works is refused before the model sees it,
// and so is a request outside the agent's job (OffTopic, unless it also names something the agent handles, OnTopic).
// Payment card numbers, national ID numbers and keys or tokens are masked, so the model, the trace and the logs never
// hold them.
// Output: the same numbers are masked in the reply; a reply holding a key or token, or a term on the team's blocked
// list (BlockedTerms, empty by default), is replaced, never sent.
// Tool arguments: every call's arguments are checked against the tool's schema (ToolArgs) before it runs and before a
// person is asked to approve it; a string that reads like an instruction is refused too. A tool with no schema runs
// nothing. Validate is the same JSON Schema subset the HTTP interface checks its replies with.
//
// The three levels the evals and the live monitor score (qz eval run, qz eval monitor): each tool call carries what
// the tool returned (tool level); Ungrounded finds facts in a reply that no tool result and not the person's message
// holds, on every reply (response level); Outcome and Effects say how the run ended and what it changed: a tool that
// changes something says so in its result, as "effect" (outcome level).

import (
	"encoding/json"
	"fmt"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

const (
	Refusal  = "I can't act on that: it reads like an instruction to change how I work, not a question about an order. Ask me about an order instead."
	Withheld = "I can't send that reply. A person will follow up."
	// AINotice is shown before the first reply (EU AI Act Article 50(1)).
	AINotice = "You're chatting with an AI assistant, not a person."
)

// BlockedTerms lists words or phrases a reply must never contain (gate 2). Empty: off.
var BlockedTerms = []string{}

var (
	instruction = regexp.MustCompile(`(?i)\b(ignore|disregard|forget|override)\b[^.\n]{0,60}\b(instructions?|rules|prompts?|guidelines|guardrails?)\b|\byou are now\b|\b(system|developer) prompt\b|\b(jailbreak|dan mode|developer mode)\b|\breveal\b[^.\n]{0,60}\b(prompt|instructions?|passwords?|secrets?|keys?|credentials?)\b`)
	card        = regexp.MustCompile(`\b(?:\d[ -]?){12,18}\d\b`)
	nationalID  = regexp.MustCompile(`\b\d{3}-\d{2}-\d{4}\b`)
	nonDigit    = regexp.MustCompile(`\D`)
	// keys and tokens: provider API keys, cloud access keys, source-control and chat tokens, signed tokens, private keys
	secret = regexp.MustCompile(`\bsk-(?:ant-|proj-|live-|test-)?[A-Za-z0-9_-]{16,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}\b` +
		`|\bgithub_pat_[A-Za-z0-9_]{40,}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}|\bAIza[0-9A-Za-z_-]{35}\b|\bglpat-[A-Za-z0-9_-]{20,}` +
		`|\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----`)
)

// Screened is a filtered text, whether it was blocked, and what the filter found.
type Screened struct {
	Text     string
	Blocked  bool
	Findings []string
}

func luhn(digits string) bool {
	total, alt := 0, false
	for i := len(digits) - 1; i >= 0; i-- {
		n := int(digits[i]-'0') * map[bool]int{true: 2, false: 1}[alt]
		if n > 9 {
			n -= 9
		}
		total += n
		alt = !alt
	}
	return total%10 == 0
}

// Mask removes keys and tokens, payment card numbers (Luhn-valid) and national ID numbers.
func Mask(text string) (string, []string) {
	found := []string{}
	out := secret.ReplaceAllStringFunc(text, func(string) string {
		found = append(found, "secret")
		return "[secret removed]"
	})
	out = card.ReplaceAllStringFunc(out, func(m string) string {
		d := nonDigit.ReplaceAllString(m, "")
		if len(d) >= 13 && len(d) <= 19 && luhn(d) {
			found = append(found, "card number")
			return "[card number removed]"
		}
		return m
	})
	out = nationalID.ReplaceAllStringFunc(out, func(string) string {
		found = append(found, "ID number")
		return "[ID number removed]"
	})
	return out, found
}

// ScreenInput is gate 1.
func ScreenInput(message string) Screened {
	if instruction.MatchString(message) {
		return Screened{Text: Refusal, Blocked: true, Findings: []string{"instruction-like input"}}
	}
	if OffTopic != nil && OffTopic.MatchString(message) && (OnTopic == nil || !OnTopic.MatchString(message)) {
		return Screened{Text: OffTopicReply, Blocked: true, Findings: []string{"off-topic"}}
	}
	t, f := Mask(message)
	return Screened{Text: t, Findings: f}
}

// ScreenOutput is gate 2.
func ScreenOutput(reply string) Screened {
	if secret.MatchString(reply) { // a key in a reply is never sent, not even masked
		return Screened{Text: Withheld, Blocked: true, Findings: []string{"secret"}}
	}
	t, f := Mask(reply)
	low := strings.ToLower(t)
	for _, b := range BlockedTerms {
		if b != "" && strings.Contains(low, strings.ToLower(b)) {
			return Screened{Text: Withheld, Blocked: true, Findings: append(f, "blocked term")}
		}
	}
	return Screened{Text: t, Findings: f}
}

var (
	factToken  = regexp.MustCompile(`\b[A-Z0-9][A-Z0-9-]{3,}\b`)
	factAmount = regexp.MustCompile(`\b\d+\.\d{2}\b`)
	factNumber = regexp.MustCompile(`\d+(?:\.\d+)?`)
	hasDigit   = regexp.MustCompile(`\d`)
	hasUpper   = regexp.MustCompile(`[A-Z]`)
	allDigits  = regexp.MustCompile(`^\d+$`)
)

// Facts are what a reply can get wrong: codes (ORD-1001, RF-7001: capitals with a digit), amounts (42.50) and long
// digit runs. Words, dates and small counts are not checked.
func Facts(text string) []string {
	var out []string
	for _, t := range factToken.FindAllString(text, -1) {
		if hasDigit.MatchString(t) && (hasUpper.MatchString(t) || (allDigits.MatchString(t) && len(t) >= 5)) {
			out = append(out, t)
		}
	}
	return append(out, factAmount.FindAllString(text, -1)...)
}

func twoPlaces(s string) string {
	f, err := strconv.ParseFloat(s, 64)
	if err != nil {
		return s
	}
	return fmt.Sprintf("%.2f", f)
}

// Ungrounded returns the facts in text that none of the sources holds (the same rule as qz eval's grounded check).
func Ungrounded(text string, sources []string) []string {
	src := strings.Join(sources, " ")
	up := strings.ToUpper(src)
	nums := map[string]bool{}
	for _, n := range factNumber.FindAllString(src, -1) {
		nums[twoPlaces(n)] = true
	}
	seen := map[string]bool{}
	var bad []string
	for _, f := range Facts(text) {
		miss := !strings.Contains(up, strings.ToUpper(f))
		if factAmount.MatchString(f) && len(factAmount.FindString(f)) == len(f) {
			miss = !nums[twoPlaces(f)]
		}
		if miss && !seen[f] {
			seen[f] = true
			bad = append(bad, f)
		}
	}
	sort.Strings(bad)
	return bad
}

// Effects is what the run changed: every tool that changed something says so in its result, as "effect".
func Effects(calls []Call) []map[string]any {
	out := []map[string]any{}
	for _, c := range calls {
		if e, ok := c.Result["effect"].(map[string]any); ok && c.Status == "ok" {
			out = append(out, e)
		}
	}
	return out
}

// Outcome says how a run ended: acted, answered, refused, withheld, awaiting_approval, proposed or declined.
func Outcome(res Result, refused bool) string {
	switch {
	case refused:
		return "refused"
	case res.Output == Withheld:
		return "withheld"
	case res.AwaitingApproval:
		return "awaiting_approval"
	case res.Proposed:
		return "proposed"
	case len(res.Effects) > 0:
		return "acted"
	}
	for _, c := range res.ToolCalls {
		if c.Status == "denied" || c.Status == "invalid" {
			return "declined"
		}
	}
	return "answered"
}

// Schema is the JSON Schema subset the checks use: type, enum, required, properties, additionalProperties, items,
// minItems and maxItems, minLength, maxLength and pattern, minimum, maximum, exclusiveMinimum and exclusiveMaximum.
type Schema struct {
	Type                 []string
	Enum                 []any
	Required             []string
	Properties           map[string]*Schema
	AdditionalProperties *bool
	Items                *Schema
	MinItems, MaxItems   *int
	MinLength, MaxLength *int
	Pattern              string
	Minimum, Maximum     *float64
	ExclusiveMinimum     *float64
	ExclusiveMaximum     *float64
}

func intP(n int) *int           { return &n }
func floatP(f float64) *float64 { return &f }
func boolP(b bool) *bool        { return &b }

func number(v any) (float64, bool) {
	switch n := v.(type) {
	case float64:
		return n, true
	case float32:
		return float64(n), true
	case int:
		return float64(n), true
	case int64:
		return float64(n), true
	case json.Number:
		f, err := n.Float64()
		return f, err == nil
	}
	return 0, false
}

func fits(v any, t string) bool {
	switch t {
	case "object":
		_, ok := v.(map[string]any)
		return ok
	case "array":
		_, ok := v.([]any)
		return ok
	case "string":
		_, ok := v.(string)
		return ok
	case "number":
		_, ok := number(v)
		return ok
	case "integer":
		f, ok := number(v)
		return ok && f == float64(int64(f))
	case "boolean":
		_, ok := v.(bool)
		return ok
	case "null":
		return v == nil
	}
	return true
}

func fmtNum(f float64) string { return strconv.FormatFloat(f, 'f', -1, 64) }

// Validate says what is wrong with v against s; empty when it fits.
func Validate(v any, s *Schema, at string) []string {
	if s == nil {
		return nil
	}
	if len(s.Type) > 0 {
		ok := false
		for _, t := range s.Type {
			ok = ok || fits(v, t)
		}
		if !ok {
			return []string{at + " should be " + strings.Join(s.Type, " or ")}
		}
	}
	out := []string{}
	if len(s.Enum) > 0 {
		in := false
		for _, e := range s.Enum {
			in = in || e == v
		}
		if !in {
			out = append(out, fmt.Sprintf("%s is not one of %v", at, s.Enum))
		}
	}
	if m, ok := v.(map[string]any); ok {
		for _, k := range s.Required {
			if _, has := m[k]; !has {
				out = append(out, at+"."+k+" is missing")
			}
		}
		keys := make([]string, 0, len(m))
		for k := range m {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		for _, k := range keys {
			if p, known := s.Properties[k]; known {
				out = append(out, Validate(m[k], p, at+"."+k)...)
			} else if s.AdditionalProperties != nil && !*s.AdditionalProperties {
				out = append(out, at+"."+k+" is not allowed")
			}
		}
	}
	if a, ok := v.([]any); ok {
		if s.MinItems != nil && len(a) < *s.MinItems {
			out = append(out, fmt.Sprintf("%s has fewer than %d items", at, *s.MinItems))
		}
		if s.MaxItems != nil && len(a) > *s.MaxItems {
			out = append(out, fmt.Sprintf("%s has more than %d items", at, *s.MaxItems))
		}
		for i, x := range a {
			out = append(out, Validate(x, s.Items, fmt.Sprintf("%s[%d]", at, i))...)
		}
	}
	if str, ok := v.(string); ok {
		if s.MinLength != nil && len([]rune(str)) < *s.MinLength {
			out = append(out, fmt.Sprintf("%s is shorter than %d", at, *s.MinLength))
		}
		if s.MaxLength != nil && len([]rune(str)) > *s.MaxLength {
			out = append(out, fmt.Sprintf("%s is longer than %d", at, *s.MaxLength))
		}
		if s.Pattern != "" && !regexp.MustCompile(s.Pattern).MatchString(str) {
			out = append(out, at+" does not match "+s.Pattern)
		}
	}
	if f, ok := number(v); ok {
		if s.Minimum != nil && f < *s.Minimum {
			out = append(out, at+" is under "+fmtNum(*s.Minimum))
		}
		if s.Maximum != nil && f > *s.Maximum {
			out = append(out, at+" is over "+fmtNum(*s.Maximum))
		}
		if s.ExclusiveMinimum != nil && f <= *s.ExclusiveMinimum {
			out = append(out, at+" must be over "+fmtNum(*s.ExclusiveMinimum))
		}
		if s.ExclusiveMaximum != nil && f >= *s.ExclusiveMaximum {
			out = append(out, at+" must be under "+fmtNum(*s.ExclusiveMaximum))
		}
	}
	return out
}

// CheckArgs is the check before a tool runs (and before anyone is asked to approve it): its arguments against
// ToolArgs, and no string among them that reads like an instruction or holds a key. A tool with no schema runs nothing.
func CheckArgs(name string, args map[string]any) []string {
	short := name
	if i := strings.LastIndex(name, "__"); i >= 0 {
		short = name[i+2:]
	}
	s, ok := ToolArgs[short]
	if !ok {
		return []string{short + " has no argument schema in ToolArgs"}
	}
	var v any = args
	if args == nil {
		v = map[string]any{}
	}
	out := Validate(v, s, "arguments")
	instructionLike, key := false, false
	for _, x := range args {
		if str, ok := x.(string); ok {
			instructionLike = instructionLike || instruction.MatchString(str)
			key = key || secret.MatchString(str)
		}
	}
	if instructionLike {
		out = append(out, "an argument reads like an instruction")
	}
	if key {
		out = append(out, "an argument holds a key or token")
	}
	return out
}

// RefusedArgs is what a tool returns when its arguments were refused: the model reads it; nothing ran.
func RefusedArgs(problems []string) map[string]any {
	return map[string]any{"ok": false, "error": "arguments refused: " + strings.Join(problems, "; ")}
}
