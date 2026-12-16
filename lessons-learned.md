# Lessons learned

Episodes worth not repeating, newest first.

A fifth companion to the four documents [`history.md`](history.md) names:
[`claude.md`](claude.md) says what podpack **is**, and its §8 what the working
preferences **are**; the [`adrs/`](adrs/) say **why** each choice was made;
[`README.md`](README.md) says **how** to use it; `history.md` says how it
**came to be**. This file records what went **wrong**, with enough of the
episode to recognise its shape again.

`claude.md` is written mostly for Claude, and a lesson that hardens into a rule
a session must follow belongs there — §8 for a working preference, §4's gotchas
list for a substrate fact. This file is written for people: an account of what
happened and why it mattered, short enough to read in one sitting.

**Every entry ends with how to avoid the thing next time**, in a sentence or
two, stated as a habit rather than as a rule for any one file. An episode
without that is an anecdote.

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
one source, not of three maintainers**, and what renders them is the thing to
establish before editing any one of them.

Both consequences were documented before the fact, which is the sharper half of
the lesson. README's *"A release that changes the substrate needs one more step
first"* prescribes `uv sync` then `substrate upgrade` before tagging, and
`ci.yml` enforces it with `substrate status --check`; `r0.13.1` was tagged and
pushed without that step and would have been refused at the gate. And `release`
cannot cut a substrate-changing release at all — it bumps, commits and tags in
one step, so the tag lands on a commit whose `substrate.json` still names the
previous version. Neither needed discovering. Both needed reading.

That is the lesson, and it is not a new one. The technical trap — that a file
which exists three times is rendered from somewhere — was downstream of a
plainer failure: not reading what the project already says about itself.
[`creating-a-site.md`](creating-a-site.md) defines the substrate as *"the set of
files a site copies rather than imports: the alembic environment, the container
files Part 2 deploys with"*. [`README.md`](README.md) gives the release
procedure for changing one. [`claude.md`](claude.md) §4 carries a numbered list
of substrate traps under the heading *"Gotchas already paid for — do not
rediscover these"*. Three documents, a test and a CI job all said so before the
first edit was made, and the cost of reading none of them was a refused release,
a deleted tag and a version number spent.

The habit worth keeping is dull and cheap: before changing a file, read what
the project says about that file. The documentation here is unusually good,
which makes skipping it unusually expensive.
