from django.urls import path
from . import views, auth_views

urlpatterns = [
    path('', views.index, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('scan/', views.scanner, name='scanner'),
    path('api/public/qr/', views.public_qr_gen, name='public-qr'),
    path('signup/', auth_views.SignupView.as_view(), name='signup'),
]
