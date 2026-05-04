from django.urls import path

from . import views

app_name = 'programs'

urlpatterns = [
    path('', views.program_view, name='dashboard'),
    path('my-program/', views.my_program, name='my_program'),
    path('generate/', views.program_generate_view, name='generate'),
    path('<int:block_id>/', views.program_detail_view, name='detail'),
    path('workout/<int:workout_id>/', views.workout_detail_view, name='workout_detail'),
    path('archive/', views.block_archive_view, name='archive'),
    path('log-workout/', views.log_workout, name='log_workout'),
]
