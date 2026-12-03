# ADR-0043: The site names the forms login shows

**Status:** Accepted — extends [ADR-0033](0033-login-is-core.md), which made
podpack the builder of the `Security` instance

**Date:** 2026-12-03

## Context

ADR-0033 moved login into the framework, and with it the construction of
flask-security's `Security` object. That was right for the reason the record
gives, and it closed a door nobody had needed yet: **flask-security takes its
form classes as constructor arguments**, not as config keys, and
`Security.init_app` has been deprecated since 5.6.1. So after ADR-0033 a site
had no way to influence the forms at all.

The door was knocked on in December 2026. `/register` and `/reset` are the two
forms every podpack site exposes to anybody, and they are what bot traffic
finds: holdenweb.com's HW-0038 was written after a stranger reported being
mail-bombed through them. That record bounded the *damage* — a unique
constraint per recipient, and a site-wide cap — and deliberately did not reduce
the number of requests. Measured afterwards, the cap turned out to be a pool
shared with honest visitors, so an attacker spending it holds registration and
password reset shut for everyone at about twenty requests an hour.

What reduces the requests is a field on the form. The site could not add one.

The shape to copy was already next door. `mail_util_cls` passes through
`auth.install` in exactly this way, for the same underlying reason — it is a
constructor argument, and podpack owns the constructor.

## Decision

`auth.install` takes `register_form` and `forgot_password_form`, and
`create_app` fills them from `PODPACK_REGISTER_FORM` and
`PODPACK_FORGOT_PASSWORD_FORM` in `app.config`, read after the site's own
`init` has run. Each is passed to `Security` only if it is set: flask-security's
defaults are real classes, so handing it `None` would mean *no form*, not *your
default*.

podpack has no opinion about what belongs on those forms. It knows only that
nothing else can reach them.

**Two, and not four.** Since flask-security 5.9 `register_form` defaults to
`RegisterFormV2` and `confirm_register_form` to `None`, so one subclass covers
registration whether confirmation is on or off. `login_form` is left out
deliberately: a form that already costs an attacker a known password is not
where an extra field earns its place.

## Consequences

**A site can add a field that flask-security's own templates render, and it
does not have to fork them** — but only a hidden one. Their templates render
their own fields by name and everything else through `hidden_tag()`, and
flask-wtf renders through that every field whose widget is a `HiddenInput`,
without wrapping it in a hidden div since 0.13. So a widget that subclasses
`HiddenInput` and emits a custom element arrives inside the form and visible to
the visitor. A *visible* extra field does not arrive at all, and a site wanting
one still has to fork. `tests/test_login_forms.py` asserts both halves, because
the second is the one that will surprise somebody.

**A form class is resolved before the apps install.** `auth.install` runs
between the site's `init` and `install_apps`, so a field whose validation needs
a service cannot look that service up at class definition time. Looking it up
per request is the only safe pattern, and there is a test that builds exactly
that arrangement rather than leaving it to a comment.

**Two more `PODPACK_*` config keys**, set by a site in its own `init` and read
nowhere else. That is three now, counting `PODPACK_MAIL_UTIL_CLS`. A fourth
should prompt the question of whether this wants to be one mapping of
constructor keyword arguments instead — see the alternatives.

## Alternatives considered

**A dict of constructor keyword arguments, passed through whole.** More
flexible and shorter, and the reason against it is that it is not a
passthrough but a hole: `datastore`, `app` and twenty-nine form classes would
all become a site's to set, with no way to say which of them podpack still
guarantees. Two named parameters say what is supported; a dict says
everything is, including the combinations nobody has tried.

**Let the site construct `Security` itself.** That is ADR-0033 undone, and its
record already costs out what each site then carries.

**Put the CAPTCHA field in podpack, on podpack's own forms.** ADR-0029's
reason, one layer up: nothing in podpack requires a CAPTCHA, and a framework
that shipped one would make every site carry a secret, a table and a
JavaScript asset to run a login page. ADR-0044 takes the other route.

**Check the payload in a `before_request` hook instead of on the form.** It
needs to know each protected endpoint by name, it runs outside wtforms so a
refusal has no field to attach an error to, and it still leaves the widget
with nowhere to render. The form is where both halves of the problem already
meet.

**Pass all twenty-nine form classes through.** A mechanism built for demand
that does not exist. Two is what `/register` and `/reset` need, and a third
can be added by whoever needs it, in one line each.
