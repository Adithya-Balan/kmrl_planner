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
