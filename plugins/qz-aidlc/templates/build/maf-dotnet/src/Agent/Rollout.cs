using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Data.Sqlite;

namespace OrderAgent;

/// <summary>
/// Trust before automation: how far the agent may act on its own. One setting, Policy.RolloutDefault (or AGENT_ROLLOUT):
///
///   shadow  The agent proposes and nothing runs. What it would have done is kept as a proposal, and a person records
///           what they did (POST /runs/{thread}/decided), so the agent builds a record against people before it acts.
///   assist  Every action that changes something waits for a person: the default, and where every agent starts.
///   auto    An action runs without a person only when every rule below holds; otherwise it waits, as in assist:
///             - the tool may run on its own at all, within its amount limit (Policy.AutoLimits)
///             - the order numbers and amounts in its arguments came from the person or a tool, none made up
///             - neither filter found anything in the message (no masked number, no secret)
///             - the role may act on its own (Policy.AutoRoles)
///             - on this tool, people agreed with the agent's proposals at least Policy.AutoMatchFloor of the time over
///               at least Policy.AutoMinCases decisions (the last Policy.AutoWindow of them)
///
/// Before any of that, at the gate: a call whose arguments fail their schema (Policy.ToolArgs) is refused there and
/// then, so a person is never asked to approve it and nothing runs.
///
/// Each proposal, and what a person decided about it, is a row in the state database's decisions table: approve or
/// decline in assist, a person's record in shadow, and "auto" where the rules let it run, which never counts as a
/// person agreeing.
/// </summary>
public static class Rollout
{
    /// <summary>What the rollout did with a run: the mode, whether the rules let it act alone, and why not.</summary>
    public sealed record State(string mode,
        [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? auto = null,
        [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] List<string>? why = null);

    /// <summary>The agent's record on one tool: how many of its last proposals people decided, and how many they agreed with.</summary>
    public sealed record Record(string tool, int cases, int matched, double? rate);

    public const string ShadowText = "Proposed for a person to decide: {0}. Nothing has been changed; the proposal is kept with this run, and a person records what they did.";
    public const string RefusedText = "That was refused before anything ran: {0}. Nothing has been changed.";

    /// <summary>The rollout mode now: AGENT_ROLLOUT, else Policy.RolloutDefault. Anything else is assist (fail safe).</summary>
    public static string Mode()
    {
        string m = (Environment.GetEnvironmentVariable("AGENT_ROLLOUT") ?? "").Trim().ToLowerInvariant();
        if (m.Length == 0) m = Policy.RolloutDefault;
        return m is "shadow" or "assist" or "auto" ? m : "assist";
    }

    internal static string ShortName(string name) =>
        name.Contains("__", StringComparison.Ordinal) ? name[(name.LastIndexOf("__", StringComparison.Ordinal) + 2)..] : name;

    private static string Value(object? v)
    {
        JsonElement e = v is JsonElement je ? je : JsonSerializer.SerializeToElement(v);
        return e.ValueKind switch
        {
            JsonValueKind.String => e.GetString() ?? "",
            JsonValueKind.Number when e.GetDouble() is var d && d != Math.Floor(d) => d.ToString("0.00", CultureInfo.InvariantCulture),
            _ => e.GetRawText(),
        };
    }

    /// <summary>An argument as the grounded check reads it: a number always with two places, so 129 is checked as 129.00.</summary>
    private static string Fact(object? v)
    {
        JsonElement e = v is JsonElement je ? je : JsonSerializer.SerializeToElement(v);
        return e.ValueKind switch
        {
            JsonValueKind.String => e.GetString() ?? "",
            JsonValueKind.Number => e.GetDouble().ToString("0.00", CultureInfo.InvariantCulture),
            _ => e.GetRawText(),
        };
    }

    private static decimal? Number(object? v)
    {
        JsonElement e = v is JsonElement je ? je : JsonSerializer.SerializeToElement(v);
        return e.ValueKind == JsonValueKind.Number && e.TryGetDecimal(out decimal d) ? d : null;
    }

    private static IEnumerable<KeyValuePair<string, object?>> Facts(IDictionary<string, object?>? args) =>
        (args ?? new Dictionary<string, object?>()).Where(kv => kv.Key != "reason").OrderBy(kv => kv.Key, StringComparer.Ordinal);

    private static string Describe(IEnumerable<ToolCall> calls)
    {
        List<string> out_ = [.. calls.Select(c =>
        {
            string args = string.Join(", ", Facts(c.args).Select(kv => $"{kv.Key} {Value(kv.Value)}"));
            return args.Length > 0 ? $"{ShortName(c.name)} ({args})" : ShortName(c.name);
        })];
        return out_.Count > 0 ? string.Join("; ", out_) : "an action";
    }

    /// <summary>Settles a run that stopped at the approval gate, before it is kept: a call with arguments that fail their
    /// schema is refused here (nobody is asked); in shadow, every waiting call becomes a proposal and the run ends. In
    /// assist and auto the run still waits; AfterWait decides whether auto may answer it.</summary>
    public static RunResult AtGate(RunResult r)
    {
        List<ToolCall> calls = [.. r.tool_calls];
        List<int> pending = [.. Enumerable.Range(0, calls.Count).Where(i => calls[i].status == "pending")];
        if (pending.Count == 0) return r;
        List<string> why = [];
        foreach (int i in pending)
        {
            List<string> bad = Guardrails.CheckArgs(calls[i].name, calls[i].args);
            if (bad.Count == 0) continue;
            calls[i] = calls[i] with { error = string.Join("; ", bad) };
            why.Add($"{ShortName(calls[i].name)}: {calls[i].error}");
        }

        if (why.Count > 0)
        {
            foreach (int i in pending) calls[i] = calls[i] with { status = calls[i].error is not null ? "invalid" : "denied" };   // never asked: nothing is done
            Dictionary<string, List<string>> guard = r.guard is null ? new() { ["input"] = [], ["output"] = [] } : new(r.guard);
            guard["arguments"] = why;
            return r with
            {
                tool_calls = calls, awaiting_approval = false, ai_generated = false, guard = guard,
                output = string.Format(CultureInfo.InvariantCulture, RefusedText, string.Join("; ", why)), rollout = new State(Mode(), false),
            };
        }

        string mode = Mode();
        if (mode != "shadow") return r with { rollout = new State(mode) };
        List<ToolCall> proposed = [.. pending.Select(i => calls[i])];
        Propose(r.thread_id!, proposed, "shadow");   // a person's record of what they did settles it later
        foreach (int i in pending) calls[i] = calls[i] with { status = "proposed" };
        return r with
        {
            tool_calls = calls, awaiting_approval = false, proposed = true, ai_generated = false,
            output = string.Format(CultureInfo.InvariantCulture, ShadowText, Describe(proposed)), rollout = new State(mode),
        };
    }

    /// <summary>Records the proposals of a run kept waiting for a person; in auto, when every rule holds for every call,
    /// answers it at once (approver "auto"), and otherwise says why it waits.</summary>
    public static async Task<RunResult> AfterWait(RunResult r, string message, string role)
    {
        List<ToolCall> pending = [.. r.tool_calls.Where(c => c.status == "pending")];
        string mode = Mode();
        Propose(r.thread_id!, pending, mode);
        if (mode != "auto") return r;
        List<string> why = [.. pending.SelectMany(c => Reasons(c, r, message, role))];
        if (why.Count > 0) return r with { rollout = new State("auto", false, why) };
        return await OrderSupport.AnswerAsync(r.thread_id!, true, "auto");
    }

    /// <summary>Records the agent's proposals for a thread.</summary>
    public static void Propose(string thread, IEnumerable<ToolCall> calls, string mode)
    {
        using SqliteConnection db = Durable.Connect();
        foreach (ToolCall c in calls)
        {
            Durable.Execute(db, "INSERT INTO decisions (thread, tool, args, mode, proposed) VALUES ($p0, $p1, $p2, $p3, $p4)",
                thread, ShortName(c.name), Guardrails.Mask(JsonSerializer.Serialize(c.args ?? new Dictionary<string, object?>())).Text, mode, Durable.Now());
        }
    }

    /// <summary>Records what a person (or the rules, how "auto") decided about a thread's open proposals; returns how many it settled.</summary>
    public static int Decide(string thread, bool approve, string by, string how)
    {
        using SqliteConnection db = Durable.Connect();
        return Durable.Execute(db, "UPDATE decisions SET decided = $p0, approve = $p1, by = $p2, how = $p3 WHERE thread = $p4 AND decided IS NULL",
            Durable.Now(), approve ? 1 : 0, by, how, thread);
    }

    /// <summary>A thread's proposals nobody has decided yet.</summary>
    public static List<string> OpenProposals(string thread)
    {
        using SqliteConnection db = Durable.Connect();
        using SqliteCommand cmd = Durable.Command(db, "SELECT tool FROM decisions WHERE thread = $p0 AND decided IS NULL ORDER BY id", thread);
        using SqliteDataReader rows = cmd.ExecuteReader();
        List<string> out_ = [];
        while (rows.Read()) out_.Add(rows.GetString(0));
        return out_;
    }

    /// <summary>The agent's record on one tool, from people's decisions only.</summary>
    public static Record RecordOf(string tool)
    {
        string name = ShortName(tool);
        using SqliteConnection db = Durable.Connect();
        using SqliteCommand cmd = Durable.Command(db, """
            SELECT approve FROM decisions WHERE tool = $p0 AND decided IS NOT NULL AND how IN ('person', 'shadow') ORDER BY id DESC LIMIT $p1
            """, name, Policy.AutoWindow);
        using SqliteDataReader rows = cmd.ExecuteReader();
        int cases = 0, matched = 0;
        while (rows.Read())
        {
            cases++;
            if (!rows.IsDBNull(0) && rows.GetInt64(0) == 1) matched++;
        }

        return new Record(name, cases, matched, cases > 0 ? Math.Round((double)matched / cases, 4) : null);
    }

    /// <summary>Why a call may not run on its own; empty when every rule holds.</summary>
    public static List<string> Reasons(ToolCall c, RunResult r, string message, string role)
    {
        string name = ShortName(c.name);
        object? amountArg = c.args is not null && c.args.TryGetValue("amount", out object? a) ? a : null;
        List<string> why = [];
        if (!Policy.AutoLimits.TryGetValue(name, out decimal? limit))
        {
            why.Add($"{name} never runs on its own (Policy.AutoLimits)");
        }
        else if (limit is { } most && !(Number(amountArg) is { } amount && amount <= most))
        {
            string named = amountArg is null ? "none" : Value(amountArg);
            why.Add($"the amount {named} is over the limit for acting alone ({most.ToString("0.00", CultureInfo.InvariantCulture)})");
        }

        if (!Policy.AutoRoles.Contains(role)) why.Add($"the role '{role}' does not act on its own (Policy.AutoRoles)");
        List<string> found = [.. r.guard?.GetValueOrDefault("input") ?? [], .. r.guard?.GetValueOrDefault("output") ?? []];
        if (found.Count > 0) why.Add("a filter found something in the message: " + string.Join(", ", found));
        List<string> sources = [message, Policy.System, .. r.tool_calls.Where(x => x.result is not null).Select(x => x.result!.Value.GetRawText())];
        List<string> bad = Guardrails.Ungrounded(string.Join(" ", Facts(c.args).Select(kv => Fact(kv.Value))), sources);
        if (bad.Count > 0) why.Add("not grounded in what the person wrote or a tool returned: " + string.Join(", ", bad));
        Record rec = RecordOf(name);
        if (rec.cases < Policy.AutoMinCases)
            why.Add($"people have decided {rec.cases} of its proposals on {name}; acting alone needs {Policy.AutoMinCases}");
        else if (rec.rate < Policy.AutoMatchFloor)
            why.Add($"people agreed with {Math.Round(rec.rate!.Value * 100)}% of its proposals on {name}; acting alone needs {Math.Round(Policy.AutoMatchFloor * 100)}%");
        return why;
    }
}
