from django.contrib import admin
from .models import AssistantMessage


@admin.register(AssistantMessage)
class AssistantMessageAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'input_mode', 'created_at')
    list_filter = ('role', 'input_mode')
