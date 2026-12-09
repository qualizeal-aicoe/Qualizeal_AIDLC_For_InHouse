// CopilotKit's runtime in front of the desk. The browser talks only to this route; this route talks to the desk's
// AG-UI endpoint (POST /agui) with who is asking, and nothing else: the forwarded headers are an allowlist, and the
// demo header goes only when the page is built for demo users. The desk checks every request itself.
import { HttpAgent } from "@ag-ui/client";
import { CopilotRuntime, createCopilotRuntimeHandler } from "@copilotkit/runtime/v2";

process.env.COPILOTKIT_TELEMETRY_DISABLED ??= "true";       // CopilotKit's usage data stays off (scripts/next.mjs too)

const desk = (process.env.DESK_URL || "http://127.0.0.1:8080").replace(/\/+$/, "");
const demo = process.env.NEXT_PUBLIC_DESK_IDENTITY !== "bearer";

const runtime = new CopilotRuntime({
  agents: { default: new HttpAgent({ url: `${desk}/agui` }) },
  forwardHeaders: { allow: demo ? ["authorization", "x-demo-user"] : ["authorization"] },
});

const handler = createCopilotRuntimeHandler({ runtime, basePath: "/api/copilotkit" });

export const GET = handler;
export const POST = handler;
