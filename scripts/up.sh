#!/bin/bash
# Bring the suite up, always rebuilding, always stamping the commit.
#
# Two mistakes this exists to remove.
#
# Editing framework source under src/ needs a *rebuild*, not a restart: the
# source is baked into the image, so `podman compose restart` cheerfully brings
# back the previous code and the site behaves like the last build. Rebuilding
# unconditionally costs about six seconds when nothing has changed, because
# layers are content-addressed and an untouched file invalidates nothing. That
# is far cheaper than the puzzlement.
#
# And the image records the commit it came from, so /_status can answer "is this
# running the code I am looking at?" exactly rather than by comparing
# timestamps. A `-dirty` suffix means it was built from an uncommitted tree --
# which is normal while working, and worth knowing when it is not.
set -euo pipefail

# CDPATH is exported in some shells; with it set, bash echoes the matched
# directory on a `cd`, so the `$(cd ... && pwd)` below would capture the path
# twice and the `cd "$here"` after it would fail on the doubled value. Clear it.
unset CDPATH

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$here"

# A repository with no commits yet has no HEAD, so both of these fail and the
# stamp used to come out "unknown-dirty" -- which reads as a state rather than
# as the absence of one. A brand-new site hits that on its very first build.
if sha="$(git rev-parse --short HEAD 2>/dev/null)"; then
    git diff --quiet HEAD 2>/dev/null || sha="${sha}-dirty"
else
    sha="unknown"
fi

# SITE_NAME names the compose project, the image tag and backup.sh's root, and
# compose does not refuse a project name it cannot use -- it fixes it, and says
# nothing. Measured through podman's provider: `holdenweb.com` runs as
# `holdenwebcom`, `Holdenweb.COM` likewise, `my site` as `mysite`, `_leading`
# as `leading`. It lowercases, drops everything outside [a-z0-9_-], and strips
# leading punctuation. COMPOSE_PROJECT_NAME refuses all four, which is the
# asymmetry ADR-0037 records.
#
# The default comes from the checkout directory, where a dot is unremarkable,
# so the commonest way to acquire such a name is to accept the default. The
# cost lands later and elsewhere: `podman compose exec` reporting "service web
# is not running" about a container plainly there, and backup.sh keying its
# root on a name the running stack does not answer to.
#
# Said here, not enforced: a deployment already up under the stripped name is
# better started than held hostage to its own misnaming. configure-host.py
# refuses the value instead, at the point where it is still free to choose.
if [ -f .env ]; then
    # Loosely, deliberately. `export SITE_NAME=` and a leading space both
    # occur in real .env files, and a grep anchored at '^SITE_NAME=' has
    # reported a variable undefined that the file plainly set.
    declared="$(grep -E '^[[:space:]]*(export[[:space:]]+)?SITE_NAME=' .env | tail -1 || true)"
    declared="${declared#*=}"
    declared="${declared%\"}"; declared="${declared#\"}"
    declared="${declared%\'}"; declared="${declared#\'}"
    if [ -n "$declared" ] && ! printf '%s' "$declared" |
            grep -Eq '^[a-z0-9][a-z0-9_-]*$'; then
        used="$(printf '%s' "$declared" | tr '[:upper:]' '[:lower:]' |
                tr -d -c 'a-z0-9_-' | sed 's/^[-_]*//')"
        kept="$(printf '%s' "$declared" | tr '[:upper:]' '[:lower:]' |
                sed 's/[^a-z0-9_-][^a-z0-9_-]*/-/g; s/^[-_]*//; s/-*$//')"
        echo "warning: SITE_NAME=${declared} is not a project name compose keeps." >&2
        echo "  It will run this stack as '${used}', while .env, the image tag and" >&2
        echo "  scripts/backup.sh all say '${declared}' -- and will not mention it." >&2
        echo "  Setting SITE_NAME=${kept} in .env keeps the intent and the name." >&2
        echo "  Containers and volumes are keyed on the project name, so anything" >&2
        echo "  running now stays behind under '${used}' when the name moves." >&2
    fi
fi

# What the stamp will mean, rather than only what it is: /_status answers "is
# this running the code I am looking at?" from it. "building from unknown" was
# the entire message for a site's very first build, and reads as a failure to
# work something out rather than as the plain absence of a commit.
case "$sha" in
    unknown)
        echo "building from an uncommitted tree: this repository has no commits"
        echo "  yet, so the image is stamped GIT_SHA=unknown and /_status cannot"
        echo "  name the code it is running. The first commit here settles it."
        ;;
    *-dirty)
        echo "building from commit ${sha%-dirty} plus uncommitted changes, stamped"
        echo "  ${sha}: this image matches no commit, which is normal while working"
        echo "  and worth a second look on a deployment."
        ;;
    *)
        echo "building from commit ${sha}, with nothing uncommitted beside it"
        ;;
esac
GIT_SHA="$sha" exec podman compose up -d --build "$@"
