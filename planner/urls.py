from django.urls import path, include
from . import views


urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('api/ranked/', views.ranked_induction_list, name='ranked_induction_list'),
    path('api/ingest/<str:source>/', views.ingest_csv, name='ingest_csv'),
    path('api/run_pipeline/', views.run_pipeline_view, name='run_pipeline'),
]
