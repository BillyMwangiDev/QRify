from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.core.signing import BadSignature, SignatureExpired
from django.shortcuts import get_object_or_404
from django.http import HttpResponse

from .models import Ticket, CheckInLog
from .services import TicketSigner, generate_qr_image
from .serializers import ScanTicketSerializer

class ScanTicketView(APIView):
    permission_classes = [IsAuthenticated] # Only generic authenticated staff/organizers for now
    serializer_class = ScanTicketSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data['token']
            signer = TicketSigner()
            
            try:
                ticket_id = signer.unsign(token)
            except SignatureExpired:
                # Should we check if the ticket exists to log invalid attempt?
                # For now just return 403
                return Response({'error': 'Token expired'}, status=status.HTTP_403_FORBIDDEN)
            except BadSignature:
                return Response({'error': 'Invalid token signature'}, status=status.HTTP_403_FORBIDDEN)
            
            try:
                ticket = Ticket.objects.get(id=ticket_id)
            except Ticket.DoesNotExist:
                return Response({'error': 'Ticket not found'}, status=status.HTTP_404_NOT_FOUND)

            # Check status
            if ticket.status == 'ACTIVE':
                ticket.status = 'CHECKED_IN'
                ticket.save()
                
                CheckInLog.objects.create(
                    ticket=ticket,
                    scanned_by=request.user,
                    result='SUCCESS'
                )
                return Response({'status': 'valid', 'message': 'Check-in successful'}, status=status.HTTP_200_OK)
            
            elif ticket.status == 'CHECKED_IN':
                CheckInLog.objects.create(
                    ticket=ticket,
                    scanned_by=request.user,
                    result='DUPLICATE'
                )
                return Response({'status': 'duplicate', 'message': 'Already checked in'}, status=status.HTTP_409_CONFLICT)
            
            elif ticket.status == 'REVOKED':
                CheckInLog.objects.create(
                    ticket=ticket,
                    scanned_by=request.user,
                    result='INVALID'
                )
                return Response({'status': 'revoked', 'message': 'Ticket revoked'}, status=status.HTTP_403_FORBIDDEN)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit

class PublicQRGeneratorView(APIView):
    permission_classes = [AllowAny]
    
    @method_decorator(ratelimit(key='ip', rate='50/h', block=True))
    def get(self, request):
        data = request.query_params.get('data')
        if not data:
            return Response({'error': 'Missing data parameter'}, status=status.HTTP_400_BAD_REQUEST)
        
        qr_file = generate_qr_image(data)
        return HttpResponse(qr_file, content_type="image/png")
