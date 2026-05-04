from django.urls import path

from . import views

app_name = 'adjustments'

urlpatterns = [
    path('', views.adjustments_overview, name='overview'),
    path('log-readiness/', views.log_readiness, name='log_readiness'),
]
