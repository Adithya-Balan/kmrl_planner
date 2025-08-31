#!/usr/bin/env python3
"""
KMRL Planner - Database Reset Utility
Safely deletes all data from all models
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kmrl_planner.settings')
django.setup()

from planner.models import (
    Trainset, JobCard, FitnessCertificate, BrandingContract,
    MileageRecord, CleaningSlot, StablingPosition, RawIngest, PipelineRun
)

def show_current_data():
    """Show current database statistics"""
    print("📊 CURRENT DATABASE STATISTICS:")
    stats = {
        'Trainsets': Trainset.objects.count(),
        'Job Cards': JobCard.objects.count(),
        'Fitness Certificates': FitnessCertificate.objects.count(),
        'Branding Contracts': BrandingContract.objects.count(),
        'Mileage Records': MileageRecord.objects.count(),
        'Cleaning Slots': CleaningSlot.objects.count(),
        'Stabling Positions': StablingPosition.objects.count(),
        'Raw Ingests': RawIngest.objects.count(),
        'Pipeline Runs': PipelineRun.objects.count(),
    }
    
    total_records = sum(stats.values())
    
    for model, count in stats.items():
        print(f"   {model}: {count}")
    
    print(f"\n   TOTAL RECORDS: {total_records}")
    return total_records, stats

def delete_all_data():
    """Delete all data from all models in the correct order to avoid foreign key conflicts"""
    print("\n🗑️  DELETING ALL DATA...")
    
    deleted_counts = {}
    
    # Delete in reverse dependency order to avoid foreign key conflicts
    models_to_clear = [
        ('Job Cards', JobCard),
        ('Fitness Certificates', FitnessCertificate),
        ('Branding Contracts', BrandingContract),
        ('Mileage Records', MileageRecord),
        ('Cleaning Slots', CleaningSlot),
        ('Stabling Positions', StablingPosition),
        ('Trainsets', Trainset),
        ('Raw Ingests', RawIngest),
        ('Pipeline Runs', PipelineRun),
    ]
    
    for model_name, model_class in models_to_clear:
        count_before = model_class.objects.count()
        if count_before > 0:
            result = model_class.objects.all().delete()
            deleted_count = result[0] if result[0] else count_before
            deleted_counts[model_name] = deleted_count
            print(f"   ✅ Deleted {deleted_count} {model_name}")
        else:
            print(f"   ⚪ {model_name}: Already empty")
    
    return deleted_counts

def reset_auto_increment():
    """Reset auto-increment counters (SQLite specific)"""
    print("\n🔄 RESETTING AUTO-INCREMENT COUNTERS...")
    
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            # Reset SQLite sequence for all tables
            cursor.execute("DELETE FROM sqlite_sequence")
            print("   ✅ Auto-increment counters reset")
    except Exception as e:
        print(f"   ⚠️  Could not reset auto-increment: {e}")

def main():
    print("=" * 60)
    print("🗑️  KMRL PLANNER - DATABASE RESET UTILITY")
    print("=" * 60)
    
    # Show current data
    total_records, stats = show_current_data()
    
    if total_records == 0:
        print("\n✅ DATABASE IS ALREADY EMPTY!")
        return
    
    # Confirm deletion
    print(f"\n⚠️  WARNING: This will permanently delete ALL {total_records} records!")
    print("This action cannot be undone.")
    
    response = input("\nAre you sure you want to delete ALL data? Type 'DELETE ALL' to confirm: ").strip()
    
    if response != 'DELETE ALL':
        print("❌ Operation cancelled. Database unchanged.")
        return
    
    print("\n🚀 STARTING DATABASE RESET...")
    
    # Delete all data
    deleted_counts = delete_all_data()
    
    # Reset auto-increment
    reset_auto_increment()
    
    # Verify deletion
    print("\n🔍 VERIFICATION:")
    final_total, final_stats = show_current_data()
    
    if final_total == 0:
        print("\n🎉 DATABASE RESET COMPLETED SUCCESSFULLY!")
        print("All data has been permanently deleted.")
        
        total_deleted = sum(deleted_counts.values())
        print(f"\nSummary: Deleted {total_deleted} records across {len(deleted_counts)} models")
    else:
        print(f"\n⚠️  WARNING: {final_total} records still remain!")
        print("Some data may not have been deleted. Please check manually.")

if __name__ == "__main__":
    main()
