from django.contrib import admin

from management.admin import ReadOnlyAdmin

from .models import ActivityEntry


@admin.register(ActivityEntry)
class ActivityEntryAdmin(ReadOnlyAdmin):
    list_display = ["created_at", "company", "site_name", "actor_name", "actor_role", "summary"]
    list_filter = ["actor_role"]
    search_fields = ["summary", "actor_name", "site_name", "company__name"]
