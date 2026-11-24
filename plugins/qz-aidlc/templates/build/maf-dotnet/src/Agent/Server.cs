using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace OrderAgent;

/// <summary>
/// The agent over HTTP (ASP.NET Core): ask, answer what waits for a person, and health. A waiting run lives in the
/// state database (Durable.cs), so a restart, a deploy or a rollback does not lose it, and any instance can answer it.
///
///   GET  /health                          {"status": "ok", "waiting": n}: no sign-in, for the container check and the platform
///   POST /ask                {"message"}  the result; a run that waits says so (202), with its thread
///   GET  /runs/{thread}                   how the run stands and what waits (its asker or an approver)
///   POST /runs/{thread}/approve           the result after a person's yes
///   POST /runs/{thread}/decline           the result after a person's no
///   POST /runs/{thread}/decided {"approve"} shadow mode: what a person did about the agent's proposal (nothing runs)
///
/// Who is asking comes from the identity provider, never from the body (go-live gate 1, Identity.cs). The role is the
/// first of Policy.GroupRoles the person's groups name (gate 2); approving needs one of Policy.ApproverGroups, and
/// nobody approves a request they made.
///
/// Backpressure: Policy.MaxRunsAtOnce runs at once, Policy.QueueLength more may wait Policy.QueueWaitS seconds for a
/// turn, and Policy.RatePerMinute requests a minute for each person. Past any of them the answer is 429 with
/// Retry-After, before a run starts: a refused request leaves no thread, no state and nothing changed. Every reply is
/// checked against ReplySchema before it is sent; one that does not fit is never sent (500, and an audit line).
///
///   dotnet run --project src/Agent -- --serve [--host 127.0.0.1] [--port 8080]
/// </summary>
public static partial class Server
{
    private const int MaxBody = 64 * 1024;
    private const int MaxMessage = 4000;
    private static readonly TimeSpan Timeout = TimeSpan.FromSeconds(30);   // a client that sends nothing for this long is dropped

    private static readonly string[] Outcomes = ["acted", "answered", "refused", "withheld", "awaiting_approval", "proposed", "declined", "failed"];
    private static readonly Schema Call = new()
    {
        Type = ["object"], Required = ["name", "status"],
        Properties = new()
        {
            ["name"] = new() { Type = ["string"], MaxLength = 200 },
            ["status"] = new() { Type = ["string"], Enum = ["ok", "pending", "denied", "invalid", "proposed", "not_allowed", "failed", "error"] },
        },
    };

    /// <summary>What a run's reply must be before it is sent (OWASP LLM05, improper output handling).</summary>
    public static readonly Schema ReplySchema = new()
    {
        Type = ["object"], Required = ["output", "outcome", "thread_id", "tool_calls", "ai_generated"],
        Properties = new()
        {
            ["output"] = new() { Type = ["string"], MaxLength = 20000 },
            ["outcome"] = new() { Type = ["string"], Enum = [.. Outcomes] },
            ["thread_id"] = new() { Type = ["string"], Pattern = "^[0-9a-f]{32}$" },
            ["tool_calls"] = new() { Type = ["array"], MaxItems = 50, Items = Call },
            ["ai_generated"] = new() { Type = ["boolean"] },
            ["ai_notice"] = new() { Type = ["string"] },
            ["awaiting_approval"] = new() { Type = ["boolean"] },
        },
    };

    /// <summary>Backpressure for the interface: runs at once, a short queue, and a token bucket for each person.</summary>
    public sealed class Limits(int runs, int queue, double waitS, int perMinute)
    {
        private readonly SemaphoreSlim _slots = new(Math.Max(1, runs), Math.Max(1, runs));
        private readonly int _queue = Math.Max(0, queue);
        private readonly double _waitS = Math.Max(0, waitS);
        private readonly double _perMinute = Math.Max(1, perMinute);
        private readonly Lock _lock = new();
        private readonly Dictionary<string, (double Tokens, long At)> _buckets = [];
        private int _waiting;

        private int Later => Math.Max(1, (int)Math.Ceiling(_waitS / 2));

        /// <summary>0 when this person may ask now, else the seconds until they may.</summary>
        public int Rate(string who)
        {
            lock (_lock)
            {
                long now = Stopwatch.GetTimestamp();
                if (_buckets.Count > 10_000) _buckets.Clear();   // a bounded table: forgetting a bucket only lets a request through
                (double tokens, long at) = _buckets.TryGetValue(who, out var b) ? b : (_perMinute, now);
                tokens = Math.Min(_perMinute, tokens + Stopwatch.GetElapsedTime(at, now).TotalSeconds * _perMinute / 60.0);
                if (tokens >= 1.0)
                {
                    _buckets[who] = (tokens - 1.0, now);
                    return 0;
                }

                _buckets[who] = (tokens, now);
                return Math.Max(1, (int)Math.Ceiling((1.0 - tokens) * 60.0 / _perMinute));
            }
        }

        /// <summary>0 with a turn taken (Leave gives it back), else the seconds to wait before trying again.</summary>
        public async Task<int> EnterAsync()
        {
            if (_slots.Wait(0)) return 0;
            lock (_lock)
            {
                if (_waiting >= _queue) return Later;
                _waiting++;
            }

            bool got;
            try
            {
                got = await _slots.WaitAsync(TimeSpan.FromSeconds(_waitS));
            }
            finally
            {
                lock (_lock) _waiting--;
            }

            return got ? 0 : Later;
        }

        public void Leave() => _slots.Release();

        /// <summary>The limits Policy sets.</summary>
        public static Limits FromPolicy() => new(Policy.MaxRunsAtOnce, Policy.QueueLength, Policy.QueueWaitS, Policy.RatePerMinute);
    }

    [GeneratedRegex("^[0-9a-f]{32}$")]
    private static partial Regex ThreadId();

    private static string? RoleOf(List<string> groups) => Policy.GroupRoles.FirstOrDefault(gr => groups.Contains(gr.Group)).Role;

    private static bool Approver(List<string> groups) => Policy.ApproverGroups.Any(groups.Contains);

    private static IResult Send(int status, object body) =>
        Results.Text(JsonSerializer.Serialize(body), "application/json", statusCode: status);

    private static IResult Fail(Exception e) => e is Refused r
        ? Send(r.Status, new { error = r.Message })
        : Send(500, new { error = $"the run failed ({e.GetType().Name})" });

    private static async Task<Caller> CallerAsync(HttpContext ctx, IReadOnlyList<Jwk>? keys)
    {
        IdentityConf c = IdentityConf.FromEnv();
        string demo = ctx.Request.Headers["X-Demo-User"].ToString();
        if (c.Mode == "demo" && !Policy.DemoUsers.ContainsKey(demo))
            throw new Refused(401, "name a demo user in X-Demo-User: " + string.Join(", ", Policy.DemoUsers.Keys.Order(StringComparer.Ordinal)));
        return await Identity.WhoAsync(c, name => ctx.Request.Headers[name].ToString(), ctx.Connection.RemoteIpAddress, demo,
            Policy.DemoUsers.TryGetValue(demo, out List<string>? g) ? g : [], keys);
    }

    private static Durable.Saved? LoadRun(string thread) => ThreadId().IsMatch(thread) ? Durable.Load(thread) : null;

    /// <summary>0 when this request may run now (a turn is held until Leave), else the Retry-After seconds.</summary>
    private static async Task<int> BusyAsync(Limits lim, string who) => lim.Rate(who) is var wait and > 0 ? wait : await lim.EnterAsync();

    private static IResult TooMany(HttpContext ctx, int wait)
    {
        ctx.Response.Headers["Retry-After"] = wait.ToString(CultureInfo.InvariantCulture);
        return Send(429, new { error = "too many requests: try again shortly" });
    }

    /// <summary>A run's result, sent only when it fits ReplySchema (OWASP LLM05: output checked before it goes on).</summary>
    private static IResult Reply(int status, RunResult r, string user)
    {
        JsonElement body = JsonSerializer.SerializeToElement(r);
        List<string> bad = Schema.Validate(body, ReplySchema, "reply");
        if (bad.Count == 0) return Send(status, body);
        Audit.Append("schema", user, r.role ?? "", new Dictionary<string, object?> { ["run_id"] = r.thread_id ?? "", ["problems"] = bad.Take(5).ToList() });
        return Send(500, new { error = "the reply did not match its schema, so it was not sent" });
    }

    /// <summary>The HTTP interface on host:port (port 0 picks a free one). keys, when given, stand in for the identity
    /// provider's published keys (tests); limits, for Policy's backpressure limits.</summary>
    public static WebApplication Build(string host = "127.0.0.1", int port = 8080, IReadOnlyList<Jwk>? keys = null, Limits? limits = null)
    {
        Limits lim = limits ?? Limits.FromPolicy();
        WebApplicationBuilder b = WebApplication.CreateSlimBuilder();
        b.Logging.ClearProviders();   // the audit log records each run; keep the console quiet
        string bind = IPAddress.TryParse(host, out IPAddress? ip) && ip.AddressFamily == AddressFamily.InterNetworkV6 ? $"[{host}]" : host;
        b.WebHost.UseUrls($"http://{bind}:{port}");
        b.WebHost.ConfigureKestrel(o =>
        {
            o.AddServerHeader = false;
            o.Limits.MaxRequestBodySize = MaxBody;
            o.Limits.RequestHeadersTimeout = Timeout;   // a slow client cannot hold a connection open
            o.Limits.KeepAliveTimeout = Timeout;
        });
        WebApplication app = b.Build();
        app.Use(async (ctx, next) =>
        {
            ctx.Response.Headers["X-Content-Type-Options"] = "nosniff";
            ctx.Response.Headers["Cache-Control"] = "no-store";
            await next(ctx);
        });

        app.MapGet("/health", () =>
        {
            try
            {
                return Send(200, new { status = "ok", waiting = Durable.Waiting().Count });
            }
            catch (Exception e)
            {
                return Send(503, new { status = "unavailable", error = e.GetType().Name });
            }
        });

        app.MapPost("/ask", async (HttpContext ctx) =>
        {
            try
            {
                Caller who = await CallerAsync(ctx, keys);
                if (RoleOf(who.Groups) is not { } role) return Send(403, new { error = "none of your groups may use this agent" });
                string message;
                try
                {
                    using JsonDocument doc = await JsonDocument.ParseAsync(ctx.Request.Body);
                    message = doc.RootElement.TryGetProperty("message", out JsonElement m) && m.ValueKind == JsonValueKind.String ? m.GetString()!.Trim() : "";
                }
                catch (Exception e) when (e is JsonException or BadHttpRequestException or InvalidOperationException)
                {
                    return Send(400, new { error = "send JSON: {\"message\": \"...\"}" });
                }

                if (message.Length is 0 or > MaxMessage) return Send(400, new { error = $"the message must be 1 to {MaxMessage} characters" });
                if (await BusyAsync(lim, who.User) is var wait and > 0) return TooMany(ctx, wait);
                RunResult r;
                try
                {
                    r = await OrderSupport.RunAsync(message, role: role, actor: who.User);
                }
                finally
                {
                    lim.Leave();
                }

                return Reply(r.awaiting_approval ? 202 : 200, r, who.User);
            }
            catch (Exception e)
            {
                return Fail(e);
            }
        });

        app.MapGet("/runs/{thread}", async (HttpContext ctx, string thread) =>
        {
            try
            {
                Caller who = await CallerAsync(ctx, keys);
                Durable.Saved? s = LoadRun(thread);
                if (s is null || (s.actor != who.User && !Approver(who.Groups))) return Send(404, new { error = "no such run" });
                return Send(200, new
                {
                    s.thread, s.status, asked_by = s.actor, s.role, waiting_for = s.pending.Select(c => new { c.name, c.args }), s.answered_by,
                    result = s.answer is { } a ? JsonDocument.Parse(a).RootElement.Clone() : (JsonElement?)null,
                });
            }
            catch (Exception e)
            {
                return Fail(e);
            }
        });

        app.MapPost("/runs/{thread}/{verb}", async (HttpContext ctx, string thread, string verb) =>
        {
            if (verb is not ("approve" or "decline" or "decided")) return Send(404, new { error = "not found" });
            try
            {
                Caller who = await CallerAsync(ctx, keys);
                if (!Approver(who.Groups)) return Send(403, new { error = "only an approver may answer a waiting action" });
                Durable.Saved? s = LoadRun(thread);
                if (s is null) return Send(404, new { error = "no such run" });
                if (s.actor == who.User && !Policy.SelfApproval) return Send(403, new { error = "nobody approves a request they made: ask another approver" });
                if (verb == "decided") return await DecidedAsync(ctx, s, who.User);
                if (s.status != "awaiting_approval") return Send(409, new { error = $"the run is {s.status}, not waiting", s.answered_by });
                if (await BusyAsync(lim, who.User) is var wait and > 0) return TooMany(ctx, wait);
                RunResult r;
                try
                {
                    r = await OrderSupport.AnswerAsync(thread, verb == "approve", who.User);
                }
                finally
                {
                    lim.Leave();
                }

                return Reply(200, r, who.User);
            }
            catch (Exception e)
            {
                return Fail(e);
            }
        });

        app.MapFallback(() => Send(404, new { error = "not found" }));
        return app;
    }

    /// <summary>Shadow mode: what a person did about the agent's proposal, kept as the agent's record. Nothing runs.</summary>
    private static async Task<IResult> DecidedAsync(HttpContext ctx, Durable.Saved s, string user)
    {
        if (s.status != "proposed") return Send(409, new { error = $"the run is {s.status}, not a proposal" });
        bool? approve = null;
        try
        {
            using JsonDocument doc = await JsonDocument.ParseAsync(ctx.Request.Body);
            if (doc.RootElement.ValueKind == JsonValueKind.Object && doc.RootElement.TryGetProperty("approve", out JsonElement a) && a.ValueKind is JsonValueKind.True or JsonValueKind.False)
                approve = a.GetBoolean();
        }
        catch (Exception e) when (e is JsonException or BadHttpRequestException or InvalidOperationException)
        {
            approve = null;
        }

        if (approve is not { } yes) return Send(400, new { error = "send JSON: {\"approve\": true} when you did what the agent proposed, false when not" });
        if (Rollout.Decide(s.thread, yes, user, "shadow") == 0) return Send(409, new { error = "what was done about this proposal is already recorded" });
        Audit.Append("decided", user, s.role, new Dictionary<string, object?> { ["run_id"] = s.thread, ["approve"] = yes, ["mode"] = "shadow" });
        return Send(200, new { s.thread, recorded = yes ? "approve" : "decline", by = user });
    }

    /// <summary>The image's health check: a server here must answer /health; with none running (the image answers one
    /// question or runs its gold set instead), the state database must open. 0 is healthy.</summary>
    public static async Task<int> HealthAsync(int port)
    {
        using HttpClient http = new() { Timeout = TimeSpan.FromSeconds(5) };
        try
        {
            using HttpResponseMessage resp = await http.GetAsync($"http://127.0.0.1:{port}/health");
            return resp.StatusCode == HttpStatusCode.OK ? 0 : 1;
        }
        catch (HttpRequestException e) when (e.InnerException is SocketException { SocketErrorCode: SocketError.ConnectionRefused })
        {
            try
            {
                using var db = Durable.Connect();
                return 0;
            }
            catch (Exception)
            {
                return 1;
            }
        }
        catch (Exception)
        {
            return 1;
        }
    }
}
