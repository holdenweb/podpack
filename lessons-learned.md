# Lessons learned

Episodes worth not repeating, newest first.

A fifth companion to the four documents [`history.md`](history.md) names:
[`claude.md`](claude.md) says what podpack **is**, and its §8 what the working
preferences **are**; the [`adrs/`](adrs/) say **why** each choice was made;
[`README.md`](README.md) says **how** to use it; `history.md` says how it
**came to be**. This file records what went **wrong**, with enough of the
episode to recognise its shape again.

Where a lesson hardens into a rule it belongs in `claude.md` — §8 for a working
preference, §4's gotchas list for a substrate fact. This file holds the
episode, not the rule, and should stay short enough to read in one sitting.

---

## 2026-12-16 — Three copies of one rendered file

A uv download cache was added to the Containerfile of `holdenweb.com`,
`podpack` and `podpack-demo`, by editing each of the three files in turn. But
the Containerfile at a repository root is a *rendered instance* of
`src/podpack/substrate/data/Containerfile`, so all three edits were made to
output rather than to the thing that produces it.
`test_the_repo_root_is_the_rendered_substrate` caught it at the first byte of
the inserted comment. Left alone, a site running `substrate upgrade` would have
been handed the uncached file straight back.

Every signal was already in the tree: `substrate.json` sits at the repository
root recording a sha256 per managed file, the packaged copy carries an
`@@SITE_PACKAGE@@` placeholder the rendered ones resolve, and the three files
were byte-identical but for that one line. The duplication was even raised as
an open design question — *"whether that's worth a shared source is a design
call"* — while standing on the answer. **Three identical files are evidence of
one source, not of three maintainers.** Before editing a file that exists more
than once, find what renders it.

Both consequences were documented before the fact, which is the sharper half of
the lesson. README's *"A release that changes the substrate needs one more step
first"* prescribes `uv sync` then `substrate upgrade` before tagging, and
`ci.yml` enforces it with `substrate status --check`; `r0.13.1` was tagged and
pushed without that step and would have been refused at the gate. And `release`
cannot cut a substrate-changing release at all — it bumps, commits and tags in
one step, so the tag lands on a commit whose `substrate.json` still names the
previous version. Neither needed discovering. Both needed reading.
