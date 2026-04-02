from rest_framework import serializers
from .models import Event, TicketTier, Ticket


class ScanTicketSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)
    event_id = serializers.UUIDField(required=False, allow_null=True)
    gate_id = serializers.CharField(required=False, allow_blank=True, max_length=50, default='')


class TicketTierSerializer(serializers.ModelSerializer):
    tickets_sold = serializers.SerializerMethodField()

    class Meta:
        model = TicketTier
        fields = ['id', 'name', 'price', 'allocation', 'features', 'tickets_sold']
        read_only_fields = ['id', 'tickets_sold']

    def get_tickets_sold(self, obj):
        return obj.tickets.count()


class EventSerializer(serializers.ModelSerializer):
    tiers = TicketTierSerializer(many=True, read_only=True)
    tickets_sold = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'description', 'start_datetime', 'end_datetime',
            'location', 'capacity', 'is_published', 'tiers', 'tickets_sold',
        ]
        read_only_fields = ['id', 'tickets_sold']

    def get_tickets_sold(self, obj):
        return obj.tickets.count()


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ['id', 'attendee_email', 'attendee_name', 'status', 'created_at', 'tier']
        read_only_fields = ['id', 'status', 'created_at']
