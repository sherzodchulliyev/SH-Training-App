from django.urls import path
from . import views

app_name = 'athletes'

urlpatterns = [
    path('', views.profile_view, name='profile'),
    path('edit/', views.profile_edit_view, name='profile_edit'),
    path('change-goal/', views.change_goal_view, name='change_goal'),
    path('setup/', views.profile_setup_view, name='profile_setup'),
    path('setup/<int:step>/', views.profile_setup_view, name='profile_setup_step'),
]
