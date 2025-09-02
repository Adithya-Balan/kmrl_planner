from django.urls import path, include
from . import views


urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('api/ranked/', views.ranked_induction_list, name='ranked_induction_list'),
    path('api/ingest/<str:source>/', views.ingest_csv, name='ingest_csv'),
    path('api/run_pipeline/', views.run_pipeline_view, name='run_pipeline'),
    path('api/dashboard/stats/', views.dashboard_stats, name='dashboard_stats'),
    
    # What-if Analysis endpoints
    path('api/whatif/create/', views.create_what_if_scenario, name='create_what_if_scenario'),
    path('api/whatif/analyze/', views.run_what_if_analysis, name='run_what_if_analysis'),
    path('api/whatif/sensitivity/', views.run_sensitivity_analysis, name='run_sensitivity_analysis'),
    path('api/whatif/templates/', views.get_scenario_templates, name='get_scenario_templates'),
    path('api/whatif/report/', views.export_scenario_report, name='export_scenario_report'),
    path('api/whatif/insights/', views.get_ai_insights, name='get_ai_insights'),
]
