from django.urls import path
from .views import QRDecoderView

app_name = 'tools'

urlpatterns = [
    path('decode/', QRDecoderView.as_view(), name='decoder'),
]
