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

---

## 2026-12-09 — Two messages that were true and useless

`./scripts/up.sh`, in a site that had been cloned and nothing else:

```
building from unknown
error while interpolating x-podpack-services: required variable COMPOSE_FILE
is missing a value: compose.yaml alone is not a complete podpack stack. ...
```

Both lines were correct. The repository had no commits, so the stamp was the
absence of one; `.env` did not exist, so `COMPOSE_FILE` had no value and the
guard at the top of [`compose.yaml`](compose.yaml) stopped the project before
anything was built. Nothing was broken, and establishing that took a session.

The first line is the smaller half and the easier fix. It named a value it
could not determine, said nothing about what the value is for, and `unknown` is
the commonest case there is — every site meets it on its first build.
**A message that reports an absence and stops there reads as the program
failing.** `up.sh` now says what each stamp will mean at `/_status`: this
commit, this commit with uncommitted changes beside it, or nothing nameable
until the first commit.

The other half is still true as this is written. `x-podpack-services`, the
guard that fired, ends *"set it in .env, e.g.
COMPOSE_FILE=compose.yaml:compose.postgres.yaml"* — and `.env` is generated.
`scripts/configure-host.py` writes that line and eight others, and then refuses
to overwrite the file, so a reader who follows the advice hand-edits a file the
project would have written and may later meet the script declining to touch
what they wrote. The sentence is accurate and points away from the route the
repository ships, which is the same shape as doing by hand what a script in the
checkout already does.

The habit: a message about something missing names what the absence costs and
the command that supplies it, and that command is the one the project ships.
A guard that fires on a generated file names its generator.

---

## 2026-12-09 — One word with two meanings

`podpack-altcha`'s form field, finding no guard in `app.extensions`, warned:

> an AltchaField is on a form but podpack-altcha is not installed on this site

podpack's "installed" means *named in `[site] apps`*: [`README.md`](README.md)
opens with *"A site is a config file plus a list of installed apps"*, and that
list is what makes the registry call an app's `init`, which is the only thing
that registers the guard. Python's "installed" means the distribution is
importable. Read in the second sense the warning describes a state that cannot
arise — with no distribution there is no `AltchaField` to put on a form — so
the branch looks like a guard against the impossible. That is how it was read,
by the author of the vocabulary, and the reading is a fair one: a log line
arrives with nothing around it.

The two conditions are independent, which is the point of the degradation
([ADR-0041](adrs/0041-sending-mail-is-an-app.md)). holdenweb.com carries
`podpack-altcha` as an unconditional dependency in `pyproject.toml` and
`podpack_altcha` in `app.toml`'s apps list; delete the second and every import,
form and page still works, with the field accepting whatever it is given.
**A term the glossary defines is still ambiguous in a message that travels
without the glossary.**

As in the episode of 16 December, the answer was already in the tree. Three
lines from one of the sentences that obscured it, the widget template's own
commentary reads *"a form could import the field from this distribution without
the site listing the app"* — the distinction stated exactly, in the file least
likely to be open while a log line is being puzzled over. The message now
names the list, and so do the five sentences around it that said it the old
way.

The habit: house vocabulary is free in prose that sits beside the code and
costs something in anything read on its own — a log line, an exception, a
refusal. Those name the mechanism: "not in `[site] apps`", not "not installed".
