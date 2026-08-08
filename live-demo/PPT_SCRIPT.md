# Pitch Deck Script — Intelligent Tool Router

A speaking script for the 7-slide deck (`Intelligent_Tool_Router.pptx`). Written
the way someone would actually talk, not like a keynote — read it out loud
once, change anything that doesn't sound like you. Runs about 4–5 minutes
total, roughly 30–40 seconds a slide.

---

## Slide 1 — Title

> Hi everyone — thanks for having me. I want to show you something we built
> called the Intelligent Tool Router.
>
> In one line: it takes a huge catalog of tools — a thousand of them, if you
> want — and for any given request, it hands back just the two or more that
> actually matter. Not a guess. A reasoned, auditable decision, plus a plan
> for how to actually use them.
>
> Let me walk you through why that's harder than it sounds, and then I'll
> show you it working.

---

## Slide 2 — The Problem

> So here's the thing nobody tells you when you start building agents. Give
> your agent more tools, and it should get more useful. And it does — right
> up until it doesn't.
>
> Two things go wrong as the tool count grows. First, the boring one: every
> tool definition gets stuffed into the prompt, every single time you call
> the model. That's real cost, and it's not a one-time cost — it's on every
> request, forever.
>
> Second, the one people don't expect: the model actually gets *worse* at
> picking the right tool. It starts mixing up things that sound alike. It
> hesitates. And this happens regardless of how smart the model is — it's
> not an intelligence problem, it's an attention problem.
>
> And on top of that, most systems like this never know when to just... stop.
> They'll confidently answer even when the request is vague or completely
> out of scope. That's the part that actually worries me most.

---

## Slide 3 — Architecture

> So here's how we solved it.
>
> At the top, this is the integration story — and honestly this is the part
> I'm proudest of. Any frontend, any app, any agent framework, just makes a
> plain HTTP call in. It doesn't need to know anything about how the routing
> happens. And on the other side, if it ever needs a language model for a
> genuinely ambiguous case, it can reach out to any LLM gateway — Bedrock,
> OpenAI, Anthropic, whatever you've already got. That connection is dashed
> on purpose, because it's optional.
>
> Underneath, this is what actually happens inside. A query comes in, gets
> analyzed, reasoned about, validated, planned — and what comes out the
> other end isn't just a list of tools, it's an ordered plan with real
> dependencies between steps.
>
> The thing I want you to take away from this slide: this whole pipeline
> runs without needing a language model at all. That's not a limitation —
> that's the design.

---

## Slide 4 — How It Works

> Quickly, what each of these five steps actually does.
>
> The Analyzer reads the request and figures out early on if it's even
> something we can act on — genuinely out-of-scope requests get flagged
> right here, before anything downstream wastes time on them.
>
> The Reasoner is where the real work happens. It's not keyword matching —
> it's hybrid retrieval, combining embeddings with more classical search and
> a re-ranking step, specifically so it can tell apart tools that sound
> almost identical.
>
> The Validator double-checks its own work — if it thinks something's
> missing, the Fallback step widens the search instead of just giving up.
>
> The Planner is the part people usually skip building, and it shows —
> ordering steps by actual dependency, and running independent ones in
> parallel instead of one at a time.
>
> And what comes out is the tool subset, the plan, confidence scores, and
> the token savings. A language model only gets involved if all of that
> still leaves something genuinely ambiguous — it's the exception path, not
> the main one.

---

## Slide 5 — Results

> And look — I could stand here and tell you it works, but let's just look
> at the numbers.
>
> 29 out of 29 on our full graded benchmark — right tools, right order,
> right count. Ninety-seven percent average token savings on a 64-tool
> catalog, and that number actually climbs to almost 99.9% once you scale up
> to a thousand-plus tools, because the savings compound as the catalog
> grows.
>
> And this one's my favorite: zero. Zero LLM calls needed to hit that
> benchmark. The entire graded suite runs at zero cost, because the
> deterministic core is what's actually doing the work.
>
> This isn't cherry-picked — it's scored across single-tool requests,
> multi-step chains, near-duplicate mix-ups, and knowing when to hold back
> on something destructive. It's the same suite we hold ourselves to every
> time we touch the code.

---

## Slide 6 — Why It's Different

> So why does this actually matter, beyond the numbers?
>
> It's free to run by default — no API key required just to get the core
> benefit. It gets *more* accurate as it narrows the field, instead of
> trading accuracy away for speed, which is usually the tradeoff people
> expect. It knows the difference between "I'm confident" and "I should
> probably ask first" — and it treats destructive actions with more caution
> than a simple lookup.
>
> And it's built to survive a catalog that never sits still — tools get
> added, renamed, deprecated, replaced, and this handles that live, no
> restart required.
>
> Last thing, and honestly the whole point of today: it's middleware. It's
> model-agnostic. It doesn't care what LLM you're using downstream, and it
> doesn't ask you to rebuild your agent around it — it just makes the one
> you already have a lot better at the thing that quietly breaks once you
> scale it up.

---

## Slide 7 — Close

> That's the pitch. I'd genuinely love to answer any questions you've got —
> and thank you, it means a lot to get the chance to show you this.

**[Stop talking. Let it sit for a second. Then take questions.]**
