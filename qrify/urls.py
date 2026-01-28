from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    # API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    
    # UI Routes
    path('events/', include('apps.events.urls', namespace='events')),
    path('tools/', include('apps.tools.urls', namespace='tools')),
    path('accounts/', include('django.contrib.auth.urls')),
    path('', include('apps.core.urls')),
]
