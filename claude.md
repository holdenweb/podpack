Here's a description of a site creation and management framework. This directory
contains the framework itself; two sibling projects consume it.
I'd like you to help me move this project forwards in a controlled way.

# Project brief: podpack, a system for building and running web sites

*Written 2026-08-05 to bring a fresh Claude Code session up to speed. Amended by
Steve to dictate goals and guardrails. Rewritten 2026-08-06, after the framework
was built, to describe what now exists rather than what was planned.*

---

## 1. The goal

**Build a system that lets Steve create and manage web sites easily and
efficiently.** Not a single site — a repeatable way to stand one up, add
functionality to it, and run it.

`holdenweb.com` is the first site and doubles as the reference implementation:
whatever the system turns out to be, that site should be expressible in it.

**Single sites only.** podpack builds one site per running instance. It does not
serve several domains from one process and there is no host-based routing;
running two sites means two deployments — same packages, different config and
containers. This settles what an earlier draft of this brief called the question
that changes the design more than anything else, and it is what justifies one
`db.metadata`, one alembic history and one app list rather than registries keyed
by hostname. Do not add `SERVER_NAME` handling or a site registry.

---

## 2. Where the work lives

| Directory | What it is | State |
| --- | --- | --- |
| `~/sites/podpack` | **this repo** — the framework, plus the container substrate that runs it | on PyPI (0.9.5) |
| `~/sites/podpack-notes` | the notes app, in its own repository | on PyPI (0.1.4); installed by the demo site |
| `~/sites/podpack-demo` | a site, and the worked output of following `creating-a-site.md` | podpack-notes from PyPI; podpack from a git tag, on purpose — the one build left that exercises the image's git layer (§4) |
| `~/sites/podpack-pdf` | the PDF tools as a standalone installable package | on PyPI (0.2.2); **reconciled** — installs as a podpack app and still works as a plain blueprint (§5) |
| `~/sites/podpack-pages` | content for podpack sites — prose pages, a blog and course books, as three app kinds | on PyPI (0.3.5); installed three times over by holdenweb.com (ADR-0038) |
| `~/sites/podpack-qrcode` | QR code generation | on PyPI (0.2.2); installed by holdenweb.com |
| `~/sites/podpack-notebooks` | Jupyter notebooks published as static HTML | on PyPI (0.1.2); installed by holdenweb.com |
| `~/sites/holdenweb.com` | the first site, and the reference implementation (§1) | **adapted** and merged (§6); installs podpack and four apps from PyPI, with staging and production deployments on Opalstack |

*Versions as published on 2026-10-28.*

Guardrail carried over from the earlier sessions and still in force: **do not
change anything outside the current working directory without asking first.**
Reading is fine.

**Before reopening a settled question, read [the decision
records](adrs/README.md).** This brief says where the project is up to and
the README says how to use it; the ADRs say why each choice was made, what it
cost, and what was already rejected. They are immutable — a changed decision
gets a new record superseding the old, never an edit.

---

## 3. podpack: what now exists

**A site is a config file plus a list of installed apps.**

```toml
[site]
name = "example.com"
apps = ["podpack_notes"]
```

Adding a feature to a running site is a line in that file and a restart — no
code change, no rebuild, no change to `compose.yaml`. The full plugin API is
documented in [README.md](README.md); this is the shape of it. Building an app
against that API — packaging, running, testing and shipping one — is
[writing-an-app.md](writing-an-app.md), the counterpart to
[creating-a-site.md](creating-a-site.md).

### The contract

An app is a package exposing **one module-level `site_app`**:

```python
from podpack import Section, SiteApp
from .views import blueprint      # Blueprint("myapp", __name__, ...)

site_app = SiteApp(
    blueprint=blueprint,
    url_prefix="/myapp",       # a request; the site may mount it elsewhere
    nav=(Section("My App", "myapp.index"),),   # endpoint, not path
    init=None,                 # optional callable(app) for config and services
)
```

**The app's name is its blueprint's name** — `site_app.name` is derived, not
declared. It is the template namespace, the data and log directory names, and
the config section, so naming the blueprint is the decision that matters. It
reads from the blueprint because that name is already the app's public identity
(it prefixes every endpoint, and so every `url_for` and nav entry) and is what
podpack resolves an app from at runtime via `request.blueprint`. A second
declared copy could only drift, and when there were two, nothing detected them
disagreeing: the registry prepared one directory while the views used another and
`app_config()` returned `{}`, silently.

Everything else is convention:

- **`models.py`** — the registry imports it at install time. Defining a
  `db.Model` subclass registers it on `db.metadata` as an import side effect,
  which is the whole of model registration and the reason migrations can see an
  app the migration environment has never heard of.
- **`templates/<name>/`** — namespaced so two apps cannot collide. Search order
  is **site → app → podpack defaults**; Flask already searches the application's
  templates before any blueprint's, and podpack appends its own loader last, so
  an app extending `base.html` renders correctly on a site with no chrome of its
  own.
- **`data/`** — shipped data, seeded to the host on install *only if the target
  is empty*: the same "first time on this machine" rule as `db-init/`. The app
  then reads the host copy, so editing it on the host takes effect with no
  rebuild.
- **`[apps.<name>]`** in the config file — the app's own config namespace, read
  with `podpack.app_config()`.
- **`<data root>/<name>/` and `<log root>/<name>/`** — per-app directories
  created at startup. The compose file mounts the *roots*, which is what keeps
  installing an app out of it. File logging is attached to the app's package
  logger, so `logging.getLogger(__name__)` writes to `<name>.log` for free.

### Migrations

One alembic history. `podpack.migrations.target_metadata()` imports the
installed apps' models and returns `db.metadata` — deliberately **without**
building a Flask app, so a broken factory is not also a broken migration. A test
deletes `SECRET_KEY` and `SQLALCHEMY_DATABASE_URI` to keep that honest.

A one-shot `migrate` compose service runs `alembic upgrade head` before `web`,
gated by `service_completed_successfully`. That also retires the create_all race:
gunicorn starts several workers at once and the losers crashed on tables a
sibling had just made.

**The footgun, verified rather than assumed:** autogenerate sees exactly the apps
that are enabled, so running it with an app disabled really does propose
`op.drop_table(...)` for that app's tables. Always autogenerate against the full
app list. Per-app histories (`version_locations` plus `branch_labels`) are the
answer if this ever gets painful enough to justify multiple heads.

### Tests

`uv run pytest` — 198 tests covering what the registry promises: the app list
being configuration rather than code, models reaching `db.metadata`, template
namespacing and site override, seeding once and re-arming, and the migration
environment needing no Flask app.

---

## 4. The container substrate

No state and no host-specific setting lives inside a container: persistent state
bind-mounted from `$HOST_DATA_DIR`, host config read-only from `./config`,
secrets through the environment.

**The substrate now ships inside the package** (`src/podpack/substrate/data/`,
2026-08-13) and a site takes it with `podpack substrate init` and keeps it
current with `substrate upgrade` — three-way sync, never-clobber conflicts,
append-only configuration delivery; ADR-0026 has the rules. This repository's
root is itself a rendered instance of the packaged tree (`substrate.json` at
the root records it) and `test_the_repo_root_is_the_rendered_substrate` pins
the two byte-identical: **edit a substrate file at the root and its copy under
`src/podpack/substrate/data/` together**, or that test will tell you.

**Two environment files, split by what a restore does to them rather than by
secrecy.** `.env` holds what is *expected* to change on a new host — paths,
ports, `SITE_NAME`, worker count — and is the file you edit. `secrets.env` holds
what must come back *verbatim* — credentials, `SECRET_KEY`, the database name
and roles — and is the file you never open. Mixing them was what made restoring
require hand-editing a copy of a backup, a manual step in the one procedure that
should have none. Only `.env` is read for substitution, so `compose.yaml` refers
to no credential; note that `podman compose config` still expands `env_file`
contents, so its output is as sensitive as `secrets.env`.

`SITE_NAME` also names the compose project and the image, so two sites on one
host cannot collide. Distinct ports are still needed for a second site.

**This repository installs no app, and its lab's app list is empty.** podpack is
a framework; a repository that installed an app would be a site. The lab still
exercises everything underneath — containers, PostgreSQL, the migrate gate, the
per-app roots, the two environment files — with nothing on top, and its alembic
history is empty because the framework defines no models.

The demonstration of installing an app lives in `~/sites/podpack-demo`, which is
a site, and which was built by following [creating-a-site.md](creating-a-site.md)
rather than by copying this repository — so building it tests the document.

One thing learned getting there, worth not rediscovering: **an app must not
declare podpack as a dependency.** uv honours a git dependency's own
`[tool.uv.sources]`, so a sibling path inside the app leaks into every
consumer's resolution (`has no subdirectory ../podpack`), and naming podpack's
git URL instead only moves the problem — a site then has two different URLs for
podpack and uv refuses. An app is loaded *by* podpack, so podpack is present by
construction; a site depends on both and says so in its own pyproject.

`init-storage` → `postgres` (waits healthy) → `migrate` → `web`.

The image builds in two stages. `git` is installed at build time — uv shells out
to it for a dependency locked to a git source, which is how an app not published
to an index gets installed — but neither it nor uv nor uv's cache is needed to
run the site. Leaving all three in the builder halves the image, 398MB to 203MB.
That layer is load-bearing now, though only just: every app publishes to PyPI,
so a site normally needs no git at build time — holdenweb.com has needed none
since 9cd7a82 — but `podpack-demo` pins podpack to the tag `r0.9.1` through a
git source, and its build is the one that exercises the layer.

Adding an app from outside the repo is therefore two operations, not one:
`uv add` plus a rebuild puts the distribution *in the image*, and a line in
`app.toml` plus a restart *enables* it on the site. Only the second is the
config-and-restart the framework advertises.

Verified on a clean slate: host storage deleted, cluster re-initialised,
bootstrap re-run, and the migration creating the schema on PostgreSQL before the
site came up.

**Opalstack takes this suite as it stands.** Their AlmaLinux 9 servers run
rootless podman; an "Nginx Proxy Port" application hands you a port assignment
and a directory under `~/apps/`, which become `WEB_HOST_PORT` and the host roots
in `.env`, and their nginx proxies the site to that port. So the external port is
one line of per-host config, which is what `.env` is for. Two traps: their own
tutorial uses `podman-compose`, which ignores this suite's ordering gates
(gotcha 4), and containers need `loginctl enable-linger` to outlive a logout.
They also offer a managed PostgreSQL 17 — Steve's call (2026-08-07) is to keep
the container, since a pinned `postgres:17` upgrades when the site decides rather
than when the server does. Switching later is small: podpack learns about the
database only from `SQLALCHEMY_DATABASE_URI`.

### Gotchas already paid for — do not rediscover these

1. **Bind-mount ownership.** Servers drop to unprivileged uids (999 for
   `postgres`, 10001 for the app) and cannot write to host directories they do
   not own. Fixed by `init-storage`: a throwaway root container that chowns the
   mounts before anything else starts, gated by
   `depends_on: {condition: service_completed_successfully}`. Works on macOS
   virtiofs and rootless Linux.
2. **PostgreSQL demands mode 0700 on `PGDATA`**, and a bind mount point's
   permissions belong to the host (world-writable on macOS virtiofs). So the
   host directory mounts at `/var/lib/postgresql/data` and `PGDATA` points one
   level deeper at `.../data/pgdata`, which `initdb` creates itself. Never
   pre-create that sub-directory.
3. **Podman splits `["CMD", ...]` healthcheck arguments on whitespace**, so an
   inline `python -c "..."` probe arrives mangled and dies with a SyntaxError.
   Use a script file — `container/healthcheck.py`. Only shows up under the
   Compose v2 provider, not `podman-compose`.
4. **`podman-compose` silently ignores `depends_on` conditions**, and every
   ordering guarantee here rests on them — so it is not an alternative front
   end, it is a broken one. Measured: a service gated on another's completion
   started in the same second rather than waiting five. Under it, `init-storage`
   stops preceding the servers (gotcha 1 returns), `web` stops waiting for
   `migrate`, and nothing waits for PostgreSQL. Matters because Opalstack's own
   container tutorial uses `podman-compose`.
5. **A PostgreSQL config file outside the data directory means initdb's
   generated one is ignored entirely** — so `hba_file` and `ident_file` must be
   named explicitly, and all three files mounted together. Upside:
   `ALTER SYSTEM` fails by design, keeping config in version control.
6. **`pg_isready` needs `-U` and `-d`** in the healthcheck, or it reports the
   server ready before the bootstrap has created the application's database.
7. **`pg_ctl reload` must run as `-u postgres`**; it refuses to run as root.
8. **Ports on this machine.** 8456 is the real site's local port; 5432 is a
   native `postgres`; 27017 is a native `mongod`. This suite uses 8458/5433, and
   the MongoDB lab 8457/27018.
9. **Bootstrap scripts in `/docker-entrypoint-initdb.d` only run while the data
   directory is empty** — and since it is on the host, that means "first time on
   this machine", not "each time the container is recreated". Re-arming means
   deleting the host data directory. App data seeding follows the same rule.
10. **Apps live under an `apps/` level**, not beside `postgres/`, so the two
   chowns cannot reach each other. A single recursive chown of the data root
   would take the database's data directory with it and undo gotcha 2.
11. **Do not give SQLAlchemy pool options it did not ask for.** SQLite's
    StaticPool rejects `pool_size` outright, so podpack passes through only the
    keys the site actually set. Supplying defaults made it unable to run on
    SQLite at all.
12. **A venv is tied to its absolute path, twice over.** Console-script shebangs
    carry the interpreter path, and the project is installed into it as an
    editable pointing at `<workdir>/src`. So a moved venv gives both
    `gunicorn: not found` (exit 127, which reads like a PATH problem) *and*
    `ModuleNotFoundError`. `uv sync` will not repair it, because it audits
    packages rather than scripts. Two faces of the same trap:
    - on the host, renaming the project directory — `rm -rf .venv && uv sync
      --all-groups`. This bit when `podman/` became `podpack/`.
    - in the image, the two build stages must share a `WORKDIR`. Mostly this
      fails loudly, because `COPY --from=builder /app/.venv` cannot find its
      source; only setting both to *different* values yields the broken image.
13. **Do not try to delete something out of an earlier image layer.** The layer
    that added it still carries the files and the deletion only adds another on
    top, so the image grows. Not shipping it — a second stage — is the only way
    to not ship it.
14. **`.dockerignore` patterns anchor to the context root.** A bare
    `__pycache__/` excludes nothing under `src/`; it needs `**/__pycache__`.
    Written the wrong way the file looks right, does nothing, and the image goes
    on shipping bytecode compiled on the laptop — including valid `.pyc` for
    migrations deleted long ago, which are loaded in preference to compiling the
    source actually present. Verify an ignore file by building and looking.
15. **Framework source is baked into the image, so `restart` is not a rebuild.**
    Editing anything under `src/` and then restarting brings back the *previous*
    build: the site behaves like the last commit and nothing says why. Use
    `./scripts/up.sh`, which always rebuilds — about six seconds when nothing
    changed, since layers are content-addressed — and stamps the commit into the
    image, where `/_status` reports it as `build_commit`. Only mounted config
    (`config/*.toml`, `*.conf`) is a restart-only change.
16. **Revisions are generated on the host, never in the container.**
    `/app/alembic/versions` is root-owned while the image runs as uid 10001, so
    `alembic revision --autogenerate` there does the whole comparison and dies
    on the final write; and `--rm` would discard the file anyway. Code being
    read-only to the process running it is correct — applying migrations is a
    container's job, authoring them is not.
17. **Compose does not refuse a project name it cannot use. It quietly uses a
    different one.** `name: ${SITE_NAME}` lowercases the value, drops
    everything outside `[a-z0-9_-]` and strips leading punctuation, saying
    nothing: measured through podman's provider, `holdenweb.com` and
    `Holdenweb.COM` both run as `holdenwebcom`, `my site` as `mysite`,
    `_leading` as `leading`. `COMPOSE_PROJECT_NAME` refuses all four, and the
    quiet half is the one podpack uses — the asymmetry
    [ADR-0037](adrs/0037-a-deployment-is-named-separately-from-its-site.md)
    records. The stack then answers to a name that appears in none of the
    site's own files, which surfaces later and elsewhere: `podman compose exec`
    reporting *"service web is not running"* about a container plainly there,
    and `backup.sh` keying its root on what `.env` says. Since
    `configure-host.py --site-name` defaults to the checkout directory, where a
    dot is unremarkable, accepting the default is the commonest way in. It now
    refuses such a name before writing anything, and `up.sh` warns when `.env`
    carries one — warns rather than refuses, because a deployment already up
    under the stripped name is better started than stopped.

### Still open here

- **MongoDB as an optional backing service — decided and shipped** (this was
  the open question here; settled by ADR-0028/0029, 2026-08-13). podpack offers
  it as a compose *overlay* the site chooses through `COMPOSE_FILE` /
  `podpack substrate init --services`, with the client wired into
  `app.extensions` by the site's own `init`, as mail was until ADR-0041 made
  it an app (ADR-0025):
  `src/podpack/services/` catalogues it and `compose.mongodb.yaml` ships the
  overlay. PostgreSQL is required, MongoDB optional (ADR-0029). The
  `COMPOSE_PROFILES=mongo` shape once sketched here was measured and rejected —
  a compose *profile* leaves `depends_on` unresolved, which is exactly what the
  ordering gates need; ADR-0028 records that measurement. The lab that raised
  the question lived at `holdenweb.com/scratch/podman/`.
- **An app upgrade process, deliberately deferred.** Installing an app is
  handled; upgrading one to a version whose expectations have changed is not.
  Two known gaps, both harmless today because no app yet ships data:
  - Shipped `data/` seeds **once** and never again, since the rule is "only if
    the target is empty". An app that adds a file in a later version never
    delivers it to a host that already has the directory.
  - There is no once-only *code* hook. `SiteApp.init` runs every boot, so an app
    needing genuine first-run work — generating a key, building an index — has
    to detect emptiness itself and reimplement the rule.

  Steve's call (2026-08-07): not yet. The trigger to watch for is not "a real
  app" but specifically **an app that ships data expected to change with its
  code** — `podpack_pdf` is real and ships none. Solving it early would mean guessing
  at what versioned seed data needs to do; solving it late means one migration.

  Since 2026-08-13 the machinery for the eventual answer exists: the substrate
  sync engine (`podpack.substrate`) is deliberately generic — manifest,
  baselines of what podpack rendered, three-way rules — and app shipped-data
  is its designed-for second consumer. Still deferred, same trigger.

---

## 5. `podpack-pdf`: the first external plugin — reconciled

`~/sites/podpack-pdf` (formerly `~/sites/pp-pdf`, and before that
`~/sites/hwpdf`) holds the PDF booklet and page-splitting tools. It was built
against the *speculative* discovery design in
an earlier draft of this brief rather than the registry that actually got built,
so the two did not fit together. They now do, along the lines this section
originally recommended: a `site_app` alongside the existing `pdf_blueprint`
export, with the entry point kept.

| | `podpack-pdf` as a plain blueprint | `podpack-pdf` under podpack |
| --- | --- | --- |
| Discovery | entry point `[project.entry-points."holdenweb.apps"]` | import name `podpack_pdf` listed in `apps` |
| What is discovered | a bare `Blueprint` | `site_app: SiteApp` |
| Mount point | the host's argument to `register_blueprint` | `[site.mounts] pdf`, defaulting to the app's own |
| Base template | its own `pdf/standalone.html` | the site's `base.html` |
| Registration hook | `blueprint.record_once` | `SiteApp.init` |
| Nav, models, data, per-app dirs | none | supported by the registry |

Both halves work and are tested independently; podpack is an optional import in
that package, guarded with `find_spec`, so it stays usable by a site that has
never heard of this framework. That is a genuine virtue of how it was built and
was deliberately not thrown away.

Two things changed on **this** side to meet it:

- `Section` holds an **endpoint name**, not a path, so nav resolves through
  `url_for` and follows an app wherever it is mounted. An entry naming an
  endpoint no view provides is now a boot failure, because a bad one breaks the
  chrome on every page rather than 404ing on one.
- `SiteApp.url_prefix` became a request rather than a claim: a site overrules it
  in `[site.mounts]`, keyed by app name. The app list decides *whether* a feature
  is installed; the shape of the address space stays the site's. It sits under
  `[site]` because it is site policy, not app configuration — while it lived in
  `[apps.<name>]`, `app_config()` handed the app a decision it has no part in.
  A mount naming an app that is not installed is a boot failure, since a table
  of its own is a table that can drift from the app list.

Where the two contracts already agreed, and it was worth keeping: **both
namespace templates under the app's own name, and both rely on Flask searching
the application's templates before any blueprint's so the site can override by
shadowing.**

Growing entry-point discovery in podpack — the hybrid the earlier draft
described, entry points for discovery and the config list for ordering and
enablement — remains the alternative to the config list. It is more work and
should wait until there are enough apps for the list to feel like a chore.

---

## 6. `holdenweb.com`: adapted, and long since merged

Converted 2026-08-12/13 on a branch called `podpack`, merged to `main`, which
is where it has been developed since; the branch name survives only in this
heading's history. Its factory delegates
to `podpack.create_app(site_package="holdenweb", init=_wire)`; its own routes
are the in-repo app `main` (front page, `/config`, `/ip`, `/python`, legacy
redirects); content moved out to `podpack-pages` (one name space, Markdown
searched before HTML, at `/pages/`), QR codes to `podpack-qrcode`, and the
built-in PDF tools were deleted in favour of installing `podpack_pdf`. Its alembic
history gained a true root revision, so a fresh database builds from empty —
which is also what the `migrate` container needs. The two new apps then lived
in /tmp, awaiting their GitHub repositories, and the site's sources were local
paths — which is why its container build was
blocked, a path source being unable to survive one. All of that is finished:
both have repositories, both publish to PyPI, and the site names plain
versions. It now installs seven apps from five distributions, `holdenweb`
itself plus `podpack-pages` three times over (ADR-0038), `podpack-notebooks`,
`podpack-qrcode` and `podpack-pdf`.

### Settled: the guardrails from the original brief

All three were open when the brief was written; none is now (checked
2026-10-28).

- **Configuration was the largest part of the adaptation.** holdenweb.com read
  *everything* from the environment; it now takes non-secret settings from
  `config/app.toml`, mounted at `PODPACK_CONFIG`, and only secrets from the
  environment.
- **`HTTPContentSource` was mothballed by deletion**, as Steve chose, and is in
  no source file. The `/asset/` route and the relative-URL rewriting that had to
  survive it live on in `podpack-pages` (`rewrite_relative_urls` since 0.3.4),
  where content went.
- **Content is a plugin.** It moved out to `podpack-pages`, as above.

### Settled: uwsgi goes, and the `deploy` utility with it

The original brief asked for `uwsgi.ini`'s hardwired Opalstack paths
(`/home/sholden/apps/second-alma/`) to be made relative to a configuration
parameter, with a `deploy` utility to establish it. **That work is cancelled.**
Containers run on Opalstack (§4), so the deployment is the compose stack and
uwsgi is not in the picture at all. gunicorn calls the factory directly —
`gunicorn 'holdenweb:create_app()'` — exactly as podpack's Containerfile already
does.

What that removes: `uwsgi.ini`, `wsgi.py`, the `pyuwsgi` dependency, and the
module-level `app = create_app()` / `application = app.wsgi_app` at
`__init__.py:315-316`.

**The last of those is the real prize, and it is structural.** `wsgi.py` is the
*only* importer of `app` and `application`, so those lines exist solely to feed
uwsgi — and because of them, importing `holdenweb` builds a Flask app as a side
effect, which is why `alembic/env.py:11` constructs an entire application just to
reach `db.metadata`. Dropping uwsgi breaks that chain and a broken factory stops
being a broken migration. podpack already has that property and a test that keeps
it honest, by deleting `SECRET_KEY` and `SQLALCHEMY_DATABASE_URI` before building
the migration metadata.

What does *not* vanish, only relocate: `workers`/`threads` become gunicorn's
`--workers` (already `GUNICORN_WORKERS`); `master`/`daemonize`/`pidfile` become
podman plus `restart: unless-stopped` plus `loginctl enable-linger`;
`http-socket` becomes `WEB_BIND_ADDR`/`WEB_HOST_PORT`. The one genuine loss is
`touch-reload`, which has no container equivalent — `./scripts/up.sh` is a
rebuild rather than a reload, and `gunicorn --reload` covers development.

---

## 7. What's next

*Reviewed 2026-09-22: the first two are done and are kept struck rather than
deleted, because the order they happened in is the argument for the third.*

1. ~~**Publishing.**~~ Every app has a repository and publishes to PyPI by
   trusted publishing. The path sources, and the container build they blocked,
   are gone.
2. ~~**Then holdenweb.com goes to git sources.**~~ Overtaken: it went straight
   past git sources to plain versions (9cd7a82), because publishing landed
   first. The git-source interim was planned and never needed.
3. **The package-upgrade workflow**, still the open one, and now the only thing
   between a release and a running site that a person has to remember.
   `uv lock --upgrade-package` remains the interim mechanism. What `podpack
   upgrade` should do is lock, sync, re-exec and apply the substrate as one
   command — and the case for it got stronger in September, when this site's
   substrate trailed its library by five days because the two steps are
   separate and only one of them is obvious.
4. Housekeeping: `base_url`. (The MongoDB lab is dealt with — see §4.)
5. **Decide about `podpack-pdf`'s two discovery routes.** It exposes both a
   `holdenweb.apps` entry point resolving to a bare blueprint and a `site_app`
   for podpack. Both work and are tested; the entry point is what keeps the
   package usable by a site that has never heard of this framework. Keep both,
   or drop one, but do it deliberately rather than letting the entry point rot.

Settled 2026-08-08, so it is not reproposed: app distributions should be named
`podpack-<app name>` as a **convention** only. Discovering apps by scanning for
that prefix was considered and rejected — a scan installs nothing, so the
dependency entry stays; what it would replace is the `apps` list, which is the
part that decides what is enabled without a rebuild and in what order; and it
finds nothing under an editable install, so it would fail exactly where it is
most wanted. Entry points remain the answer if the list becomes a chore.

Not on this list any more: reconciling the PDF tools, which is done (§5).

---

## 8. Working preferences

- **Verify by running.** Every claim about the container work was checked
  against a live stack, and that is what caught the ownership, `PGDATA`,
  healthcheck and SQLite-pooling bugs. Do not report something as working on the
  strength of the code reading alone. Where a test asserts a framework
  guarantee, check it fails when the mechanism is disabled — a test that cannot
  fail is not evidence.
- **A search that finds nothing has two explanations, and the pattern is the
  first to rule out.** `grep '^MAIL_PASSWORD=' .env` returned nothing and was
  reported as "`.env` does not define it". The line read `export
  MAIL_PASSWORD=`, and that false negative went into a diagnosis. An absence
  is a finding only once the instrument has been shown to work — search
  loosely first (`grep -i mail`), then narrow.
- **A name is not an identity.** `@localhost/holdenweb` was reported as the
  production database. `psql -l` shows a `holdenweb` database on this laptop,
  next to `holdenweb-orig`. One command would have settled it, and the
  overstatement was repeated twice before anybody checked.
- **Two examples are not a convention.** A `test-` prefix in two conftests was
  described as a house rule while a third file quietly did otherwise. If a
  pattern is worth asserting it is worth sweeping for — an AST pass over both
  suites took one command and found the exception.

  These three are one habit wearing three hats: stating a conclusion when the
  check that would confirm it is seconds away. Take the seconds. State claims
  at the confidence the evidence carries, and when a claim turns out to be
  wrong, say so plainly rather than letting the correction ride along inside
  the next answer.
- **Run the commands you document.** The README carries about twenty of them,
  and they are as much a claim as anything in the code. `alembic revision
  --autogenerate` sat there for weeks as the documented way to make a migration
  and could never have worked — the only commands anyone had actually run were
  the read-only ones beside it. A documented command that has not been executed
  since it was written is an untested assertion.
- **Comments explain *why*, not *what*.** The code does this consistently — the
  note on unbound extensions, on why `PGDATA` is a sub-directory, on why engine
  options are not defaulted. Match that density.
- **Config belongs to the host and to version control**, not to whoever last had
  a superuser session — the reasoning behind read-only mounted config and the
  deliberate breaking of `ALTER SYSTEM`.
- **Secrets in the environment; everything else in files.**
- **Test secrets are prefixed `test-`** — `test-secret-key`,
  `test-password-salt`, `test-mail-password`. Not decoration: the prefix makes
  a real value pasted into a test obvious on sight, and means nothing in a
  suite can be mistaken for something needing rotation. The exception is a
  test *about* the shape of a secret: `test_secrets.py` names its values
  `a-real-looking-value` precisely to assert that a legitimate secret is not
  mistaken for an unedited placeholder, and prefixing them would blur what it
  is claiming.

  A test must also never rely on a secret it did not set itself. Twenty-seven
  of holdenweb.com's passed for months on a `MAIL_PASSWORD` that
  `load_dotenv()` was pulling out of a developer's gitignored `.env` — a file
  the suite never mentions and CI would not have had. Reduce the env file to
  nothing and the suite should still pass.
- **Flag concerns, then finish the job.** Prefer being told about a problem
  alongside completed work, rather than being asked about it first.
