#!/usr/bin/env python3
"""
KMRL Train Induction Planning - Live Demo Script
Demonstrates the complete AI-driven system functionality
"""

import os
import sys
import django
import pandas as pd
from datetime import datetime, timedelta

# Setup Django environment
sys.path.append('/home/adithya-balan/SIH/kmrl_planner')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kmrl_planner.settings')
django.setup()

from planner.models import *
from planner.services.pipeline import run_full_pipeline
from planner.ml.model import train_enhanced_model

def clear_data():
    """Clear existing data for fresh demo"""
    print("🗑️  Clearing existing data...")
    PipelineRun.objects.all().delete()
    RawIngest.objects.all().delete()
    StablingPosition.objects.all().delete()
    CleaningSlot.objects.all().delete()
    MileageRecord.objects.all().delete()
    BrandingContract.objects.all().delete()
    FitnessCertificate.objects.all().delete()
    JobCard.objects.all().delete()
    Trainset.objects.all().delete()
    print("✅ Data cleared successfully")

def load_sample_data():
    """Load sample data from CSV files"""
    print("\n📁 Loading sample data...")
    
    # Load sample CSV files and populate database
    sample_files = [
        ('sample_data/maximo.csv', load_maximo_data),
        ('sample_data/fitness.csv', load_fitness_data),
        ('sample_data/branding.csv', load_branding_data),
        ('sample_data/mileage.csv', load_mileage_data),
        ('sample_data/cleaning.csv', load_cleaning_data),
        ('sample_data/stabling.csv', load_stabling_data)
    ]
    
    for file_path, loader_func in sample_files:
        if os.path.exists(file_path):
            df = pd.read_csv(file_path)
            loader_func(df)
            print(f"✅ Loaded {len(df)} records from {file_path}")
        else:
            print(f"❌ File not found: {file_path}")

def load_maximo_data(df):
    """Load Maximo job card data"""
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        JobCard.objects.create(
            train=train,
            job_id=row.get('job_id', f"JOB_{row['train_id']}"),
            open=bool(int(row['job_open'])),
            priority=row.get('priority', 'MEDIUM'),
            description=row.get('description', '')
        )

def load_fitness_data(df):
    """Load fitness certificate data"""
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        FitnessCertificate.objects.create(
            train=train,
            department=row['department'].upper(),
            valid_from=datetime.fromisoformat(row['valid_from']),
            valid_until=datetime.fromisoformat(row['valid_until']),
            certificate_id=row.get('certificate_id', f"CERT_{row['train_id']}"),
            issued_by=row.get('issued_by', 'System')
        )

def load_branding_data(df):
    """Load branding contract data"""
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

def load_mileage_data(df):
    """Load mileage record data"""
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        MileageRecord.objects.create(
            train=train,
            date=datetime.fromisoformat(row['date']).date(),
            km=float(row['km']),
            service_hours=float(row.get('service_hours', 0))
        )

def load_cleaning_data(df):
    """Load cleaning slot data"""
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

def load_stabling_data(df):
    """Load stabling position data"""
    for _, row in df.iterrows():
        train, _ = Trainset.objects.get_or_create(train_id=row['train_id'])
        StablingPosition.objects.create(
            train=train,
            bay_number=int(row['bay_number']),
            distance_m=float(row['distance_m']),
            notes=row.get('notes', '')
        )

def display_statistics():
    """Display loaded data statistics"""
    print("\n📊 Data Statistics:")
    print(f"   🚊 Trainsets: {Trainset.objects.count()}")
    print(f"   🔧 Job Cards: {JobCard.objects.count()} (Open: {JobCard.objects.filter(open=True).count()})")
    print(f"   ✅ Fitness Certificates: {FitnessCertificate.objects.count()}")
    print(f"   🎨 Branding Contracts: {BrandingContract.objects.count()}")
    print(f"   📈 Mileage Records: {MileageRecord.objects.count()}")
    print(f"   🧽 Cleaning Slots: {CleaningSlot.objects.count()}")
    print(f"   🏢 Stabling Positions: {StablingPosition.objects.count()}")

def train_ai_model():
    """Train the AI model"""
    print("\n🤖 Training AI model...")
    model, scaler = train_enhanced_model()
    print("✅ AI model trained successfully")
    return model, scaler

def run_ai_analysis():
    """Run the complete AI pipeline"""
    print("\n🚀 Running AI-driven train induction analysis...")
    
    result = run_full_pipeline(num_to_select=8)
    
    if 'error' in result:
        print(f"❌ Analysis failed: {result['error']}")
        return None
    
    print("✅ AI analysis completed successfully!")
    return result

def display_results(result):
    """Display analysis results"""
    print("\n📊 ANALYSIS RESULTS")
    print("=" * 60)
    
    # Summary statistics
    print(f"📈 Total Trains: {result['num_trains_total']}")
    print(f"🎯 Eligible Candidates: {result['num_candidates']}")
    print(f"✅ Selected for Service: {result['num_selected']}")
    print(f"⚠️  Conflicts Found: {len(result.get('conflicts', []))}")
    
    # Conflicts
    if result.get('conflicts'):
        print(f"\n⚠️  CONFLICTS DETECTED:")
        for conflict in result['conflicts'][:5]:  # Show first 5
            print(f"   • Train {conflict['train_id']}: {conflict['msg']}")
    
    # Selected trains
    selected = [t for t in result['ranked'] if t.get('selected', False)]
    print(f"\n🏆 SELECTED TRAINS FOR REVENUE SERVICE:")
    for i, train in enumerate(selected):
        risk_pct = train['risk_prob'] * 100 if 'risk_prob' in train else 0
        print(f"   {i+1:2d}. Train {train['train_id']} - Score: {train['base_score']:6.1f} - Risk: {risk_pct:4.1f}%")
    
    # AI insights
    if 'ai_insights' in result:
        ai = result['ai_insights']
        print(f"\n🧠 AI INSIGHTS:")
        print(f"   • Average Risk Score: {ai['avg_risk_score']*100:.1f}%")
        print(f"   • High Risk Trains: {ai['high_risk_trains']}")
        print(f"   • Model Confidence: {ai['model_confidence']}")
    
    print(f"\n🔄 Analysis completed at: {result['timestamp']}")

def main():
    """Main demonstration function"""
    print("🚊 KMRL AI-DRIVEN TRAIN INDUCTION PLANNING SYSTEM")
    print("=" * 80)
    print("🎯 Smart India Hackathon 2024 - Live Demonstration")
    print("🏢 Kochi Metro Rail Limited (KMRL)")
    print("=" * 80)
    
    try:
        # Step 1: Clear and load data
        clear_data()
        load_sample_data()
        display_statistics()
        
        # Step 2: Train AI model
        train_ai_model()
        
        # Step 3: Run AI analysis
        result = run_ai_analysis()
        
        if result:
            # Step 4: Display results
            display_results(result)
            
            print("\n" + "=" * 80)
            print("🎉 DEMONSTRATION COMPLETED SUCCESSFULLY!")
            print("✨ The KMRL AI system is working perfectly!")
            print("\n🌐 Access the web dashboard: http://localhost:8080/")
            print("🔧 Access Django admin: http://localhost:8080/admin/")
            print("📝 Username: admin | Password: admin123")
            print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ Demo failed with error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
