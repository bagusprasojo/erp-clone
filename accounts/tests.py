from django.core.exceptions import ValidationError
from django.test import TestCase

from .validators import StrongPasswordValidator


class StrongPasswordValidatorTests(TestCase):
    def setUp(self):
        self.validator = StrongPasswordValidator()

    def test_valid_password(self):
        password = "Str0ng!Passw0rd"
        self.validator.validate(password)

    def test_invalid_password_raises(self):
        password = "weak"
        with self.assertRaises(ValidationError):
            self.validator.validate(password)
