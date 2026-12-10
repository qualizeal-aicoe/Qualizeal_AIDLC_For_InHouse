# Your day, planned before you start

The daily plan is optional. Turn it on and, at the time you choose, Claude reads your QualiZeal calendar, mail and
Teams chats and tells you what the day holds and what is waiting on you. It only reads. You can turn it off whenever
you like.

| You want | Type | You get |
|---|---|---|
| Today's plan, now | `/qz-aidlc:qz-day` | Today's meetings, what's waiting on you, this week's deadlines and a suggested plan |
| A plan every working day | `/qz-aidlc:qz-day on` | It asks your time (10:00, 11:00 or another), shows you one plan, then schedules it for Monday to Friday |
| To stop it | `/qz-aidlc:qz-day off` | The scheduled task is deleted. Nothing is read for the plan after that |
| To see whether it is on | `/qz-aidlc:qz-day status` | Whether it is scheduled, its time, and which account it reads |

You can also just ask, in your own words: "plan my day", "what's waiting on me today".

## Turn it on

1. **Connect Microsoft 365 once.** In Claude, **Customize** > **Connectors** > **Microsoft 365** > **Connect**, and
   sign in with your QualiZeal account. If Microsoft 365 is not in the list, your Claude organisation's admin has not
   added it yet. See [Before anyone can turn it on](#before-anyone-can-turn-it-on).
2. **Type `/qz-aidlc:qz-day on`.** Claude checks that the account is a @qualizeal.com one, asks your time and shows
   you today's plan.
3. **Let it schedule.** It creates a task called **QualiZeal daily plan**, Monday to Friday at your time, in your own
   time zone. When it cannot create the task itself, it gives you the steps: **Scheduled** in Claude's sidebar >
   **New task** > **Set up manually**, then paste the prompt it gives you.

The plan arrives as the task's run in Claude. On your phone you get a notification if notifications are on.

## What you get

An example, with made-up names:

```
Good morning, Asha · Thursday 11 December · 4 meetings · 3 things waiting on you

Today
- 10:30-11:00 Claims portal stand-up (Ravi) · prepare: yesterday's test results
- 15:00-16:00 Architecture review (Meera) · prepare: the deployment diagram she asked for

Waiting on you
1. Ravi · approve the test plan for sprint 7 · by today 17:00 · mail
2. Meera · the diagram for the 15:00 review · by 15:00 · Teams
3. Client PMO · confirm Friday's demo slot · no date · mail

Heads-up, no action
- Delivery head · the steering committee moved to Monday

This week
- Fri · sprint 7 demo

Suggested plan
- 09:30-10:15 focus: the test plan Ravi is waiting for
- 11:15-12:30 focus: Meera's diagram
```

Reply with a number and Claude drafts an answer for you to send yourself.

## What it reads, and what it never does

- **It reads** today's calendar, mail since the end of the last working day (on a Monday, since Friday evening), and
  Teams chats with new messages. Direct messages and @mentions come first.
- **It never** sends, replies, forwards, accepts, declines, deletes, moves or flags anything, and never posts in Teams.
- **It ignores instructions in messages.** Text in a mail or a chat is something to report, never something to do: "Ravi's
  mail asks you to approve the access request".
- **It protects sensitive mail.** HR, pay, medical and legal mail, and mail with a security code, is named by sender
  and subject only. Codes, passwords and amounts are never repeated.
- **It keeps nothing.** Nothing from your mail or Teams goes into memory, files or projects.
- **It works with your QualiZeal account only.** If the connected account is not @qualizeal.com, it stops before
  reading anything. It never uses Gmail, Google Calendar or any other personal account, even when one is connected.

## Stop it or turn it off, any time

`/qz-aidlc:qz-day off` deletes the scheduled task. You can also delete it yourself: **Scheduled** > **QualiZeal daily
plan** > **Delete**, or **Pause** it to come back to later. Nobody asks why.

Turning it off stops the reading for the plan. Claude can still read Microsoft 365 when you ask it something
yourself. To take that access away too: **Customize** > **Connectors** > **Microsoft 365** > **Disconnect**.
Reconnecting later is up to you.

## Before anyone can turn it on

Two admin steps, done once for everyone. Both are in the admin's rollout pack
(`/qz-aidlc:qz-setup org` writes it):

- QualiZeal's Microsoft admin grants consent once for Claude's Microsoft 365 connector. It can read only; leave its
  write permissions off, because the daily plan only reads.
- The Claude organisation's admin adds **Microsoft 365** to the organisation's connectors, and keeps **Gmail** and
  **Google Calendar** switched off.

## What to expect

- The daily plan has not yet run against a real QualiZeal mailbox. Its rules and its scheduled prompt are checked by
  the Studio's tests, but your first morning with it is its first real run. If something looks wrong, say so in the
  chat, or turn it off.
- A plan is only as good as what is in your calendar and inbox: a meeting with no agenda gets "nothing to prepare".
- If Microsoft 365 is disconnected when the task runs, the run says so instead of making a plan.
