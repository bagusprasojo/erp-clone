from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Role, Team, User


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "require_mfa", "is_system")
    search_fields = ("name",)
    list_filter = ("require_mfa", "is_system")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "manager")
    search_fields = ("name",)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "ERP Profile",
            {
                "fields": (
                    "full_name",
                    "role",
                    "teams",
                    "two_factor_enabled",
                    "two_factor_secret",
                    "must_change_password",
                    "last_password_change",
                )
            },
        ),
    )
    list_display = ("username", "email", "role", "two_factor_enabled", "is_active")
    list_filter = DjangoUserAdmin.list_filter + ("role", "two_factor_enabled")
