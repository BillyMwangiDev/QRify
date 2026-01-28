from django.urls import path
from .views import EventCreateView, EventDetailView, EventBulkUploadView, EventMPesaPayView

app_name = 'events'

urlpatterns = [
    path('create/', EventCreateView.as_view(), name='create'),
    path('<uuid:pk>/', EventDetailView.as_view(), name='detail'),
    path('<uuid:pk>/bulk-upload/', EventBulkUploadView.as_view(), name='bulk_upload'),
    path('<uuid:pk>/pay-mpesa/', EventMPesaPayView.as_view(), name='mpesa_pay'),
]
