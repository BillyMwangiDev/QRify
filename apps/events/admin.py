from django.contrib import admin
from .models import Event, TicketTier, Ticket, CheckInLog


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'organizer', 'start_datetime', 'location', 'capacity', 'is_published')
    list_filter = ('is_published', 'organizer')
    search_fields = ('title', 'location')
    date_hierarchy = 'start_datetime'


@admin.register(TicketTier)
class TicketTierAdmin(admin.ModelAdmin):
    list_display = ('name', 'event', 'price', 'allocation')
    list_filter = ('event',)
    search_fields = ('name', 'event__title')


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('attendee_email', 'attendee_name', 'event', 'tier', 'status', 'created_at')
    list_filter = ('status', 'event')
    search_fields = ('attendee_email', 'attendee_name')
    date_hierarchy = 'created_at'
    readonly_fields = ('unique_token', 'qr_code_image')


@admin.register(CheckInLog)
class CheckInLogAdmin(admin.ModelAdmin):
    list_display = ('ticket', 'scanned_by', 'result', 'timestamp', 'gate_id')
    list_filter = ('result',)
    date_hierarchy = 'timestamp'
