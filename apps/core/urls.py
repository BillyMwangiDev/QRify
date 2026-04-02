from django.urls import path
from . import views, auth_views

urlpatterns = [
    path('', views.index, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('scan/', views.scanner, name='scanner'),
    path('api/public/qr/', views.public_qr_gen, name='public-qr'),
    path('signup/', auth_views.SignupView.as_view(), name='signup'),
    path('org/settings/', views.OrgProfileView.as_view(), name='org_settings'),
    path('org/webhooks/', views.WebhookListCreateView.as_view(), name='webhook_list'),
    path('org/webhooks/<uuid:pk>/delete/', views.WebhookDeleteView.as_view(), name='webhook_delete'),
    path('org/members/', views.OrgMemberListView.as_view(), name='org_members'),
    path('org/members/invite/', views.OrgMemberInviteView.as_view(), name='org_member_invite'),
    path('org/members/<uuid:pk>/remove/', views.OrgMemberRemoveView.as_view(), name='org_member_remove'),
    path('org/invite/<str:token>/accept/', views.OrgMemberAcceptView.as_view(), name='org_invite_accept'),
    path('billing/', views.BillingView.as_view(), name='billing'),
]
