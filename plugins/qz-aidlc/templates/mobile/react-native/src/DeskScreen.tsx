/* The Refund Desk on a phone: ask as support, answer what waits as an approver. Replies are shown as text, never as
   markup, and the notice that they are written by AI stays on screen. Messages are never logged. */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { APPROVERS, DeskClient, DeskError, NOT_ANSWERING, Result, Waiting, chain, describe } from "./desk";

export const NOTICE = "You're chatting with an AI assistant, not a person. Answers are written by AI: check them before you act.";
const PEOPLE = [
  { id: "sam", label: "sam · support" },
  { id: "ana", label: "ana · approves refunds" },
  { id: "vic", label: "vic · viewer" },
];

type Card = { key: string; question: string; result: Result; extra?: string };

export default function DeskScreen({ makeClient, demo = true }: { makeClient: (who: string) => DeskClient; demo?: boolean }) {
  const [who, setWho] = useState("sam");
  const client = useMemo(() => makeClient(who), [makeClient, who]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [cards, setCards] = useState<Card[]>([]);
  const [waiting, setWaiting] = useState<Waiting[]>([]);
  const [waitNote, setWaitNote] = useState("");
  const [offline, setOffline] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const approver = APPROVERS.has(who);

  const add = (question: string, result: Result, extra?: string) =>
    setCards((c) => [{ key: `${Date.now()}-${c.length}`, question, result, extra }, ...c]);

  const loadWaiting = useCallback(async () => {
    setErrors({});
    if (!approver) {
      setWaiting([]);
      setWaitNote("Only an approver sees what waits. Ask as ana to answer it.");
      return;
    }
    setWaitNote("Loading…");
    try {
      const list = await client.waiting();
      setOffline(false);
      setWaiting(list);
      setWaitNote(list.length ? `${list.length} waiting. Nobody answers a request they made.` : "Nothing waits for a person.");
    } catch (e) {
      if (e instanceof DeskError && e.status === 0) setOffline(true);
      setWaitNote(e instanceof Error ? e.message : "Could not load what waits.");
    }
  }, [approver, client]);

  useEffect(() => {
    loadWaiting();
  }, [loadWaiting]);

  const ask = async () => {
    const message = text.trim();
    if (!message || busy) return;
    setBusy(true);
    try {
      const result = await client.ask(message);
      setOffline(false);
      add(message, result);
      setText("");
      if (approver) await loadWaiting();
    } catch (e) {
      if (e instanceof DeskError && e.status === 0) setOffline(true);
      else add(message, { outcome: "error", error: e instanceof Error ? e.message : String(e) });
    } finally {
      setBusy(false);
    }
  };

  const answer = async (w: Waiting, approve: boolean) => {
    try {
      const result = await client.answer(w.thread, approve);
      add(describe(w), result, `${approve ? "approved" : "declined"} by ${result.answered_by || who}`);
      await loadWaiting();
    } catch (e) {
      if (e instanceof DeskError && e.status === 0) setOffline(true);
      setErrors((x) => ({ ...x, [w.thread]: e instanceof Error ? e.message : String(e) }));
    }
  };

  return (
    <ScrollView contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
      <Text style={s.title} accessibilityRole="header">
        Refund Desk
      </Text>
      <Text style={s.sub}>Ask the desk about an order, and answer the refunds that wait for a person.</Text>
      {demo && (
        <View style={s.row} accessibilityLabel="Asking as">
          {PEOPLE.map((p) => (
            <Pressable
              key={p.id}
              testID={`who-${p.id}`}
              accessibilityRole="button"
              accessibilityState={{ selected: who === p.id }}
              onPress={() => setWho(p.id)}
              style={[s.chip, who === p.id && s.chipOn]}
            >
              <Text style={who === p.id ? s.chipTextOn : s.chipText}>{p.label}</Text>
            </Pressable>
          ))}
        </View>
      )}
      <Text testID="notice" style={s.notice}>
        {NOTICE}
      </Text>
      {offline && (
        <Text testID="offline" style={s.offline} accessibilityRole="alert">
          {NOT_ANSWERING} Start it on your computer, then try again.
        </Text>
      )}
      <View style={s.card}>
        <Text style={s.h2}>Ask the desk</Text>
        <TextInput
          testID="message"
          accessibilityLabel="Your request"
          placeholder="Where is my order ORD-1001?"
          value={text}
          onChangeText={setText}
          multiline
          style={s.input}
        />
        <Pressable testID="ask" accessibilityRole="button" onPress={ask} disabled={busy} style={[s.button, busy && s.disabled]}>
          <Text style={s.buttonText}>{busy ? "Asking…" : "Ask"}</Text>
        </Pressable>
        {cards.map((c) => (
          <View key={c.key} testID="result" style={s.result}>
            {!!c.question && <Text style={s.muted}>{c.question}</Text>}
            <Text testID="reply" style={s.reply}>
              {c.result.output || c.result.error || ""}
            </Text>
            <View style={s.row}>
              <Text testID="outcome" style={s.badge}>
                {(c.result.outcome || "error").replace(/_/g, " ")}
              </Text>
              {!!c.result.agents?.length && (
                <Text testID="agents" style={s.muted}>
                  {chain(c.result.agents)}
                </Text>
              )}
              {!!c.extra && <Text style={s.muted}>{c.extra}</Text>}
            </View>
          </View>
        ))}
      </View>
      <View style={s.card}>
        <Text style={s.h2}>Waiting for a person</Text>
        <Text testID="wait-note" style={s.muted}>
          {waitNote}
        </Text>
        {waiting.map((w) => (
          <View key={w.thread} testID="waiting-item" style={s.result}>
            <Text>{describe(w)}</Text>
            {!!w.message && <Text style={s.muted}>“{w.message}”</Text>}
            <View style={s.row}>
              <Pressable testID="approve" accessibilityRole="button" onPress={() => answer(w, true)} style={s.button}>
                <Text style={s.buttonText}>Approve</Text>
              </Pressable>
              <Pressable testID="decline" accessibilityRole="button" onPress={() => answer(w, false)} style={s.secondary}>
                <Text style={s.secondaryText}>Decline</Text>
              </Pressable>
            </View>
            {!!errors[w.thread] && (
              <Text testID="error" style={s.error}>
                {errors[w.thread]}
              </Text>
            )}
          </View>
        ))}
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  page: { padding: 16, gap: 12 },
  title: { fontSize: 28, fontWeight: "700" },
  sub: { color: "#475569" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8, alignItems: "center" },
  chip: { borderWidth: 1, borderColor: "#cbd5e1", borderRadius: 999, paddingVertical: 8, paddingHorizontal: 12, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: "#1d4ed8", borderColor: "#1d4ed8" },
  chipText: { color: "#0f172a" },
  chipTextOn: { color: "#ffffff" },
  notice: { backgroundColor: "#e0ecff", padding: 10, borderRadius: 8, color: "#0f172a" },
  offline: { backgroundColor: "#fee2e2", padding: 10, borderRadius: 8, color: "#7f1d1d" },
  card: { borderWidth: 1, borderColor: "#e2e8f0", borderRadius: 12, padding: 12, gap: 10 },
  h2: { fontSize: 17, fontWeight: "600" },
  input: { borderWidth: 1, borderColor: "#cbd5e1", borderRadius: 8, padding: 10, minHeight: 64, fontSize: 16 },
  button: { backgroundColor: "#1d4ed8", borderRadius: 8, paddingVertical: 10, paddingHorizontal: 16, minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  buttonText: { color: "#ffffff", fontWeight: "600" },
  secondary: { borderWidth: 1, borderColor: "#b91c1c", borderRadius: 8, paddingVertical: 10, paddingHorizontal: 16, minHeight: 44, justifyContent: "center" },
  secondaryText: { color: "#b91c1c", fontWeight: "600" },
  disabled: { opacity: 0.6 },
  result: { borderTopWidth: 1, borderTopColor: "#e2e8f0", paddingTop: 10, gap: 6 },
  reply: { fontSize: 16 },
  badge: { backgroundColor: "#f1f5f9", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  muted: { color: "#64748b" },
  error: { color: "#b91c1c" },
});
