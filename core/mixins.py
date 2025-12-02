from rest_framework import serializers

from .utils import log_audit


class AuditTrailMixin:
    """
    Attach audit logging to DRF viewsets.
    """

    def _serialize_instance(self, instance):
        try:
            return self.get_serializer(instance).data
        except Exception:
            return {}

    def log_create(self, instance):
        log_audit(
            self.request.user,
            "create",
            instance,
            after=self._serialize_instance(instance),
            request=self.request,
        )

    def log_update(self, instance, before):
        log_audit(
            self.request.user,
            "update",
            instance,
            before=before,
            after=self._serialize_instance(instance),
            request=self.request,
        )

    def log_delete(self, instance, before, metadata=None):
        log_audit(
            self.request.user,
            "delete",
            instance,
            before=before,
            metadata=metadata or {},
            request=self.request,
        )

    def get_create_save_kwargs(self):
        return {}

    def get_update_save_kwargs(self):
        return {}

    def perform_create(self, serializer: serializers.Serializer):
        instance = serializer.save(**self.get_create_save_kwargs())
        self.log_create(instance)
        return instance

    def perform_update(self, serializer: serializers.Serializer):
        before = self._serialize_instance(serializer.instance)
        instance = serializer.save(**self.get_update_save_kwargs())
        self.log_update(instance, before)
        return instance

    def perform_destroy(self, instance):
        before = self._serialize_instance(instance)
        pk = instance.pk
        instance.delete()
        self.log_delete(instance, before, metadata={"deleted_pk": pk})
