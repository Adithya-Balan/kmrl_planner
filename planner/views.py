# planner/views.py

from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from django.utils import timezone
from django.shortcuts import render
from datetime import datetime, timedelta
from planner.models import (
    RawIngest, Trainset, JobCard, FitnessCertificate, 
    BrandingContract, MileageRecord, CleaningSlot, StablingPosition
)
from planner.services.pipeline import run_full_pipeline
import pandas as pd
import io

def dashboard(request):
    """Main dashboard view"""
    return render(request, 'dashboard.html')

@api_view(['GET'])
def ranked_induction_list(request):
    """
    GET /api/ranked/ - Returns the latest pipeline run results
    """
    from planner.models import PipelineRun
    latest_run = PipelineRun.objects.order_by('-run_at').first()
    if not latest_run:
        return Response({"error": "No pipeline runs found. Run /api/run_pipeline/ first."}, status=404)
    
    return Response({
        "run_at": latest_run.run_at,
        "parameters": latest_run.parameters,
        "result": latest_run.result
    })

@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def ingest_csv(request, source):
    """
    POST /api/ingest/<source>/ with file field 'file'
    source: maximo, fitness, branding, mileage, cleaning, stabling
    """
    f = request.FILES.get('file')
    if not f:
        return Response({"error": "file missing"}, status=400)
    
    # Validate source
    valid_sources = ['maximo', 'fitness', 'branding', 'mileage', 'cleaning', 'stabling']
    if source not in valid_sources:
        return Response({"error": f"Invalid source. Must be one of: {valid_sources}"}, status=400)
    
    try:
        content = f.read().decode('utf-8')
        RawIngest.objects.create(source=source, filename=f.name, content=content)
        
        # Parse CSV and update models
        df = pd.read_csv(io.StringIO(content))
        
        if source == 'maximo':
            process_maximo_data(df)
        elif source == 'fitness':
            process_fitness_data(df)
        elif source == 'branding':
            process_branding_data(df)
        elif source == 'mileage':
            process_mileage_data(df)
        elif source == 'cleaning':
            process_cleaning_data(df)
        elif source == 'stabling':
            process_stabling_data(df)
        
        return Response({
            "status": "ok", 
            "source": source, 
            "rows_processed": len(df),
            "filename": f.name
        })
        
    except Exception as e:
        return Response({"error": f"Processing failed: {str(e)}"}, status=400)

def process_maximo_data(df):
    """Process Maximo job card data"""
    required_cols = ['train_id', 'job_open']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        JobCard.objects.create(
            train=train,
            job_id=row.get('job_id', f"JOB_{row['train_id']}_{timezone.now().strftime('%Y%m%d')}"),
            open=bool(int(row['job_open'])),
            priority=row.get('priority', 'MEDIUM'),
            description=row.get('description', '')
        )

def process_fitness_data(df):
    """Process fitness certificate data"""
    required_cols = ['train_id', 'department', 'valid_from', 'valid_until']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        FitnessCertificate.objects.create(
            train=train,
            department=row['department'].upper(),
            valid_from=datetime.fromisoformat(row['valid_from']),
            valid_until=datetime.fromisoformat(row['valid_until']),
            certificate_id=row.get('certificate_id', f"CERT_{row['train_id']}_{row['department']}"),
            issued_by=row.get('issued_by', 'System')
        )

def process_branding_data(df):
    """Process branding contract data"""
    required_cols = ['train_id', 'required_hours', 'achieved_hours']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        BrandingContract.objects.create(
            train=train,
            contract_id=row.get('contract_id', f"BRAND_{row['train_id']}"),
            advertiser=row.get('advertiser', 'Unknown'),
            required_hours=int(row['required_hours']),
            achieved_hours=int(row['achieved_hours']),
            start_date=datetime.now().date(),
            end_date=datetime.now().date() + timedelta(days=30),
            priority=row.get('priority', 1)
        )

def process_mileage_data(df):
    """Process daily mileage data"""
    required_cols = ['train_id', 'date', 'km']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        MileageRecord.objects.update_or_create(
            train=train,
            date=datetime.fromisoformat(row['date']).date(),
            defaults={
                'km': float(row['km']),
                'service_hours': float(row.get('service_hours', 0))
            }
        )

def process_cleaning_data(df):
    """Process cleaning slot availability"""
    required_cols = ['train_id', 'date', 'available']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        CleaningSlot.objects.create(
            train=train,
            date=datetime.fromisoformat(row['date']).date(),
            slot_time=datetime.now().time(),
            available=bool(int(row['available'])),
            cleaning_type=row.get('cleaning_type', 'BASIC'),
            bay_number=row.get('bay_number', 1)
        )

def process_stabling_data(df):
    """Process stabling position data"""
    required_cols = ['train_id', 'bay_number', 'distance_m']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        StablingPosition.objects.update_or_create(
            train=train,
            defaults={
                'bay_number': int(row['bay_number']),
                'distance_m': float(row['distance_m']),
                'notes': row.get('notes', '')
            }
        )

@api_view(['POST'])
def run_pipeline_view(request):
    """
    POST /api/run_pipeline/
    Body: {"num_to_select": 8}
    """
    num_to_select = int(request.data.get('num_to_select', 8))
    
    try:
        report = run_full_pipeline(num_to_select=num_to_select)
        return Response(report)
    except Exception as e:
        return Response({"error": f"Pipeline failed: {str(e)}"}, status=500)

@api_view(['GET'])
def dashboard_stats(request):
    """
    GET /api/dashboard/stats/ - Returns real-time dashboard statistics
    """
    try:
        now = timezone.now()
        
        # Get all trains
        total_trains = Trainset.objects.count()
        
        # Calculate service ready and maintenance counts
        service_ready = 0
        maintenance_trains = 0
        
        for train in Trainset.objects.all():
            has_open_jobs = train.jobcards.filter(open=True).exists()
            has_valid_fitness = train.fitness.filter(
                valid_from__lte=now,
                valid_until__gte=now
            ).exists()
            
            if has_open_jobs:
                maintenance_trains += 1
            elif has_valid_fitness:
                service_ready += 1
        
        # Additional statistics
        stats = {
            "total_trainsets": total_trains,
            "service_ready": service_ready,
            "maintenance": maintenance_trains,
            "unknown_status": total_trains - service_ready - maintenance_trains,
            "job_cards_total": JobCard.objects.count(),
            "job_cards_open": JobCard.objects.filter(open=True).count(),
            "fitness_certificates": FitnessCertificate.objects.count(),
            "branding_contracts": BrandingContract.objects.count(),
            "mileage_records": MileageRecord.objects.count(),
            "cleaning_slots": CleaningSlot.objects.count(),
            "cleaning_available": CleaningSlot.objects.filter(available=True).count(),
            "stabling_positions": StablingPosition.objects.count(),
            "last_updated": now.isoformat()
        }
        
        return Response(stats)
    except Exception as e:
        return Response({"error": f"Failed to get dashboard stats: {str(e)}"}, status=500)

# ==================== AI WHAT-IF ANALYSIS & SIMULATION ENDPOINTS ====================

def get_simulator():
    """Get or create the global simulator instance"""
    # Import the AI simulator
    import sys
    import os
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if parent_dir not in sys.path:
        sys.path.append(parent_dir)
    
    from ai_what_if_simulator import get_simulator
    return get_simulator()

@api_view(['POST'])
def create_what_if_scenario(request):
    """
    POST /api/whatif/create/
    Body: {
        "name": "emergency_maintenance",
        "parameters": {"num_trains": 8},
        "modifications": {
            "complete_maintenance": ["TR001", "ML002"],
            "add_maintenance": {
                "TR003": {"priority": "HIGH", "description": "Emergency repair"}
            }
        }
    }
    """
    try:
        simulator = get_simulator()
        
        # Extract scenario data from request
        scenario_data = {
            'name': request.data.get('name'),
            'parameters': request.data.get('parameters', {}),
            'modifications': request.data.get('modifications', {})
        }
        
        if not scenario_data['name']:
            return Response({"error": "Scenario name is required"}, status=400)
        
        # Set default parameters if not provided
        if 'num_trains' not in scenario_data['parameters']:
            scenario_data['parameters']['num_trains'] = 8
        
        scenario_id = simulator.create_scenario(scenario_data)
        
        return Response({
            "success": True,
            "scenario_id": scenario_id,
            "scenario_name": scenario_data['name'],
            "parameters": scenario_data['parameters'],
            "modifications": scenario_data['modifications'],
            "message": f"Scenario '{scenario_data['name']}' created successfully"
        })
        
    except Exception as e:
        return Response({"error": f"Failed to create scenario: {str(e)}"}, status=500)

@api_view(['POST'])
def run_what_if_analysis(request):
    """
    POST /api/whatif/analyze/
    Body: {
        "scenario_id": "uuid-string"
    }
    """
    try:
        simulator = get_simulator()
        
        scenario_id = request.data.get('scenario_id')
        
        if not scenario_id:
            return Response({"error": "scenario_id is required"}, status=400)
        
        results = simulator.run_analysis(scenario_id)
        
        return Response({
            "success": True,
            "analysis": results
        })
        
    except Exception as e:
        return Response({"error": f"Analysis failed: {str(e)}"}, status=500)

@api_view(['POST'])
def run_sensitivity_analysis(request):
    """
    POST /api/whatif/sensitivity/
    Body: {
        "scenario_id": "uuid-string",
        "parameters": ["num_trains", "risk_threshold"]
    }
    """
    try:
        simulator = get_simulator()
        
        scenario_id = request.data.get('scenario_id')
        parameters = request.data.get('parameters', ['num_trains', 'risk_threshold'])
        
        if not scenario_id:
            return Response({"error": "scenario_id is required"}, status=400)
        
        sensitivity_results = simulator.run_sensitivity_analysis(scenario_id, parameters)
        
        return Response({
            "success": True,
            "sensitivity_analysis": sensitivity_results
        })
        
    except Exception as e:
        return Response({"error": f"Sensitivity analysis failed: {str(e)}"}, status=500)

@api_view(['GET'])
def get_scenario_templates(request):
    """
    GET /api/whatif/templates/
    Returns predefined scenario templates
    """
    try:
        simulator = get_simulator()
        templates = simulator.get_scenario_templates()
        
        return Response({
            "success": True,
            "templates": templates
        })
        
    except Exception as e:
        return Response({"error": f"Failed to get templates: {str(e)}"}, status=500)

@api_view(['POST'])
def export_scenario_report(request):
    """
    POST /api/whatif/report/
    Body: {
        "scenario_id": "uuid-string"
    }
    """
    try:
        simulator = get_simulator()
        
        scenario_id = request.data.get('scenario_id')
        
        if not scenario_id:
            return Response({"error": "scenario_id is required"}, status=400)
        
        report = simulator.export_scenario_report(scenario_id)
        
        return Response({
            "success": True,
            "report": report
        })
        
    except Exception as e:
        return Response({"error": f"Report generation failed: {str(e)}"}, status=500)

@api_view(['GET'])
def get_ai_insights(request):
    """
    GET /api/whatif/insights/
    Returns AI-powered insights about current system state
    """
    try:
        simulator = get_simulator()
        
        # Capture current baseline
        baseline = simulator.capture_baseline()
        
        # Generate insights about current state
        insights = {
            "fleet_status": {
                "total_trains": len(baseline['trainsets']),
                "maintenance_jobs": len([j for j in baseline['job_cards'] if j['open']]),
                "active_contracts": len(baseline['branding']),
                "cleaning_availability": len([s for s in baseline['cleaning'] if s['available']])
            },
            "ai_recommendations": [
                {
                    "type": "optimization",
                    "priority": "medium",
                    "title": "Fleet Utilization Analysis",
                    "description": "Current fleet utilization could be optimized for better efficiency",
                    "action": "Run peak hour optimization scenario"
                },
                {
                    "type": "maintenance",
                    "priority": "high",
                    "title": "Preventive Maintenance Planning",
                    "description": "Schedule preventive maintenance to avoid emergency repairs",
                    "action": "Plan maintenance windows during low-demand periods"
                }
            ],
            "risk_indicators": [
                {
                    "category": "maintenance",
                    "level": "medium",
                    "description": "Multiple trains approaching maintenance intervals",
                    "impact": "Potential service disruption if not managed proactively"
                }
            ]
        }
        
        return Response({
            "success": True,
            "insights": insights,
            "timestamp": timezone.now().isoformat()
        })
        
    except Exception as e:
        return Response({"error": f"Failed to generate insights: {str(e)}"}, status=500)
