using System.Text.Json;
using System.Text.RegularExpressions;

namespace OrderAgent;

/// <summary>
/// Model routing, a cost lever chosen by evidence. A request goes to the small model only for a kind of request that
/// `qz eval route` showed the small model passes on the gold set (evals/route.json, "small_for"), and only when a small
/// model is set. A request that could move money (Policy.Hard) always goes to the main model. With no route file, every
/// request does, so nothing moves to a cheaper model on a guess.
///
/// The kind of a request is a rule, not a model call: money, knowledge (how things are done here), lookup (an order
/// number) or other. AGENT_ROUTE_FORCE=small or main sends every request to one model: that is how `qz eval route` runs
/// the gold set on each.
/// </summary>
public static class Route
{
    /// <summary>Which kind of request a message is, and which model it goes to (small or main).</summary>
    public sealed record Info(string kind, string model);

    private static readonly Regex OrderRx = new(@"\bORD-\d+\b", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex KnowledgeRx = new(
        @"\b(polic(?:y|ies)|handbook|procedures?|warranty|return window|refund window|limits?|how long|how many days|eligible|allowed to)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    private static readonly object Gate = new();
    private static string _key = "";
    private static string[] _smallFor = [];

    /// <summary>The kind of a request, by rule.</summary>
    public static string Kind(string message) =>
        Policy.Hard.IsMatch(message) ? "money"
        : KnowledgeRx.IsMatch(message) && !OrderRx.IsMatch(message) ? "knowledge"
        : OrderRx.IsMatch(message) ? "lookup"
        : "other";

    /// <summary>evals/route.json (AGENT_ROUTE_FILE), read again only when it changes; none when there is no file.</summary>
    private static string[] SmallFor()
    {
        string path = Environment.GetEnvironmentVariable("AGENT_ROUTE_FILE") is { Length: > 0 } p ? p : Path.Combine("evals", "route.json");
        FileInfo f = new(path);
        if (!f.Exists) return [];
        string key = $"{f.FullName}:{f.LastWriteTimeUtc.Ticks}:{f.Length}";
        lock (Gate)
        {
            if (key == _key) return _smallFor;
            _key = key;
            _smallFor = [];
            try
            {
                using JsonDocument doc = JsonDocument.Parse(File.ReadAllText(path));
                if (doc.RootElement.TryGetProperty("small_for", out JsonElement kinds) && kinds.ValueKind == JsonValueKind.Array)
                    _smallFor = [.. kinds.EnumerateArray().Where(k => k.ValueKind == JsonValueKind.String).Select(k => k.GetString()!)];
            }
            catch (Exception e) when (e is IOException or JsonException)
            {
                // an unreadable route file routes nothing to the small model
            }

            return _smallFor;
        }
    }

    /// <summary>Whether this kind of request may go to the small model.</summary>
    public static bool SmallOk(string kind) => (Environment.GetEnvironmentVariable("AGENT_ROUTE_FORCE") ?? "").Trim().ToLowerInvariant() switch
    {
        "small" => true,
        "main" => false,
        _ => kind != "money" && SmallFor().Contains(kind),
    };

    /// <summary>The model for a message: small only when it is set, differs from main and the route allows it.</summary>
    public static string Choose(string message, string main, string small) =>
        small.Length > 0 && small != main && SmallOk(Kind(message)) ? small : main;

    /// <summary>The route a message takes.</summary>
    public static Info Of(string message)
    {
        string kind = Kind(message);
        return new Info(kind, SmallOk(kind) ? "small" : "main");
    }
}
