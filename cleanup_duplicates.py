#!/usr/bin/env python3
"""
KMRL Planner - Database Cleanup Utility
Removes duplicate train data while preserving data integrity
"""

import os
import sys
import django
from collections import Counter

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kmrl_planner.settings')
django.setup()

from planner.models import (
    Trainset, JobCard, FitnessCertificate, BrandingContract,
    MileageRecord, CleaningSlot, StablingPosition, RawIngest, PipelineRun
)

def detect_duplicates():
    """Detect various types of duplicates in the database"""
    print("🔍 DETECTING DUPLICATES...")
    
    duplicates_found = False
    
    # 1. Check for duplicate train_ids
    print("\n1. Checking Trainset duplicates...")
    trainsets = Trainset.objects.all()
    train_ids = [t.train_id for t in trainsets]
    train_counter = Counter(train_ids)
    train_duplicates = {train_id: count for train_id, count in train_counter.items() if count > 1}
    
    if train_duplicates:
        print(f"❌ Found {len(train_duplicates)} duplicate train_ids:")
        for train_id, count in train_duplicates.items():
            print(f"   - {train_id}: {count} instances")
            # Show details of duplicates
            dup_trains = Trainset.objects.filter(train_id=train_id).order_by('created_at')
            for i, train in enumerate(dup_trains):
                print(f"     [{i+1}] ID: {train.id}, Created: {train.created_at}")
        duplicates_found = True
    else:
        print("✅ No duplicate train_ids found")
    
    # 2. Check for duplicate job_ids
    print("\n2. Checking JobCard duplicates...")
    jobcards = JobCard.objects.all()
    job_ids = [j.job_id for j in jobcards]
    job_counter = Counter(job_ids)
    job_duplicates = {job_id: count for job_id, count in job_counter.items() if count > 1}
    
    if job_duplicates:
        print(f"❌ Found {len(job_duplicates)} duplicate job_ids:")
        for job_id, count in job_duplicates.items():
            print(f"   - {job_id}: {count} instances")
        duplicates_found = True
    else:
        print("✅ No duplicate job_ids found")
    
    # 3. Check for orphaned records
    print("\n3. Checking for orphaned records...")
    orphaned_counts = {
        'JobCard': JobCard.objects.filter(train__isnull=True).count(),
        'FitnessCertificate': FitnessCertificate.objects.filter(train__isnull=True).count(),
        'BrandingContract': BrandingContract.objects.filter(train__isnull=True).count(),
        'MileageRecord': MileageRecord.objects.filter(train__isnull=True).count(),
        'CleaningSlot': CleaningSlot.objects.filter(train__isnull=True).count(),
        'StablingPosition': StablingPosition.objects.filter(train__isnull=True).count(),
    }
    
    total_orphaned = sum(orphaned_counts.values())
    if total_orphaned > 0:
        print(f"❌ Found {total_orphaned} orphaned records:")
        for model, count in orphaned_counts.items():
            if count > 0:
                print(f"   - {model}: {count}")
        duplicates_found = True
    else:
        print("✅ No orphaned records found")
    
    return duplicates_found, train_duplicates, job_duplicates, orphaned_counts

def remove_train_duplicates(train_duplicates):
    """Remove duplicate trainsets, keeping the oldest one"""
    print("\n🧹 REMOVING TRAIN DUPLICATES...")
    
    removed_count = 0
    for train_id, count in train_duplicates.items():
        print(f"\nProcessing duplicates for train_id: {train_id}")
        
        # Get all duplicates ordered by creation time (keep oldest)
        duplicates = Trainset.objects.filter(train_id=train_id).order_by('created_at')
        keep_train = duplicates.first()
        remove_trains = duplicates[1:]
        
        print(f"   Keeping: ID {keep_train.id} (created: {keep_train.created_at})")
        
        for train in remove_trains:
            print(f"   Removing: ID {train.id} (created: {train.created_at})")
            
            # Move related records to the train we're keeping
            JobCard.objects.filter(train=train).update(train=keep_train)
            FitnessCertificate.objects.filter(train=train).update(train=keep_train)
            BrandingContract.objects.filter(train=train).update(train=keep_train)
            MileageRecord.objects.filter(train=train).update(train=keep_train)
            CleaningSlot.objects.filter(train=train).update(train=keep_train)
            StablingPosition.objects.filter(train=train).update(train=keep_train)
            
            # Delete the duplicate train
            train.delete()
            removed_count += 1
    
    print(f"✅ Removed {removed_count} duplicate trainsets")

def remove_job_duplicates(job_duplicates):
    """Remove duplicate job cards, keeping the oldest one"""
    print("\n🧹 REMOVING JOB CARD DUPLICATES...")
    
    removed_count = 0
    for job_id, count in job_duplicates.items():
        print(f"\nProcessing duplicates for job_id: {job_id}")
        
        # Get all duplicates ordered by creation time (keep oldest)
        duplicates = JobCard.objects.filter(job_id=job_id).order_by('created_at')
        keep_job = duplicates.first()
        remove_jobs = duplicates[1:]
        
        print(f"   Keeping: ID {keep_job.id} (created: {keep_job.created_at})")
        
        for job in remove_jobs:
            print(f"   Removing: ID {job.id} (created: {job.created_at})")
            job.delete()
            removed_count += 1
    
    print(f"✅ Removed {removed_count} duplicate job cards")

def remove_orphaned_records(orphaned_counts):
    """Remove records that don't have a valid train reference"""
    print("\n🧹 REMOVING ORPHANED RECORDS...")
    
    total_removed = 0
    
    for model_name, count in orphaned_counts.items():
        if count > 0:
            model_class = globals()[model_name]
            removed = model_class.objects.filter(train__isnull=True).delete()
            print(f"   Removed {removed[0]} orphaned {model_name} records")
            total_removed += removed[0]
    
    if total_removed > 0:
        print(f"✅ Removed {total_removed} orphaned records")
    else:
        print("✅ No orphaned records to remove")

def show_database_stats():
    """Show current database statistics"""
    print("\n📊 DATABASE STATISTICS:")
    print(f"   Trainsets: {Trainset.objects.count()}")
    print(f"   Job Cards: {JobCard.objects.count()}")
    print(f"   Fitness Certificates: {FitnessCertificate.objects.count()}")
    print(f"   Branding Contracts: {BrandingContract.objects.count()}")
    print(f"   Mileage Records: {MileageRecord.objects.count()}")
    print(f"   Cleaning Slots: {CleaningSlot.objects.count()}")
    print(f"   Stabling Positions: {StablingPosition.objects.count()}")
    print(f"   Raw Ingests: {RawIngest.objects.count()}")
    print(f"   Pipeline Runs: {PipelineRun.objects.count()}")

def main():
    print("=" * 60)
    print("🚂 KMRL PLANNER - DATABASE CLEANUP UTILITY")
    print("=" * 60)
    
    # Show initial stats
    print("\n📈 BEFORE CLEANUP:")
    show_database_stats()
    
    # Detect duplicates
    duplicates_found, train_duplicates, job_duplicates, orphaned_counts = detect_duplicates()
    
    if not duplicates_found:
        print("\n🎉 DATABASE IS CLEAN!")
        print("No duplicates or orphaned records found.")
        return
    
    # Ask for confirmation
    print(f"\n⚠️  CLEANUP REQUIRED")
    response = input("Do you want to proceed with cleanup? (y/N): ").strip().lower()
    
    if response != 'y':
        print("❌ Cleanup cancelled")
        return
    
    # Perform cleanup
    print("\n🚀 STARTING CLEANUP...")
    
    if train_duplicates:
        remove_train_duplicates(train_duplicates)
    
    if job_duplicates:
        remove_job_duplicates(job_duplicates)
    
    if sum(orphaned_counts.values()) > 0:
        remove_orphaned_records(orphaned_counts)
    
    # Show final stats
    print("\n📈 AFTER CLEANUP:")
    show_database_stats()
    
    # Verify cleanup
    print("\n🔍 VERIFICATION:")
    duplicates_found, _, _, _ = detect_duplicates()
    
    if not duplicates_found:
        print("\n🎉 CLEANUP COMPLETED SUCCESSFULLY!")
        print("Database is now clean and optimized.")
    else:
        print("\n⚠️  Some issues remain. Please review manually.")

if __name__ == "__main__":
    main()
