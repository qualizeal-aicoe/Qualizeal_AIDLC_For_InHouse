"use client";
// The Refund Desk in CopilotKit. The chat is CopilotKit's; what the desk did is the run's state (which agents worked,
// the outcome, what waits); a refund an approver may answer arrives as a call to this page's request_approval tool and
// is shown as a card with Approve and Decline. Everything from the desk is shown as text: replies are never rendered
// as Markdown or HTML, so a document the desk quotes cannot put a link, an image or markup on the page.
import {
  CopilotChat,
  CopilotKitProvider,
  ToolCallStatus,
  useAgent,
  useConfigureSuggestions,
  useHumanInTheLoop,
} from "@copilotkit/react-core/v2";
import { useState } from "react";
import { DEMO_USERS, MODE, headersFor } from "@/lib/identity";

const NOTICE = "You're chatting with an AI assistant, not a person.";
const WHAT_WAITS = "What is waiting for my approval?";

type Waiting = { thread?: unknown; summary?: unknown; asked_by?: unknown };
type DeskState = { agents?: unknown; outcome?: unknown; waiting?: Waiting | null };

const text = (v: unknown): string => (typeof v === "string" ? v : "");     // from the desk: text, or nothing

export default function Page() {
  const [who, setWho] = useState<string>(DEMO_USERS[0].id);
  return (
    <div className="page">
      <header className="top">
        <div>
          <h1>Refund Desk</h1>
          <p className="notice" data-testid="notice">{NOTICE}</p>
        </div>
        {MODE === "demo" && (
          <label className="who">
            <span>Signed in as</span>
            <select data-testid="who" value={who} onChange={(e) => setWho(e.target.value)}>
              {DEMO_USERS.map((u) => (
                <option key={u.id} value={u.id}>{u.label}</option>
              ))}
            </select>
          </label>
        )}
      </header>
      {/* Someone else signing in starts a new conversation: the provider, and its thread, start again. */}
      <CopilotKitProvider key={who} runtimeUrl="/api/copilotkit" agentId="default" headers={() => headersFor(who)}>
        <Desk />
      </CopilotKitProvider>
    </div>
  );
}

function Desk() {
  const { agent } = useAgent({ agentId: "default" });
  const state = (agent.state ?? {}) as DeskState;
  const steps = Array.isArray(state.agents) ? state.agents.map(text).filter(Boolean) : [];
  const waiting = state.waiting && typeof state.waiting === "object" ? state.waiting : null;

  useConfigureSuggestions({
    available: "always",
    suggestions: [
      { title: "Where is ORD-1001?", message: "Where is my order ORD-1001?" },
      { title: "Refund ORD-1002", message: "Refund ORD-1002, it arrived damaged" },
      { title: "What waits for me?", message: WHAT_WAITS },
    ],
  }, []);

  useHumanInTheLoop({
    name: "request_approval",
    description: "A person approves or declines a refund the desk is waiting on. The desk sends this to approvers only.",
    render: ApprovalCard,
  }, []);

  return (
    <main className="desk">
      <section className="chat" aria-label="Conversation">
        <CopilotChat
          labels={{ chatInputPlaceholder: "Ask about an order, or for a refund" }}
          messageView={{ assistantMessage: { markdownRenderer: PlainText, toolbarVisible: false } }}
          input={{ addMenuButton: Nothing }}
        />
      </section>
      <aside className="run" aria-label="This run">
        <h2>This run</h2>
        <dl>
          <dt>Steps</dt>
          <dd data-testid="steps">{steps.length ? steps.join(" → ") : "—"}</dd>
          <dt>Outcome</dt>
          <dd data-testid="outcome">{text(state.outcome) || "—"}</dd>
        </dl>
        {waiting && (
          <section className="waiting" data-testid="waiting" aria-label="Waiting for an approver">
            <h3>Waiting for an approver</h3>
            <p data-testid="waiting-summary">{text(waiting.summary)}</p>
            <p data-testid="waiting-by">asked by {text(waiting.asked_by)}</p>
            <p className="hint">An approver answers it here by asking what waits. Nobody approves a refund they asked for.</p>
          </section>
        )}
      </aside>
    </main>
  );
}

// No attachments and no tools menu here, so no add button either.
function Nothing() {
  return null;
}

// The assistant's words as plain text, in place of CopilotKit's Markdown renderer.
function PlainText({ content }: { content: string }) {
  return <p className="reply" data-testid="reply">{text(content)}</p>;
}

type CardProps = {
  args: Partial<Record<string, unknown>>;
  status: ToolCallStatus;
  respond?: (result: unknown) => Promise<void>;
  result?: string;
};

// What an approver answers: what is asked and who asked, and the answer, once. The desk applies it with its own rules
// (an approver only, never the person who asked, and once), whatever this card shows.
function ApprovalCard({ args, status, respond, result }: CardProps) {
  const summary = text(args.summary);
  const askedBy = text(args.asked_by);
  if (status === ToolCallStatus.Complete) {
    let approved = false;
    try { approved = JSON.parse(result ?? "{}").approve === true; } catch { /* not ours: say declined */ }
    return (
      <div className="card answered" data-testid="approval" data-state="answered">
        <p className="card-title" data-testid="approval-summary">{summary}</p>
        <p data-testid="approval-answer">{approved ? "You approved it." : "You declined it."}</p>
      </div>
    );
  }
  return (
    <div className="card" data-testid="approval" data-state="open">
      <p className="card-label">Needs your approval</p>
      <p className="card-title" data-testid="approval-summary">{summary}</p>
      <p data-testid="approval-by">Asked by {askedBy}</p>
      <div className="card-actions">
        <button type="button" data-testid="approve" disabled={!respond} onClick={() => respond?.({ approve: true })}>Approve</button>
        <button type="button" data-testid="decline" className="secondary" disabled={!respond} onClick={() => respond?.({ approve: false })}>Decline</button>
      </div>
    </div>
  );
}
