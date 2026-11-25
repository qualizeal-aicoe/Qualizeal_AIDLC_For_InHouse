# With and without the Studio: 2026-11-25 (UTC)

Model `claude-standin`, Claude Code 2.1.332, Studio 1.12.0, 3 run(s) per task and condition, medians shown. A scripted stand-in played the model: every session does the same work, so the score says nothing; the tokens are estimated from each request's size and show the context each condition carries; the time includes the hooks.

| Task | Measure | Plain Claude Code | With the Studio | Studio |
|---|---|---|---|---|
| fix | Score (hidden tests passed, or planted problems found) | 100% | 100% | same |
| fix | Context on the first request (tokens, estimated) | 13,477 | 16,839 | worse (25%) |
| fix | Tokens (input, output, cache writes) | 85,390 | 105,568 | worse (24%) |
| fix | Cached tokens read | 0 | 0 | same |
| fix | Time (seconds) | 1.2 | 3.8 | worse (217%) |
| fix | Turns | 6 | 6 | same |
| fix | Calls refused | 0 | 0 | same |
| feature | Score (hidden tests passed, or planted problems found) | 100% | 100% | same |
| feature | Context on the first request (tokens, estimated) | 13,509 | 16,908 | worse (25%) |
| feature | Tokens (input, output, cache writes) | 85,814 | 106,229 | worse (24%) |
| feature | Cached tokens read | 0 | 0 | same |
| feature | Time (seconds) | 1.2 | 3.7 | worse (208%) |
| feature | Turns | 6 | 6 | same |
| feature | Calls refused | 0 | 0 | same |
| review | Score (hidden tests passed, or planted problems found) | 100% | 100% | same |
| review | Context on the first request (tokens, estimated) | 13,504 | 16,866 | worse (25%) |
| review | Tokens (input, output, cache writes) | 27,630 | 34,354 | worse (24%) |
| review | Cached tokens read | 0 | 0 | same |
| review | Time (seconds) | 1 | 2.4 | worse (140%) |
| review | Turns | 2 | 2 | same |
| review | Calls refused | 0 | 0 | same |
| rag | Score (hidden tests passed, or planted problems found) | 100% | 100% | same |
| rag | Context on the first request (tokens, estimated) | 13,494 | 16,855 | worse (25%) |
| rag | Tokens (input, output, cache writes) | 87,700 | 107,878 | worse (23%) |
| rag | Cached tokens read | 0 | 0 | same |
| rag | Time (seconds) | 1.3 | 3.8 | worse (192%) |
| rag | Turns | 6 | 6 | same |
| rag | Calls refused | 0 | 0 | same |

## Where the Studio did worse

- fix: context on the first request, 13,477 plain against 16,839 with the Studio
- fix: tokens, 85,390 plain against 105,568 with the Studio
- fix: time, 1.2 plain against 3.8 with the Studio
- feature: context on the first request, 13,509 plain against 16,908 with the Studio
- feature: tokens, 85,814 plain against 106,229 with the Studio
- feature: time, 1.2 plain against 3.7 with the Studio
- review: context on the first request, 13,504 plain against 16,866 with the Studio
- review: tokens, 27,630 plain against 34,354 with the Studio
- review: time, 1 plain against 2.4 with the Studio
- rag: context on the first request, 13,494 plain against 16,855 with the Studio
- rag: tokens, 87,700 plain against 107,878 with the Studio
- rag: time, 1.3 plain against 3.8 with the Studio

## What the first request carries

Claude Code builds this request before any model answers, so these sizes hold for a real model too (estimated at four characters a token). The messages hold Claude Code's reminders, the lists of skills and agents, the hooks' context and the prompt; MCP tools are named there and their definitions sent only when the model asks for one.

| Condition | System prompt | Tool definitions | Tools sent | Messages | MCP tools named, loaded when used |
|---|---|---|---|---|---|
| Plain Claude Code | 1,734 | 9,005 | 14 | 2,890 | 0 |
| With the Studio | 1,734 | 9,005 | 14 | 6,258 | 55 |
