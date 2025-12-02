import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class StrongPasswordValidator:
    """
    Enforce ERP policy: ≥12 chars and mix of upper/lower/digit/symbol.
    """

    def validate(self, password, user=None):
        if len(password) < 12:
            raise ValidationError(
                _("Password must contain at least 12 characters."),
                code="password_too_short",
            )
        if not re.search(r"[A-Z]", password):
            raise ValidationError(_("Password must include an uppercase letter."), code="missing_upper")
        if not re.search(r"[a-z]", password):
            raise ValidationError(_("Password must include a lowercase letter."), code="missing_lower")
        if not re.search(r"\d", password):
            raise ValidationError(_("Password must include a digit."), code="missing_digit")
        if not re.search(r"[\W_]", password):
            raise ValidationError(_("Password must include a symbol."), code="missing_symbol")

    def get_help_text(self):
        return _("Password must be ≥12 chars and include upper/lowercase letters, digits, and symbols.")
