"""The two unauthenticated forms, and the one way a site can reach them.

`/register` and `/reset` are the forms a podpack site exposes to anyone, and
flask-security takes their classes as *constructor* arguments. podpack builds
the `Security` instance, so without a passthrough there is no way for a site to
add a field to either -- which is the gap ADR-0043 records and this file keeps
closed.
"""

from typing import Any

from flask import Flask
from flask_security.forms import ForgotPasswordForm, RegisterFormV2
from markupsafe import Markup
from wtforms import Field, StringField
from wtforms.widgets import HiddenInput

from conftest import SiteFactory

OPEN = {"SECURITY_REGISTERABLE": True, "SECURITY_RECOVERABLE": True}
"""Both features on, because a form class nothing routes to proves nothing."""


def setattr_mailman(app: Flask) -> None:
    """The mail stand-in alone, for the site that names no forms."""
    app.extensions["mailman"] = object()


class MarkerWidget(HiddenInput):
    """A widget that renders something recognisable and counts as hidden.

    The shape a CAPTCHA field has to take. `hidden_tag()` renders a field
    because `isinstance(f.widget, HiddenInput)`, and since flask-wtf 0.13 it
    no longer wraps what it renders in a hidden div -- so a custom element
    emitted this way is inside the form and visible to the visitor, in a
    template nobody has forked.
    """

    def __call__(self, field: Field, **kwargs: Any) -> Markup:
        return Markup("<site-marker></site-marker>")


class MarkerField(Field):
    widget = MarkerWidget()


class SiteRegisterForm(RegisterFormV2):  # type: ignore[misc]
    """What a site's own form looks like: theirs, plus two fields.

    Two, because the difference between them is the finding. flask-security's
    templates render their own fields by name and everything else through
    `hidden_tag()`, so a field reaches the page only if its widget is hidden.
    A site adding a visible field to these forms *does* need to fork the
    template; a site adding a CAPTCHA does not.
    """

    site_field = MarkerField()
    visible_field = StringField("Not rendered by their template")


class SiteForgotPasswordForm(ForgotPasswordForm):  # type: ignore[misc]
    site_field = MarkerField()
    visible_field = StringField("Not rendered by their template")


def name_the_forms(app: Flask) -> None:
    """A site's `init`, doing the one thing this passthrough is for.

    It also stands in a transport, because both features being on means login
    sends mail and podpack refuses to start a site that cannot (`check_mail`).
    The same stand-in `test_mail_check.py` uses.
    """
    app.extensions["mailman"] = object()
    app.config["PODPACK_REGISTER_FORM"] = SiteRegisterForm
    app.config["PODPACK_FORGOT_PASSWORD_FORM"] = SiteForgotPasswordForm


def test_a_site_names_the_forms_and_flask_security_uses_them(
    site: SiteFactory,
) -> None:
    app = site(config_overrides=OPEN, init=name_the_forms)

    # flask-security keeps the classes in `forms`, keyed by the constructor
    # argument's own name, each wrapped in a `FormInfo`.
    forms = app.extensions["security"].forms
    assert forms["register_form"].cls is SiteRegisterForm
    assert forms["forgot_password_form"].cls is SiteForgotPasswordForm


def test_the_named_form_is_what_the_view_renders(site: SiteFactory) -> None:
    """End to end, because naming a class and serving it are two claims.

    The field reaches the page through flask-security's own unmodified
    template, which is the property the whole arrangement rests on.
    """
    client = site(config_overrides=OPEN, init=name_the_forms).test_client()

    for path in ("/register", "/reset"):
        page = client.get(path).data
        assert b"<site-marker></site-marker>" in page, path
        # And the half that is a limit rather than a feature: their template
        # renders its own fields by name, so a *visible* addition does not
        # arrive and a site wanting one has to fork after all.
        assert b'name="visible_field"' not in page, path


def test_a_site_that_names_nothing_gets_flask_securitys_own(
    site: SiteFactory,
) -> None:
    """The falsification. Without this, the two tests above would pass just as
    well against a podpack that ignored the config keys entirely and happened
    to be handed flask-security's defaults.

    It also pins the thing that makes `confirm_register_form` unnecessary:
    since 5.9 the default *is* `RegisterFormV2`, so one subclass covers
    registration whether confirmation is on or off.
    """
    app = site(config_overrides=OPEN, init=lambda app: setattr_mailman(app))

    forms = app.extensions["security"].forms
    assert forms["register_form"].cls is RegisterFormV2
    assert forms["forgot_password_form"].cls is ForgotPasswordForm
    # And the reason `confirm_register_form` needs no passthrough of its own.
    assert forms["confirm_register_form"].cls is None
    assert b"<site-marker>" not in app.test_client().get("/register").data


def test_a_field_may_depend_on_an_app_that_installs_later(
    site: SiteFactory, app_package: Any
) -> None:
    """The ordering this arrangement has to survive, asserted rather than hoped.

    `auth.install` runs before the apps, so a form class is resolved while the
    app a field needs has not been installed yet. That is only safe because a
    field looks its service up per request -- which is what this checks: the
    form is named by a site whose app registers the service afterwards, and by
    the time the page is served the service is there.
    """
    app_package(
        "latecomer",
        """
from flask import Blueprint
from podpack import SiteApp

blueprint = Blueprint("latecomer", __name__)


def _init(app):
    app.extensions["latecomer"] = "arrived"


site_app = SiteApp(blueprint=blueprint, init=_init)
""",
    )
    app = site(
        config_overrides=OPEN,
        init=name_the_forms,
        host_config={"site": {"name": "test site", "apps": ["latecomer"]}},
    )

    assert app.extensions["security"].forms["register_form"].cls is SiteRegisterForm
    assert app.extensions["latecomer"] == "arrived"
