#!/usr/bin/env python3
"""
KMRL Train Induction Planner - Sample Data Generator
Generates realistic sample data for hackathon demonstration
"""

import os
import sys
import django
from django.conf import settings

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kmrl_planner.settings')
django.setup()

from planner.models import *
from django.utils import timezone
from datetime import datetime, timedelta
import random

def clear_existing_data():
    """Clear all existing data"""
    print("🧹 Clearing existing data...")
    for model in [JobCard, FitnessCertificate, BrandingContract, MileageRecord, CleaningSlot, StablingPosition, Trainset, PipelineRun]:
        count = model.objects.count()
        model.objects.all().delete()
        print(f"   Cleared {count} {model.__name__} records")

def generate_sample_data():
    """Generate comprehensive sample data for demonstration"""
    print("🚄 Generating KMRL sample data...")
    
    # Create 25 realistic train sets
    trains = []
    train_prefixes = ['KM', 'ML', 'TR']
    
    for i in range(1, 26):
        prefix = random.choice(train_prefixes)
        train_id = f"{prefix}{i:03d}"
        train = Trainset.objects.create(
            train_id=train_id,
            model_type=random.choice(['Standard', 'Premium', 'Express']),
            commissioned_date=datetime.now().date() - timedelta(days=random.randint(30, 1095))
        )
        trains.append(train)
    
    print(f"   ✓ Created {len(trains)} trainsets")
    
    # 1. Job Cards (Maximo) - Some critical maintenance issues
    job_priorities = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
    maintenance_types = [
        'Brake System Check', 'Door Mechanism Repair', 'AC Unit Service',
        'Wheel Inspection', 'Electrical System Test', 'Safety Equipment Check',
        'Pantograph Maintenance', 'Signal System Repair', 'Traction Motor Service'
    ]
    
    for i, train in enumerate(trains):
        # 20% have open critical jobs, 15% have open medium jobs
        if i < 5:  # Critical maintenance
            JobCard.objects.create(
                train=train,
                job_id=f"JOB-{train.train_id}-{random.randint(1000, 9999)}",
                open=True,
                priority='CRITICAL',
                description=f"CRITICAL: {random.choice(maintenance_types)} - Immediate attention required"
            )
        elif i < 9:  # Medium priority open jobs
            JobCard.objects.create(
                train=train,
                job_id=f"JOB-{train.train_id}-{random.randint(1000, 9999)}",
                open=True,
                priority='MEDIUM',
                description=f"PENDING: {random.choice(maintenance_types)}"
            )
        else:  # Closed/completed jobs
            JobCard.objects.create(
                train=train,
                job_id=f"JOB-{train.train_id}-{random.randint(1000, 9999)}",
                open=False,
                priority=random.choice(job_priorities),
                description=f"COMPLETED: {random.choice(maintenance_types)}"
            )
    
    # 2. Fitness Certificates - Most trains have valid certificates
    departments = ['ROLLING_STOCK', 'SIGNALLING', 'TELECOM']
    for i, train in enumerate(trains):
        if i < 22:  # 22 out of 25 have valid fitness
            for dept in departments:
                FitnessCertificate.objects.create(
                    train=train,
                    department=dept,
                    valid_from=timezone.now() - timedelta(days=random.randint(1, 60)),
                    valid_until=timezone.now() + timedelta(days=random.randint(30, 90)),
                    certificate_id=f"CERT-{train.train_id}-{dept}-{random.randint(100, 999)}",
                    issued_by=f"{dept} Safety Team"
                )
        # 3 trains missing certificates (expired or not issued)
    
    # 3. Branding Contracts - Revenue generation requirements
    advertisers = [
        'Coca-Cola Kerala', 'State Bank of India', 'Bharti Airtel', 'Reliance Jio',
        'Amazon India', 'Flipkart', 'Kerala Tourism', 'Federal Bank',
        'Mahindra Group', 'Tata Motors', 'Indian Oil', 'BSNL Kerala'
    ]
    
    for i, train in enumerate(trains):
        required_hours = random.randint(20, 100)
        achieved_hours = random.randint(0, required_hours + 20)
        
        BrandingContract.objects.create(
            train=train,
            contract_id=f"BRAND-{train.train_id}-{random.randint(1000, 9999)}",
            advertiser=random.choice(advertisers),
            required_hours=required_hours,
            achieved_hours=achieved_hours,
            start_date=timezone.now().date() - timedelta(days=random.randint(1, 30)),
            end_date=timezone.now().date() + timedelta(days=random.randint(30, 90)),
            priority=random.randint(1, 5)
        )
    
    # 4. Mileage Records - Realistic daily mileage for wear balancing
    for train in trains:
        # Create mileage records for last 30 days
        for day_offset in range(30):
            date = timezone.now().date() - timedelta(days=day_offset)
            daily_km = random.uniform(80, 250)  # Realistic range for metro trains
            service_hours = daily_km / random.uniform(15, 25)  # Speed variation
            
            MileageRecord.objects.create(
                train=train,
                date=date,
                km=round(daily_km, 1),
                service_hours=round(service_hours, 1)
            )
    
    # 5. Cleaning Slots - Bay availability
    cleaning_types = ['BASIC', 'DEEP', 'DETAILING']
    for i, train in enumerate(trains):
        # 70% have cleaning available
        available = i < 18
        
        CleaningSlot.objects.create(
            train=train,
            date=timezone.now().date(),
            slot_time=datetime.now().time(),
            available=available,
            cleaning_type=random.choice(cleaning_types),
            bay_number=random.randint(1, 12)
        )
    
    # 6. Stabling Positions - Physical positions affecting movement efficiency
    for i, train in enumerate(trains):
        # Realistic depot layout - some positions are closer to exit
        bay_number = i + 1
        # Distance varies based on bay position (closer bays = shorter distance)
        if bay_number <= 8:
            distance = random.uniform(50, 120)  # Close positions
        elif bay_number <= 16:
            distance = random.uniform(120, 180)  # Medium positions  
        else:
            distance = random.uniform(180, 250)  # Far positions
        
        StablingPosition.objects.create(
            train=train,
            bay_number=bay_number,
            distance_m=round(distance, 1),
            notes=f"Bay {bay_number} - {'Priority' if bay_number <= 8 else 'Standard'} position"
        )
    
    print("   ✓ Generated comprehensive data for all 6 sources")
    
    # Summary
    print(f"\n📊 Data Summary:")
    print(f"   🚄 Trainsets: {Trainset.objects.count()}")
    print(f"   🔧 Job Cards: {JobCard.objects.count()} ({JobCard.objects.filter(open=True).count()} open)")
    print(f"   📋 Fitness Certificates: {FitnessCertificate.objects.count()}")
    print(f"   💰 Branding Contracts: {BrandingContract.objects.count()}")
    print(f"   📏 Mileage Records: {MileageRecord.objects.count()}")
    print(f"   🧽 Cleaning Slots: {CleaningSlot.objects.count()} ({CleaningSlot.objects.filter(available=True).count()} available)")
    print(f"   🏢 Stabling Positions: {StablingPosition.objects.count()}")

def run_sample_analysis():
    """Run AI analysis on sample data"""
    print("\n🤖 Running AI Analysis Pipeline...")
    from planner.services.pipeline import run_full_pipeline
    
    result = run_full_pipeline(num_to_select=8)
    
    print(f"\n🎯 AI Analysis Results:")
    print(f"   📊 Total Trainsets: {result['num_trains_total']}")
    print(f"   ✅ Eligible Candidates: {result['num_candidates']}")
    print(f"   🌟 AI Selected: {result['num_selected']}")
    print(f"   ⚠️  Conflicts: {len(result['conflicts'])}")
    
    if result['conflicts']:
        print(f"\n🚨 Critical Issues:")
        for conflict in result['conflicts'][:5]:  # Show first 5
            print(f"   - {conflict['train_id']}: {conflict['msg']}")
    
    # Show top selected trains
    selected_trains = [r for r in result['ranked'] if r.get('selected')]
    if selected_trains:
        print(f"\n🏆 Top Selected Trains:")
        for i, train in enumerate(selected_trains[:5]):
            print(f"   {i+1}. {train['train_id']} - Score: {train.get('base_score', 0):.1f}, Risk: {train.get('risk_prob', 0)*100:.1f}%")

if __name__ == "__main__":
    print("🚀 KMRL AI Train Induction Planner - Demo Data Generator")
    print("=" * 70)
    
    clear_existing_data()
    generate_sample_data()
    run_sample_analysis()
    
    print("\n" + "=" * 70)
    print("✅ DEMO DATA READY!")
    print("🎉 Start the Django server and visit http://localhost:8000")
    print("🚄 Upload CSV files or use the generated data for demonstration")
