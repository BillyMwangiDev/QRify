from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.events.api import ScanTicketView, EventViewSet, MPesaCallbackView

router = DefaultRouter()
router.register('api/v1/events', EventViewSet, basename='event-api')

urlpatterns = [
    path('admin/', admin.site.urls),

    # API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

    # Scan & M-Pesa APIs
    path('api/v1/scan/', ScanTicketView.as_view(), name='scan-ticket'),
    path('api/mpesa/callback/', MPesaCallbackView.as_view(), name='mpesa-callback'),

    # UI Routes
    path('events/', include('apps.events.urls', namespace='events')),
    path('tools/', include('apps.tools.urls', namespace='tools')),
    path('accounts/', include('django.contrib.auth.urls')),
    path('', include('apps.core.urls')),
]

urlpatterns += router.urls
