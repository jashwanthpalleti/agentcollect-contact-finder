# ABOUT.md

## Why this role

The hard problem you describe is the one I've already been living: getting AI to act on messy real-world data without quietly making expensive mistakes. I've shipped an agentic voice pipeline (Friday Rent) and a document-intelligence tool that runs in production for a property manager, and in both the interesting part was never the extraction, it was deciding when the system is allowed to act on its own and when it has to stop and ask a human. An AI-native team where the founder codes daily and the bar is what you shipped, not your title, is where I want to be.

## How you work with AI tools

I use Claude and Claude Code daily, but the part I actually care about is where I trust the model and where I don't. I let it move fast where a wrong answer is cheap and obvious: scaffolding, boilerplate, sketching two or three approaches before I commit to one, turning a rough idea into something I can run and react to. I override it on the correctness-critical path. On my property tool, the logic that decides which account a bill belongs to stays deterministic and inspectable, because a confident wrong guess there moves money against the wrong account, and a model that's "usually right" isn't good enough for that. So the rule I work by is simple: AI for breadth and speed, me for anything where being wrong is silent and costly. And I read its output against real consequences, not against whether it looks plausible, because plausible-but-wrong is the exact failure mode these tools are best at producing.

## Your last project

PropDoc, the document-intelligence tool I built and still run for a NJ property manager with 300+ units. It OCRs scanned utility bills, tax docs, and HOA notices and turns each page into a structured record their team can act on.

- **One ambiguity I faced and how I resolved it:** there's no clean source of truth for which property a bill belongs to. OCR mangles addresses, every vendor formats them differently, and one street has near-identical units (914 vs 924 Thomas Ave). So the real question wasn't "can I extract this," it was "how sure does the system need to be before it assigns a bill on its own, versus stopping to ask a human." I made that confidence threshold the center of the design, and most of the rest is downstream of that one call.

- **One tradeoff I made and why:** I went deterministic and rule-based for extraction and dedup, key on account plus property and keep the latest bill, instead of reaching for ML. It misses some edge cases, but every decision is inspectable in an audit ledger. When a misfiled bill means money moving against the wrong account, I'll take inspectable over clever every time.

- **One mistake I made and what I changed:** I shipped an address-correction fallback that silently fixed digit-swap OCR errors, reading 924 as 914 and just moving on. It worked in the demo. But silent correction is exactly the thing that misattributes a bill and nobody notices for months. I ripped it out and made low-confidence fixes visible and reversible instead of automatic.

- **One review comment that made me change my mind:** it came from the operator using it, not a code review. Early on I thought "extracted successfully" meant "done." She basically said she didn't want a cleaner output, she wanted to not have to re-check it. That flipped the whole thing for me, from "extract accurately" to "make every record trivial to verify and override." The audit ledger and the manual correction cards exist because of that one sentence.

## Anything you'd improve about this challenge or your CLAUDE.md

Two things, both the kind of feedback I'd give on the job.

First, the Stage A gate runs on the honor system plus git timestamps. Nothing structurally stops someone from reading CLARIFICATIONS.md first and then writing a PLAN.md that conveniently matches the answers. If you want that signal airtight, gate the clarifications behind a step that only reveals them after the plan is committed, a small script that prints the file, so the commit and the access are the same event.

Second, a small data bug: the example block in `mocks/README.md` doesn't match the actual fixture for Cedar Ridge Plumbing. The README shows the listing name as null and the enrichment confidence as 82, but `enrichment_responses.json` has the listing name populated as "Daniel Ortega" and the confidence as 84. Harmless here, but a doc example drifting from the real data is precisely the kind of thing my tool exists to catch, so I couldn't not flag it.
