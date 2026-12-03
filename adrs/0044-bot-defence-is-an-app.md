# ADR-0044: Bot defence is an app

**Status:** Accepted — on the model of
[ADR-0041](0041-sending-mail-is-an-app.md), and depends on
[ADR-0043](0043-the-site-names-the-forms-login-shows.md)

**Date:** 2026-12-03

## Context

holdenweb.com was mail-bombed through `/register` and `/reset` in November
2026. Its own HW-0038 bounded what the abuse *costs* — one message per
recipient per fifteen minutes, a site-wide hourly cap, both as unique
constraints rather than counted checks — and deliberately left the number of
requests alone.

Measuring that afterwards is what forced this record. The site cap counts every
message in a rolling hour with no filter on recipient or template, so it is one
pool shared by registration, confirmation and reset. An attacker spending it
does not merely stop being able to send: they hold the forms shut for everybody
else, at about twenty requests an hour, indefinitely, because the window rolls.
The throttle bounds the damage by spending a resource honest visitors need.

A proof-of-work check stops the requests before they reach that resource, so
the budget stays available and the cap can go back up. The two are
complements.

The contacts app, which ADR-0040 and ADR-0041 both assume every site will have,
adds a third unauthenticated form — one whose whole purpose is to accept input
from strangers. So this wants to land before or alongside it rather than after.

**GateCHA was the first recommendation and was rejected.** It is a self-hosted
ALTCHA management server, and reading ALTCHA's own documentation afterwards
dissolved the case for it: *"When using the library, verification is entirely
cryptographic and requires no API calls."* There is an official MIT-licensed
Python library with no dependencies, and the widget fetches its challenge from
the site's own endpoint. What a server would have contributed is API-key
management, a dashboard, replay protection, and a behavioural score whose own
documentation concedes it rates assistive-technology users alongside bots.
Against that it would have added a Go service, its database, a container, a
third kind of key with a silent-failure mode, an HTTP round trip inside every
protected POST, and a new way for a login page to be down.

## Decision

Bot defence is an app: **`podpack-altcha`**, app name `altcha`, outside this
repository and installed like any other.

Not core, for ADR-0029's reason: nothing in podpack requires a CAPTCHA, and a
framework that shipped one would make every site carry a secret, a table and a
vendored JavaScript asset in order to serve a login page. Not twenty lines in
each site's own `init` either, for ADR-0041's: that is the shape mail moved
away from, and this wants the app machinery — `[apps.altcha]`, `needs_secrets`,
a table, a command — more than mail did.

It is named after the **protocol**, not after any server. The app name is the
blueprint's name (ADR-0003) and so the template namespace, the config section
and the directory names, which makes it expensive to change; naming it for
ALTCHA keeps a later move to a different backend a change of implementation
rather than a rename of everything.

**It cannot be depended on, and does not need to be.** ADR-0041 settled that an
app may not declare that it needs another, so consumption is by lookup and
degradation: `current_app.extensions.get("altcha")` in a view, and
`{% include "altcha/widget.html" ignore missing %}` in a template, which is a
no-op on a site that has not installed it because the template does not exist.
On flask-security's own forms it arrives as a field, through ADR-0043.

## Consequences

**A visitor without JavaScript cannot submit a protected form.** ALTCHA's
widget documents no fallback. That is acceptable for registration and password
reset and is not acceptable for a public utility form, which is the argument
for protecting as few forms as the threat justifies — holdenweb.com's QR code
and PDF tools are deliberately left alone.

**Single use is the integrator's problem, so the app carries a table.** The
library has no replay protection and its own example server does not add any;
verified by running, the same payload was accepted three times. The registry is
keyed on the challenge's HMAC signature and a replay is a primary key refusing
an INSERT, which holds at any worker count — the property a check-then-insert
does not have.

**A vendored JavaScript asset to keep current.** Self-hosted so that no login
page makes a third-party request, which means somebody has to notice when it
goes stale. Widget majors are not interchangeable with library protocol
versions, and a mismatched pair renders perfectly and never solves, so this is
a real maintenance obligation rather than a version bump.

**A site that installs it must set a secret**, and a site that sets none is
refused at boot. Not because an unsigned challenge is a bypass — it is not;
measured, such a challenge fails its own verification — but because it would
reject *every* visitor, which is an availability failure dressed as a working
CAPTCHA.

**podpack grows two config keys and two constructor parameters** it would not
otherwise have, which is ADR-0043's cost rather than this one's, and is the
price of the framework owning login.

## Alternatives considered

**Run GateCHA.** See Context: a server, its database and a third kind of key,
in exchange for features this estate either has elsewhere or does not want.

**ALTCHA Sentinel**, their commercial product, which is where the adaptive
scoring and spam classification actually live. A sensible thing to buy if
those are ever wanted; nothing here forecloses it, because the app is named
for the protocol and `passed()` is the single place a backend swaps.

**hCaptcha or reCAPTCHA.** A third party on every protected page, told who is
registering for what, which is the opposite of what a self-hosted estate is
for.

**Rate limiting instead.** It is what HW-0038 already is, and the measurement
in Context is why it is not sufficient on its own: a cap bounds the damage by
spending something honest visitors need.

**A honeypot field alone.** Cheap, accessible, no JavaScript, and worth having
— but it stops the bot that fills every field and nothing else, and the
traffic in question was already targeted enough to be worth measuring.
Nothing here prevents adding one.

**Close the forms.** holdenweb.com tried it for an afternoon and discarded it:
it stops the requests by stopping the feature, and sign-up being public is a
decision its own HW-0015 records.
