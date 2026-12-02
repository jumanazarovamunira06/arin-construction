from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AccountAdmin(UserAdmin):
    list_display = ("username", "role", "is_active", "is_staff", "date_joined")
    list_filter = ("role", "is_active", "is_staff")
    fieldsets = UserAdmin.fieldsets + (("Rol", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Rol", {"fields": ("role",)}),)
