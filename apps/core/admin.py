from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Organization


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_organizer', 'is_staff')
    list_filter = ('is_organizer', 'is_attendee', 'is_staff', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('QRify Roles', {'fields': ('is_organizer', 'is_attendee')}),
    )


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'primary_color')
    search_fields = ('name', 'owner__username')
    readonly_fields = ('api_key',)
