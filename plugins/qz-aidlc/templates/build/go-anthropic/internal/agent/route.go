package agent

// Model routing, a cost lever chosen by evidence. A request goes to the small model only for a kind of request that
// `qz eval route` showed the small model passes on the gold set (evals/route.json, "small_for"), and only when a small
// model is set. A request that could move money (hard, in policy.go) always goes to the main model. With no route
// file, every request does, so nothing moves to a cheaper model on a guess.
//
// The kind of a request is a rule, not a model call: money, knowledge (how things are done here), lookup (an order
// number) or other. AGENT_ROUTE_FORCE=small or main sends every request to one model: that is how `qz eval route` runs
// the gold set on each.

import (
	"encoding/json"
	"os"
	"slices"
	"strings"
	"sync"
)

// Route is which kind of request a message is, and which model it goes to (small or main).
type Route struct {
	Kind  string `json:"kind"`
	Model string `json:"model"`
}

var routeCache struct {
	sync.Mutex
	key  string
	data struct {
		SmallFor []string `json:"small_for"`
	}
}

// Kind is the kind of a request, by rule.
func Kind(message string) string {
	switch {
	case hard.MatchString(message):
		return "money"
	case knowledgeRx.MatchString(message) && !orderRx.MatchString(message):
		return "knowledge"
	case orderRx.MatchString(message):
		return "lookup"
	}
	return "other"
}

// smallFor reads evals/route.json (AGENT_ROUTE_FILE) again only when it changes; none when there is no file.
func smallFor() []string {
	p := os.Getenv("AGENT_ROUTE_FILE")
	if p == "" {
		p = "evals/route.json"
	}
	st, err := os.Stat(p)
	if err != nil {
		return nil
	}
	key := p + ":" + st.ModTime().String()
	routeCache.Lock()
	defer routeCache.Unlock()
	if routeCache.key != key {
		routeCache.key = key
		routeCache.data.SmallFor = nil
		if b, err := os.ReadFile(p); err == nil {
			_ = json.Unmarshal(b, &routeCache.data)
		}
	}
	return routeCache.data.SmallFor
}

// SmallOK says whether this kind of request may go to the small model.
func SmallOK(kind string) bool {
	switch strings.ToLower(strings.TrimSpace(os.Getenv("AGENT_ROUTE_FORCE"))) {
	case "small":
		return true
	case "main":
		return false
	}
	return kind != "money" && slices.Contains(smallFor(), kind)
}

// Choose is the model for a message: small only when it is set, differs from main and the route allows it.
func Choose(message, main, small string) string {
	if small != "" && small != main && SmallOK(Kind(message)) {
		return small
	}
	return main
}

// RouteOf is the route a message takes.
func RouteOf(message string) Route {
	k := Kind(message)
	if SmallOK(k) {
		return Route{Kind: k, Model: "small"}
	}
	return Route{Kind: k, Model: "main"}
}
