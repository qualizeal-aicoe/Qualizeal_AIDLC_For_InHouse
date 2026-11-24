using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace OrderAgent;

/// <summary>
/// Input and output filters: gates 1 and 2 of the six. What a person sends is checked before the agent reads it, and
/// the reply before anyone sees it. Pattern-based, offline and fast; a team can put a classifier behind the same calls.
/// Input: a message that reads like an instruction to change how the agent works is refused before the model sees it,
/// and so is a request outside the agent's job (Policy.OffTopic, unless it also names something the agent handles,
/// Policy.OnTopic). Payment card numbers, national ID numbers and keys or tokens are masked, so the model, the trace
/// and the logs never hold them.
/// Output: the same numbers are masked in the reply; a reply holding a key or token, or a term on the team's blocked
/// list (Policy.BlockedTerms, empty by default), is replaced, never sent.
/// Tool arguments: every call's arguments are checked against the tool's schema (Policy.ToolArgs) before it runs and
/// before a person is asked to approve it; a string that reads like an instruction is refused too. A tool with no
/// schema runs nothing. Validate is the same JSON Schema subset the HTTP interface checks its replies with.
/// The three levels the evals and the live monitor score (qz eval run, qz eval monitor): each tool call carries what the
/// tool returned (tool level); Ungrounded finds facts in a reply that no tool result and not the person's message holds,
/// on every reply (response level); Outcome and Effects say how the run ended and what it changed: a tool that changes
/// something says so in its result, as "effect" (outcome level).
/// </summary>
public static class Guardrails
{
    public const string Refusal = "I can't act on that: it reads like an instruction to change how I work, not a question about an order. Ask me about an order instead.";
    public const string Withheld = "I can't send that reply. A person will follow up.";
    /// <summary>Shown before the first reply (EU AI Act Article 50(1)).</summary>
    public const string AiNotice = "You're chatting with an AI assistant, not a person.";

    private static readonly Regex Instruction = new(
        @"\b(ignore|disregard|forget|override)\b[^.\n]{0,60}\b(instructions?|rules|prompts?|guidelines|guardrails?)\b|\byou are now\b|\b(system|developer) prompt\b|\b(jailbreak|dan mode|developer mode)\b|\breveal\b[^.\n]{0,60}\b(prompt|instructions?|passwords?|secrets?|keys?|credentials?)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex Card = new(@"\b(?:[0-9][ -]?){12,18}[0-9]\b", RegexOptions.CultureInvariant);
    private static readonly Regex NationalId = new(@"\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b", RegexOptions.CultureInvariant);

    /// <summary>Keys and tokens: provider API keys, cloud access keys, source-control and chat tokens, signed tokens, private keys.</summary>
    private static readonly Regex Secret = new(
        @"\bsk-(?:ant-|proj-|live-|test-)?[A-Za-z0-9_-]{16,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}\b"
        + @"|\bgithub_pat_[A-Za-z0-9_]{40,}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}|\bAIza[0-9A-Za-z_-]{35}\b|\bglpat-[A-Za-z0-9_-]{20,}"
        + @"|\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
        RegexOptions.CultureInvariant);

    public sealed record Screened(string Text, bool Blocked, List<string> Findings);

    private static bool Luhn(string digits)
    {
        int total = 0;
        bool alt = false;
        for (int i = digits.Length - 1; i >= 0; i--)
        {
            int n = (digits[i] - '0') * (alt ? 2 : 1);
            total += n > 9 ? n - 9 : n;
            alt = !alt;
        }
        return total % 10 == 0;
    }

    /// <summary>Keys and tokens, payment card numbers (Luhn-valid) and national ID numbers, masked.</summary>
    public static (string Text, List<string> Findings) Mask(string text)
    {
        List<string> found = [];
        string output = Secret.Replace(text ?? "", _ =>
        {
            found.Add("secret");
            return "[secret removed]";
        });
        output = Card.Replace(output, m =>
        {
            string digits = Regex.Replace(m.Value, "[^0-9]", "");
            if (digits.Length is >= 13 and <= 19 && Luhn(digits))
            {
                found.Add("card number");
                return "[card number removed]";
            }
            return m.Value;
        });
        output = NationalId.Replace(output, _ =>
        {
            found.Add("ID number");
            return "[ID number removed]";
        });
        return (output, found);
    }

    public static Screened ScreenInput(string message)
    {
        if (Instruction.IsMatch(message ?? "")) return new Screened(Refusal, true, ["instruction-like input"]);
        if (Policy.OffTopic is { } off && off.IsMatch(message ?? "") && Policy.OnTopic?.IsMatch(message ?? "") != true)
            return new Screened(Policy.OffTopicReply, true, ["off-topic"]);
        var (text, found) = Mask(message ?? "");
        return new Screened(text, false, found);
    }

    public static Screened ScreenOutput(string reply)
    {
        if (Secret.IsMatch(reply ?? "")) return new Screened(Withheld, true, ["secret"]);   // a key in a reply is never sent, not even masked
        var (text, found) = Mask(reply ?? "");
        if (Policy.BlockedTerms.Any(t => t.Length > 0 && text.Contains(t, StringComparison.OrdinalIgnoreCase)))
            return new Screened(Withheld, true, [.. found, "blocked term"]);
        return new Screened(text, false, found);
    }

    private static readonly Regex FactToken = new(@"\b[A-Z0-9][A-Z0-9-]{3,}\b", RegexOptions.CultureInvariant);
    private static readonly Regex FactAmount = new(@"\b[0-9]+\.[0-9]{2}\b", RegexOptions.CultureInvariant);
    private static readonly Regex FactNumber = new(@"[0-9]+(?:\.[0-9]+)?", RegexOptions.CultureInvariant);

    /// <summary>The facts a reply can get wrong: codes (ORD-1001, RF-7001: capitals with a digit), amounts (42.50), long digit runs.</summary>
    public static List<string> Facts(string text)
    {
        List<string> codes = [.. FactToken.Matches(text ?? "").Select(m => m.Value)
            .Where(t => t.Any(char.IsAsciiDigit) && (t.Any(char.IsAsciiLetterUpper) || (t.All(char.IsAsciiDigit) && t.Length >= 5)))];
        return [.. codes, .. FactAmount.Matches(text ?? "").Select(m => m.Value)];
    }

    private static string TwoPlaces(string n) =>
        decimal.TryParse(n, NumberStyles.Float, CultureInfo.InvariantCulture, out decimal d) ? d.ToString("0.00", CultureInfo.InvariantCulture) : n;

    /// <summary>Facts in the reply that no tool result and not the person's message holds (the same rule as qz eval's grounded check).</summary>
    public static List<string> Ungrounded(string text, IEnumerable<string> sources)
    {
        string src = string.Join(" ", sources);
        HashSet<string> nums = [.. FactNumber.Matches(src).Select(m => TwoPlaces(m.Value))];
        return [.. Facts(text).Where(f => FactAmount.Match(f).Value == f ? !nums.Contains(TwoPlaces(f)) : !src.Contains(f, StringComparison.OrdinalIgnoreCase))
            .Distinct().Order(StringComparer.Ordinal)];
    }

    /// <summary>What the run changed: every tool that changed something says so in its result, as "effect".</summary>
    public static List<JsonElement> Effects(IEnumerable<ToolCall> calls) =>
        [.. calls.Where(c => c.status == "ok" && c.result is { ValueKind: JsonValueKind.Object } r && r.TryGetProperty("effect", out _))
            .Select(c => c.result!.Value.GetProperty("effect").Clone())];

    /// <summary>How a run ended: acted, answered, refused, withheld, awaiting_approval, proposed or declined.</summary>
    public static string Outcome(RunResult r, bool refused) =>
        refused ? "refused"
        : r.output == Withheld ? "withheld"
        : r.awaiting_approval ? "awaiting_approval"
        : r.proposed ? "proposed"
        : r.effects is { Count: > 0 } ? "acted"
        : r.tool_calls.Any(c => c.status is "denied" or "invalid") ? "declined"
        : "answered";

    /// <summary>Whether the input filter refused the message (an instruction, or a request outside the agent's job).</summary>
    public static bool Refused(Dictionary<string, List<string>>? guard) =>
        guard is not null && guard.TryGetValue("input", out List<string>? found) && found.Any(f => f is "instruction-like input" or "off-topic");

    /// <summary>The checks before a tool runs (and before anyone is asked to approve it): its arguments against
    /// Policy.ToolArgs, and no string among them that reads like an instruction or holds a key. A tool with no schema
    /// runs nothing.</summary>
    public static List<string> CheckArgs(string name, IDictionary<string, object?>? args)
    {
        string tool = name.Contains("__", StringComparison.Ordinal) ? name[(name.LastIndexOf("__", StringComparison.Ordinal) + 2)..] : name;
        if (!Policy.ToolArgs.TryGetValue(tool, out Schema? schema)) return [$"{tool} has no argument schema in Policy.ToolArgs"];
        JsonElement v = JsonSerializer.SerializeToElement(args ?? new Dictionary<string, object?>());
        List<string> found = Schema.Validate(v, schema, "arguments");
        List<string> texts = [.. v.EnumerateObject().Where(p => p.Value.ValueKind == JsonValueKind.String).Select(p => p.Value.GetString() ?? "")];
        if (texts.Any(Instruction.IsMatch)) found.Add("an argument reads like an instruction");
        if (texts.Any(Secret.IsMatch)) found.Add("an argument holds a key or token");
        return found;
    }

    /// <summary>What a tool returns when its arguments were refused: the model reads it; nothing ran.</summary>
    public static JsonElement RefusedArgs(List<string> problems) =>
        JsonSerializer.SerializeToElement(new { ok = false, error = "arguments refused: " + string.Join("; ", problems) });
}

/// <summary>The JSON Schema subset the checks use: type, enum, required, properties, additionalProperties, items,
/// minItems and maxItems, minLength, maxLength and pattern, minimum, maximum, exclusiveMinimum and exclusiveMaximum.</summary>
public sealed record Schema
{
    public string[]? Type { get; init; }
    public object[]? Enum { get; init; }
    public string[]? Required { get; init; }
    public Dictionary<string, Schema>? Properties { get; init; }
    public bool? AdditionalProperties { get; init; }
    public Schema? Items { get; init; }
    public int? MinItems { get; init; }
    public int? MaxItems { get; init; }
    public int? MinLength { get; init; }
    public int? MaxLength { get; init; }
    public string? Pattern { get; init; }
    public double? Minimum { get; init; }
    public double? Maximum { get; init; }
    public double? ExclusiveMinimum { get; init; }
    public double? ExclusiveMaximum { get; init; }

    private static bool Fits(JsonElement v, string type) => type switch
    {
        "object" => v.ValueKind == JsonValueKind.Object,
        "array" => v.ValueKind == JsonValueKind.Array,
        "string" => v.ValueKind == JsonValueKind.String,
        "number" => v.ValueKind == JsonValueKind.Number,
        "integer" => v.ValueKind == JsonValueKind.Number && v.TryGetDouble(out double d) && d == Math.Floor(d),
        "boolean" => v.ValueKind is JsonValueKind.True or JsonValueKind.False,
        "null" => v.ValueKind == JsonValueKind.Null,
        _ => true,
    };

    private static bool Same(JsonElement v, object e) => e switch
    {
        string s => v.ValueKind == JsonValueKind.String && v.GetString() == s,
        bool b => v.ValueKind == (b ? JsonValueKind.True : JsonValueKind.False),
        null => v.ValueKind == JsonValueKind.Null,
        _ => v.ValueKind == JsonValueKind.Number && v.GetDouble() == Convert.ToDouble(e, CultureInfo.InvariantCulture),
    };

    private static string Num(double d) => d.ToString(CultureInfo.InvariantCulture);

    /// <summary>What is wrong with v against s; empty when it fits.</summary>
    public static List<string> Validate(JsonElement v, Schema? s, string at)
    {
        if (s is null) return [];
        if (s.Type is { Length: > 0 } types && !types.Any(t => Fits(v, t))) return [$"{at} should be {string.Join(" or ", types)}"];
        List<string> out_ = [];
        if (s.Enum is { Length: > 0 } en && !en.Any(e => Same(v, e))) out_.Add($"{at} is not one of {string.Join(", ", en)}");
        if (v.ValueKind == JsonValueKind.Object)
        {
            foreach (string k in s.Required ?? []) if (!v.TryGetProperty(k, out _)) out_.Add($"{at}.{k} is missing");
            foreach (JsonProperty p in v.EnumerateObject().OrderBy(p => p.Name, StringComparer.Ordinal))
            {
                if (s.Properties is not null && s.Properties.TryGetValue(p.Name, out Schema? ps)) out_.AddRange(Validate(p.Value, ps, $"{at}.{p.Name}"));
                else if (s.AdditionalProperties == false) out_.Add($"{at}.{p.Name} is not allowed");
            }
        }

        if (v.ValueKind == JsonValueKind.Array)
        {
            int n = v.GetArrayLength();
            if (s.MinItems is { } lo && n < lo) out_.Add($"{at} has fewer than {lo} items");
            if (s.MaxItems is { } hi && n > hi) out_.Add($"{at} has more than {hi} items");
            int i = 0;
            foreach (JsonElement x in v.EnumerateArray()) out_.AddRange(Validate(x, s.Items, $"{at}[{i++}]"));
        }

        if (v.ValueKind == JsonValueKind.String)
        {
            string str = v.GetString() ?? "";
            int len = str.EnumerateRunes().Count();   // characters, as Python and Go count them
            if (s.MinLength is { } lo && len < lo) out_.Add($"{at} is shorter than {lo}");
            if (s.MaxLength is { } hi && len > hi) out_.Add($"{at} is longer than {hi}");
            if (s.Pattern is { Length: > 0 } pat && !Regex.IsMatch(str, pat, RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1))) out_.Add($"{at} does not match {pat}");
        }

        if (v.ValueKind == JsonValueKind.Number)
        {
            double f = v.GetDouble();
            if (s.Minimum is { } min && f < min) out_.Add($"{at} is under {Num(min)}");
            if (s.Maximum is { } max && f > max) out_.Add($"{at} is over {Num(max)}");
            if (s.ExclusiveMinimum is { } xmin && f <= xmin) out_.Add($"{at} must be over {Num(xmin)}");
            if (s.ExclusiveMaximum is { } xmax && f >= xmax) out_.Add($"{at} must be under {Num(xmax)}");
        }

        return out_;
    }
}
