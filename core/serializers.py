from rest_framework import serializers

from .models import BackgroundJob, Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "title",
            "body",
            "channel",
            "is_read",
            "related_object",
            "metadata",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class BackgroundJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = BackgroundJob
        fields = [
            "id",
            "job_type",
            "payload",
            "status",
            "message",
            "started_at",
            "finished_at",
            "created_at",
        ]
