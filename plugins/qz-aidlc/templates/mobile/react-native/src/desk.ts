/* The Refund Desk's HTTP interface, for the phone: ask, see what waits, answer it, and health. Every reply is data:
   the screen shows it as text. Who is asking is a bearer token when there is one, else a demo user (debug builds). */
export type Outcome = "answered" | "awaiting_approval" | "acted" | "refused" | "declined" | "error" | (string & {});

export interface Step {
  agent: string;
  did?: string;
}

export interface Result {
  output?: string;
  error?: string;
  outcome?: Outcome;
  agents?: Step[];
  thread_id?: string;
  answered_by?: string;
}

export interface Waiting {
  thread: string;
  asked_by?: string;
  message?: string;
  waiting_for?: { name: string; args?: Record<string, unknown> }[];
}

export interface Identity {
  demoUser?: string;
  token?: () => Promise<string | null>;
}

export type FetchLike = (url: string, init?: RequestInit) => Promise<Response>;

export class DeskError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export const NOT_ANSWERING = "The desk is not answering.";
export const APPROVERS = new Set(["ana"]);

export class DeskClient {
  constructor(private readonly base: string, private readonly who: Identity, private readonly fetchFn: FetchLike = fetch) {}

  private async call(method: string, path: string, body?: unknown): Promise<{ status: number; data: any }> {
    const headers: Record<string, string> = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const token = this.who.token ? await this.who.token() : null;
    if (token) headers["Authorization"] = `Bearer ${token}`;
    else if (this.who.demoUser) headers["X-Demo-User"] = this.who.demoUser;
    let r: Response;
    try {
      r = await this.fetchFn(this.base.replace(/\/+$/, "") + path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new DeskError(NOT_ANSWERING, 0);
    }
    const text = await r.text();
    let data: any = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { error: "The desk sent something that is not JSON." };
    }
    return { status: r.status, data };
  }

  async ask(message: string): Promise<Result> {
    const { status, data } = await this.call("POST", "/ask", { message });
    if (status === 200 || status === 202) return data as Result;
    return { outcome: "error", error: data.error || `The desk answered ${status}.` };
  }

  async waiting(): Promise<Waiting[]> {
    const { status, data } = await this.call("GET", "/runs");
    if (status !== 200) throw new DeskError(data.error || `The desk answered ${status}.`, status);
    return (data.waiting || []) as Waiting[];
  }

  async answer(thread: string, approve: boolean): Promise<Result> {
    const { status, data } = await this.call("POST", `/runs/${encodeURIComponent(thread)}/${approve ? "approve" : "decline"}`);
    if (status === 200) return data as Result;
    throw new DeskError(data.error || `The desk answered ${status}.`, status);
  }

  async health(): Promise<{ waiting: number }> {
    const { status, data } = await this.call("GET", "/health");
    if (status !== 200) throw new DeskError(`The desk answered ${status}.`, status);
    return { waiting: Number(data.waiting || 0) };
  }
}

export function describe(w: Waiting): string {
  const p = (w.waiting_for || [])[0] || { name: "", args: {} };
  const args = (p.args || {}) as Record<string, unknown>;
  const what =
    p.name === "issue_refund" ? `Refund ${Number(args.amount || 0).toFixed(2)} on ${String(args.order_id || "?")}` : p.name || "an action";
  return `${what} · asked by ${w.asked_by || "?"}`;
}

export function chain(agents?: Step[]): string {
  const names = (agents || []).map((a) => a.agent);
  return names.filter((n, i) => i === 0 || n !== names[i - 1]).join(" → ");
}
