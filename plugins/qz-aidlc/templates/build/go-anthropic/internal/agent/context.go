package agent

// The context window, a cost lever that needs no GPU: what each model call is sent.
//
//   - The stable part first. The instructions and the tool list are the same on every call for a role and go first,
//     with a cache breakpoint (model_anthropic.go), so the provider's prompt cache reuses them; the person's message and
//     the tool results come after. Each result's usage reports the cache hits (cache_read_tokens).
//   - A limit. Past ContextBudget tokens (estimated at four characters a token, no tokenizer download), the middle of
//     the conversation is dropped. What stays: the person's first message (it says what the run is for) and the latest
//     turns, whole: a tool call is never kept without its result, nor a result without its call.

// estimate is tokens, roughly: four characters each.
func estimate(t Turn) int {
	n := len(t.Text)
	if t.Call != nil {
		n += len(toJSON(t.Call.Args)) + len(t.Call.Name)
	}
	if t.Result != nil {
		n += len(toJSON(t.Result))
	}
	return (n + 3) / 4
}

// TrimTurns returns the transcript without its middle when it is over budget: everything up to the person's first
// message, then the latest whole turns that fit (an assistant's tool call with the tool's answer). At least the last
// turn is kept, even when it alone is over budget.
func TrimTurns(transcript []Turn, budget int) []Turn {
	total := 0
	for _, t := range transcript {
		total += estimate(t)
	}
	if total <= budget || len(transcript) < 3 {
		return transcript
	}
	first := 0
	for i, t := range transcript {
		if t.Role == "user" {
			first = i
			break
		}
	}
	head, rest := transcript[:first+1], transcript[first+1:]
	var groups [][]Turn
	for i := 0; i < len(rest); {
		g := []Turn{rest[i]}
		i++
		if g[0].Role == "assistant" && g[0].Call != nil {
			for i < len(rest) && rest[i].Role == "tool" && rest[i].Call != nil && rest[i].Call.ID == g[0].Call.ID {
				g = append(g, rest[i])
				i++
			}
		}
		groups = append(groups, g)
	}
	used := 0
	for _, t := range head {
		used += estimate(t)
	}
	var kept [][]Turn
	for i := len(groups) - 1; i >= 0; i-- {
		s := 0
		for _, t := range groups[i] {
			s += estimate(t)
		}
		if len(kept) > 0 && used+s > budget {
			break
		}
		kept = append([][]Turn{groups[i]}, kept...)
		used += s
	}
	for len(kept) > 1 && kept[0][0].Role == "tool" { // a result whose call was dropped goes too
		kept = kept[1:]
	}
	out := append([]Turn{}, head...)
	for _, g := range kept {
		out = append(out, g...)
	}
	return out
}
