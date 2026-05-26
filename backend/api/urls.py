from django.urls import path
from . import views

urlpatterns = [
    path('auth/login/', views.login_view),
    path('auth/logout/', views.logout_view),
    path('auth/me/', views.me_view),
    path('uploads/', views.UploadView.as_view()),
    path('uploads/list/', views.DataSourceListView.as_view()),
    path('uploads/<int:pk>/', views.DataSourceDetailView.as_view()),
    path('records/', views.EmissionRecordListView.as_view()),
    path('records/bulk_approve/', views.bulk_approve),
    path('records/<int:pk>/', views.EmissionRecordDetailView.as_view()),
    path('records/<int:pk>/approve/', views.approve_record),
    path('records/<int:pk>/flag/', views.flag_record),
    path('records/<int:pk>/lock/', views.lock_record),
    path('dashboard/', views.dashboard_summary),
    path('audit/', views.AuditEventListView.as_view()),
]
