from __future__ import annotations

import pyotp
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Role(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    permissions = models.JSONField(default=dict, blank=True)
    require_mfa = models.BooleanField(default=False)
    is_system = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Team(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    manager = models.ForeignKey(
        "User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="managed_teams",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    """
    Custom user with RBAC role and optional 2FA secret.
    """

    full_name = models.CharField(max_length=255, blank=True)
    role = models.ForeignKey(
        Role,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="users",
    )
    teams = models.ManyToManyField(Team, related_name="members", blank=True)
    two_factor_enabled = models.BooleanField(default=False)
    two_factor_secret = models.CharField(max_length=32, blank=True)
    must_change_password = models.BooleanField(default=False)
    last_password_change = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["username"]), models.Index(fields=["email"])]

    def enable_two_factor(self) -> str:
        self.two_factor_secret = pyotp.random_base32()
        self.two_factor_enabled = True
        self.save(update_fields=["two_factor_secret", "two_factor_enabled"])
        return self.two_factor_secret

    def disable_two_factor(self):
        self.two_factor_enabled = False
        self.two_factor_secret = ""
        self.save(update_fields=["two_factor_secret", "two_factor_enabled"])

    def verify_otp(self, otp: str) -> bool:
        if not self.two_factor_secret:
            return False
        totp = pyotp.TOTP(self.two_factor_secret)
        return totp.verify(otp, valid_window=1)

    def requires_mfa(self) -> bool:
        return bool(
            self.two_factor_enabled or (self.role and self.role.require_mfa)
        )

    def touch_password_change(self):
        self.last_password_change = timezone.now()
        self.must_change_password = False
        self.save(update_fields=["last_password_change", "must_change_password"])
