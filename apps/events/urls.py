from django.urls import path
from .views import (
    EventCreateView,
    EventUpdateView,
    EventDetailView,
    EventBulkUploadView,
    EventMPesaPayView,
    TierCreateView,
    TierDeleteView,
    PublicEventListView,
    TicketPurchaseView,
    TicketVerifyView,
    TicketQRDownloadView,
    MyTicketsView,
    AttendeeExportView,
    EventCheckInDashboardView,
    EventCheckInStatsView,
    BulkUploadStatusView,
    TicketRevokeView,
)

app_name = 'events'

urlpatterns = [
    path('', PublicEventListView.as_view(), name='list'),
    path('create/', EventCreateView.as_view(), name='create'),
    path('my-tickets/', MyTicketsView.as_view(), name='my_tickets'),
    path('tickets/<str:token>/verify/', TicketVerifyView.as_view(), name='ticket_verify'),
    path('tickets/<str:token>/qr.png', TicketQRDownloadView.as_view(), name='ticket_qr_download'),
    path('<uuid:pk>/', EventDetailView.as_view(), name='detail'),
    path('<uuid:pk>/edit/', EventUpdateView.as_view(), name='edit'),
    path('<uuid:pk>/bulk-upload/', EventBulkUploadView.as_view(), name='bulk_upload'),
    path('<uuid:pk>/bulk-upload/status/', BulkUploadStatusView.as_view(), name='bulk_status'),
    path('<uuid:pk>/pay-mpesa/', EventMPesaPayView.as_view(), name='mpesa_pay'),
    path('<uuid:pk>/tiers/add/', TierCreateView.as_view(), name='tier_add'),
    path('<uuid:pk>/tiers/<uuid:tier_pk>/delete/', TierDeleteView.as_view(), name='tier_delete'),
    path('<uuid:pk>/buy/', TicketPurchaseView.as_view(), name='buy'),
    path('<uuid:pk>/export/attendees/', AttendeeExportView.as_view(), name='export_attendees'),
    path('<uuid:pk>/checkin/', EventCheckInDashboardView.as_view(), name='checkin_dashboard'),
    path('<uuid:pk>/checkin/stats/', EventCheckInStatsView.as_view(), name='checkin_stats'),
    path('<uuid:pk>/tickets/<uuid:ticket_pk>/revoke/', TicketRevokeView.as_view(), name='ticket_revoke'),
]
