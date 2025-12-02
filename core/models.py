from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "deleted_at"])


class DocumentSequence(TimeStampedModel):
    """
    Store incremental document numbers (e.g. SO-202501-0001).
    """

    code = models.CharField(max_length=50, unique=True)
    prefix = models.CharField(max_length=50, blank=True)
    padding = models.PositiveIntegerField(default=4)
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["code"]

    def next_value(self, prefix: str | None = None) -> str:
        self.last_number += 1
        if prefix:
            self.prefix = prefix
        self.save(update_fields=["last_number", "prefix", "updated_at"])
        sequence = str(self.last_number).zfill(self.padding)
        return f"{self.prefix}{sequence}" if self.prefix else sequence


class AuditLog(TimeStampedModel):
    """
    Immutable append-only audit trail for every CRUD action.
    """

    ACTION_CHOICES = [
        ("create", "Create"),
        ("update", "Update"),
        ("delete", "Delete"),
        ("login", "Login"),
        ("logout", "Logout"),
        ("workflow", "Workflow"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    object_type = models.CharField(max_length=120)
    object_id = models.CharField(max_length=50, blank=True)
    diff_before = models.JSONField(default=dict, blank=True)
    diff_after = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    request_id = models.CharField(max_length=64, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["object_type", "object_id"]),
            models.Index(fields=["action"]),
        ]
        ordering = ["-created_at"]


class Notification(TimeStampedModel):
    CHANNEL_CHOICES = [
        ("in_app", "In App"),
        ("email", "Email"),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=255)
    body = models.TextField()
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="in_app")
    is_read = models.BooleanField(default=False)
    related_object = models.CharField(max_length=120, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]


class BackgroundJob(TimeStampedModel):
    """
    Track long running async jobs (imports, report generation).
    """

    JOB_TYPES = [
        ("import", "Import"),
        ("export", "Export"),
        ("report", "Report"),
        ("integration", "Integration"),
        ("backup", "Backup"),
    ]

    job_type = models.CharField(max_length=30, choices=JOB_TYPES)
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ("queued", "Queued"),
            ("running", "Running"),
            ("completed", "Completed"),
            ("failed", "Failed"),
        ],
        default="queued",
    )
    message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
