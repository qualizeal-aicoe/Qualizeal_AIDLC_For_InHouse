using System.Text.Json;
using Microsoft.Extensions.AI;

namespace OrderAgent;

/// <summary>
/// The context window, a cost lever that needs no GPU: what each model call is sent.
///
/// - The stable part first. The instructions and the tool list are the same on every call for a role, and they go
///   first, so a provider's prompt cache (and the gateway's cache marker, gateway/litellm.yaml) can reuse them; what
///   changes (the person's message, tool results) comes after. Each result's usage reports the cache hits
///   (cache_read_tokens).
/// - A limit. Past Policy.ContextBudget tokens (estimated at four characters a token, no tokenizer download), the
///   middle of the conversation is dropped. What stays: the instructions, the person's first message (it says what the
///   run is for) and the latest turns, whole: a tool call is never kept without its result, nor a result without its
///   call.
/// </summary>
public static class Context
{
    /// <summary>Tokens, roughly: four characters each.</summary>
    public static int Estimate(ChatMessage m)
    {
        int chars = 0;
        foreach (AIContent c in m.Contents)
        {
            chars += c switch
            {
                TextContent t => t.Text.Length,
                FunctionCallContent call => call.Name.Length + JsonSerializer.Serialize(call.Arguments).Length,
                FunctionResultContent done => done.Result is JsonElement je ? je.GetRawText().Length : JsonSerializer.Serialize(done.Result).Length,
                _ => 0,
            };
        }

        return (chars + 3) / 4;
    }

    private static HashSet<string> CallIds(ChatMessage m) => [.. m.Contents.OfType<FunctionCallContent>().Select(c => c.CallId)];

    private static HashSet<string> ResultIds(ChatMessage m) => [.. m.Contents.OfType<FunctionResultContent>().Select(c => c.CallId)];

    private static bool IsPerson(ChatMessage m) => m.Role == ChatRole.User && !string.IsNullOrEmpty(m.Text) && ResultIds(m).Count == 0;

    /// <summary>messages without their middle when they are over budget: everything up to the person's first message,
    /// then the latest whole turns that fit. A turn is a run of messages that call tools together with the results that
    /// answer them. At least the last turn is kept, even when it alone is over budget.</summary>
    public static List<ChatMessage> Trim(IEnumerable<ChatMessage> messages, int budget)
    {
        List<ChatMessage> items = [.. messages];
        if (items.Count < 3 || items.Sum(Estimate) <= budget) return items;
        int first = Math.Max(0, items.FindIndex(IsPerson));
        List<ChatMessage> head = items[..(first + 1)], rest = items[(first + 1)..];
        List<List<ChatMessage>> groups = [];
        for (int i = 0; i < rest.Count;)
        {
            List<ChatMessage> g = [];
            HashSet<string> ids = [];
            while (i < rest.Count && CallIds(rest[i]).Count > 0)
            {
                g.Add(rest[i]);
                ids.UnionWith(CallIds(rest[i]));
                i++;
            }

            if (g.Count == 0) g.Add(rest[i++]);
            while (ids.Count > 0 && i < rest.Count && ResultIds(rest[i]).Overlaps(ids)) g.Add(rest[i++]);
            groups.Add(g);
        }

        int used = head.Sum(Estimate);
        List<List<ChatMessage>> kept = [];
        for (int k = groups.Count - 1; k >= 0; k--)
        {
            int size = groups[k].Sum(Estimate);
            if (kept.Count > 0 && used + size > budget) break;
            kept.Insert(0, groups[k]);
            used += size;
        }

        while (kept.Count > 1 && ResultIds(kept[0][0]).Count > 0) kept.RemoveAt(0);   // a result whose call was dropped goes too
        return [.. head, .. kept.SelectMany(g => g)];
    }

    /// <summary>The window as chat-client middleware: every model call is sent the trimmed conversation.</summary>
    public static Task Window(IEnumerable<ChatMessage> messages, ChatOptions? options,
        Func<IEnumerable<ChatMessage>, ChatOptions?, CancellationToken, Task> next, CancellationToken ct) =>
        next(Trim(messages, Policy.ContextBudget), options, ct);
}
