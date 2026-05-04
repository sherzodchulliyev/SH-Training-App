from django.urls import path

from . import views

app_name = 'tracker'

urlpatterns = [
    path('', views.session_overview, name='overview'),
    path('log/<int:workout_id>/', views.log_workout, name='log_workout'),
    path('progress/', views.progress, name='progress'),
    path('session/<int:session_id>/', views.session_detail, name='session_detail'),
]
