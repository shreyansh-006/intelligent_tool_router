# Live Demo Script — Intelligent Tool Router

A speaking script for presenting the live demo. It's written the way
someone would actually talk, not like a keynote — read it out loud once
before you present, and change anything that doesn't sound like you.
Bracketed notes are stage directions (what to click, what to expect), not
things to say out loud. Core flow runs about 5–6 minutes, plus a Q&A
appendix at the end. Assumes the backend and frontend are already up and
healthy (see `SETUP_GUIDE.md`).

---

## Before you start

- [ ] Backend running on port 8000, frontend on 5173, both healthy
- [ ] Browser open to `http://localhost:5173`, zoomed so the back of the
      room can actually read it
- [ ] Query box empty
- [ ] You already know which chip you're clicking next — don't go hunting
      for it mid-sentence

---

## 1. Start with the problem (30 seconds)

> Thanks for having me — I'm genuinely excited about this one.
>
> So here's a problem anyone building an AI agent runs into pretty fast.
> The more tools you give your agent, the more useful it gets, but also,
> weirdly, the worse it gets at actually using them. You give a model
> sixty tools, a hundred tools, a thousand tools — two things happen.
> One, you're now stuffing every single tool definition into the prompt,
> every single time you call it. That's real money, on every request,
> forever. And two — this is the one people don't expect — the model
> actually gets *less* accurate. It starts mixing up tools that sound
> alike. It picks the wrong one. It second-guesses itself.
>
> So what we built basically sits in front of the agent and fixes both of
> those at once. It looks at what you're asking for, looks at the whole
> catalog, and just hands back the two or three tools that actually
> matter — plus a plan for how to use them, not just a list.
>
> Let me just show you, it's easier than explaining it.

**[Switch to the browser]**

---

## 2. The main example (about 90 seconds)

**[Click the chip: "pull last quarter's revenue and email the chart to finance@corp.com"]**

> Okay, so this is a real request going to a real backend right now — I'm
> not going to pretend anything here is pre-recorded.

**[Let the "thinking" animation play out, then the cards land]**

> And there you go. Out of sixty-four tools in the catalog, it picked
> exactly three: pull the revenue report, generate the chart, send the
> email with the attachment.
>
> Here's the part I actually think is impressive, though. The catalog
> isn't three tools, it's sixty-four, and a bunch of them sound almost
> identical to what it picked. There's a tool called
> `create_visualization` that sounds like it could be "generate the
> chart." There's a plain `send_email` that sounds like it could be
> "email the chart." It didn't just match keywords — it actually reasoned
> about what was being asked. A chart you're attaching to an email is a
> downloadable image, not some interactive dashboard tile. An email with
> a file attached needs a different tool than a plain text email. It got
> both of those right, and honestly those are the cases where most
> systems like this fall apart.

**[Point to the confidence bars / rejected-alternatives text on the cards]**

> And you can actually see why it picked what it picked — every card
> shows its confidence and what it passed over. It's not a black box
> making decisions you just have to trust.

**[Point to the execution plan / token savings panel]**

> And down here — this isn't just "here's three tools," it's the actual
> order to run them in, with the output of one step feeding the next.
> Pull the report, generate the chart from it, then send the email with
> that chart attached.
>
> And here's the number I actually care about: **93.8% fewer tokens**
> than just dumping the whole catalog in. And that's not a one-time
> thing — that's every single request, forever, at that rate.

---

## 3. One tool, but a dangerous one (30 seconds)

**[Click the chip: "restart the payments-api service in production"]**

> Let's look at the opposite kind of case — something that only needs one
> tool, but it's not a harmless one.

**[Card lands]**

> One tool, high confidence — and see this badge here? That's flagged as
> a **write** action, not read-only. Production changes get treated
> differently under the hood. This isn't just about being fast, it's
> about being a little more careful when something could actually break
> stuff.

---

## 4. Knowing when to *not* act (45–60 seconds)

> Honestly, a system that always confidently picks *something* isn't one
> you can trust. Sometimes the right answer is "I don't have enough
> information" or "this isn't something a tool can even help with." Let
> me show you both of those.

**[Click the chip: "what's the capital of France"]**

> This obviously has nothing to do with any enterprise tool, and instead
> of forcing some awkward guess, it just says so. No tools selected, no
> made-up action — just an honest "this is out of scope."

**[Click the chip: "Send it to the team."]**

> And here's the harder one — this is a real request, but it's genuinely
> not enough to act on. Send *what*? Which team? Through *which* channel?
> Instead of guessing and probably getting it wrong, it just asks.

**[Type an answer into the inline follow-up box, e.g. "the Q3 report to the finance Slack channel", submit]**

> And it folds my answer right back into the original request and
> re-routes. Now it actually has enough to go on.

---

## 5. It's not hard-wired to one catalog (30 seconds)

**[Use the catalog switcher to hot-swap to a different catalog, e.g. "crest" or "mega"]**

> Everything so far has been on a 64-tool catalog. Watch what happens
> when I swap in a totally different one, live, no restart.

**[Tool count updates]**

> Same engine, different catalog, no downtime. That matters because real
> tool catalogs never sit still — tools get added, renamed, deprecated,
> replaced all the time. This was built to treat that as a normal
> Tuesday, not a fire drill.

---

## 6. And the numbers actually hold up (30–45 seconds)

**[Click "Run Benchmark" / trigger the live benchmark showcase]**

> Last thing — you don't have to just take the demo's word for it. This
> runs our actual scored benchmark, live, right now.

**[Let it animate in]**

> 29 out of 29, correct — right tools, right order, right count — at
> about 97% token savings on average, across every category we test:
> single-tool stuff, multi-step chains, near-duplicate mix-ups,
> destructive-action handling, all of it. This isn't a number we picked
> for today, it's the same suite we hold ourselves to every time we touch
> the code.

---

## 7. Why it matters, quickly (30–45 seconds)

> So, pulling it together — this cuts token cost by roughly 97 to 99%
> depending on how big the catalog is, it makes selection *more*
> accurate instead of trading accuracy away for savings, it knows the
> difference between "I'm confident" and "I should probably ask first,"
> and it handles a catalog that keeps changing, all without needing a
> single paid API call by default. The whole thing runs deterministically
> and for free — a language model is available as an optional layer for
> the genuinely ambiguous edge cases, but it's not doing the heavy
> lifting.
>
> And this is middleware, so it drops in front of whatever agent
> framework you're already using. You're not rebuilding anything — it
> just makes the agent you already have a lot better at the one thing
> that quietly breaks once you scale it up: picking the right tool.

---

## 8. Close (15–20 seconds)

> That's the demo. Happy to take any questions — and thanks for the time,
> it really means a lot to get to show you this.

**[Stop talking. Let it sit for a second. Then take questions.]**

---

## Appendix — questions people will probably ask

**"Is any of this faked?"**
No — every response you saw came from a live HTTP call to the running
backend. Anyone can open the network tab and check.

**"What about when the catalog gets way bigger — hundreds or thousands of
tools?"**
We've tested up to 2,000 tools: indexing takes about 110ms, routing a
single query takes about 12ms, and token savings actually climb to around
99.9%, because the full-catalog baseline scales up while the routed subset
stays small. It gets more valuable as the catalog grows, not less.

**"Does it ever get it wrong?"**
Yeah, honestly, sometimes — no routing system is perfect, especially on
really long, dense requests that implicitly need ten-plus tools in one
sentence. That's something we're actively still improving, and I'd rather
just say that than oversell it. Where it's genuinely strong today is clear
multi-step business requests, telling apart near-duplicate tools, and
knowing when to ask instead of guess.

**"Why not just use a bigger model instead of all this?"**
Because the problem isn't how smart the model is — it's prompt economics
and attention. Even a very capable model gets measurably worse at picking
tools as the number of candidates grows, regardless of its intelligence.
This fixes the actual bottleneck, and it's model-agnostic — it works in
front of whatever LLM you end up using downstream.

**"Can I see the code?"**
Yeah, of course — happy to walk through it. [Point to whatever you're
bringing: the README, an architecture diagram, or just the codebase
itself.]
