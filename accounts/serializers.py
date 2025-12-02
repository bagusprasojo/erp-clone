from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Role, Team

User = get_user_model()


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "name", "description", "permissions", "require_mfa", "is_system"]


class TeamSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(source="manager.full_name", read_only=True)

    class Meta:
        model = Team
        fields = ["id", "name", "description", "manager", "manager_name"]


class UserSerializer(serializers.ModelSerializer):
    role_detail = RoleSerializer(source="role", read_only=True)
    team_ids = serializers.PrimaryKeyRelatedField(
        source="teams", many=True, queryset=Team.objects.all(), required=False
    )
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "full_name",
            "role",
            "role_detail",
            "team_ids",
            "is_active",
            "two_factor_enabled",
            "must_change_password",
            "last_login",
            "last_password_change",
            "password",
        ]
        read_only_fields = ["two_factor_enabled", "last_login", "last_password_change"]

    def create(self, validated_data):
        teams = validated_data.pop("teams", [])
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        if password:
            user.touch_password_change()
        if teams:
            user.teams.set(teams)
        return user

    def update(self, instance, validated_data):
        teams = validated_data.pop("teams", None)
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password"])
            instance.touch_password_change()
        if teams is not None:
            instance.teams.set(teams)
        return instance


class TwoFactorSerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6)
