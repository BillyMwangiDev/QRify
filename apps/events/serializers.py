from rest_framework import serializers

class ScanTicketSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)
