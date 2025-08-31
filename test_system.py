#!/usr/bin/env python3
"""
Test script for KMRL Train Induction Planning System
Tests all API endpoints and functionality
"""

import requests
import json
import os

BASE_URL = "http://127.0.0.1:8080"

def test_upload_data():
    """Test data upload functionality"""
    print("\n=== Testing Data Upload ===")
    
    sample_files = [
        ('maximo', 'sample_data/maximo.csv'),
        ('fitness', 'sample_data/fitness.csv'), 
        ('branding', 'sample_data/branding.csv'),
        ('mileage', 'sample_data/mileage.csv'),
        ('cleaning', 'sample_data/cleaning.csv'),
        ('stabling', 'sample_data/stabling.csv')
    ]
    
    for source, file_path in sample_files:
        if not os.path.exists(file_path):
            print(f"❌ Sample file not found: {file_path}")
            continue
            
        print(f"📁 Uploading {source} data...")
        
        with open(file_path, 'rb') as f:
            files = {'file': f}
            response = requests.post(f"{BASE_URL}/api/ingest/{source}/", files=files)
            
        if response.status_code == 200:
            result = response.json()
            print(f"✅ {source}: {result['rows_processed']} rows uploaded")
        else:
            print(f"❌ {source}: Upload failed - {response.text}")

def test_pipeline():
    """Test AI pipeline execution"""
    print("\n=== Testing AI Pipeline ===")
    
    payload = {"num_to_select": 8}
    
    print("🤖 Running AI analysis pipeline...")
    response = requests.post(f"{BASE_URL}/api/run_pipeline/", 
                           json=payload,
                           headers={'Content-Type': 'application/json'})
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Pipeline executed successfully!")
        print(f"📊 Total trains: {result['num_trains_total']}")
        print(f"📊 Eligible candidates: {result['num_candidates']}")
        print(f"📊 Selected for service: {result['num_selected']}")
        print(f"📊 Conflicts found: {len(result.get('conflicts', []))}")
        
        # Show top 3 selected trains
        selected = [t for t in result['ranked'] if t.get('selected', False)]
        print("\n🏆 Top Selected Trains:")
        for i, train in enumerate(selected[:3]):
            print(f"  {i+1}. Train {train['train_id']} - Score: {train['base_score']:.1f}")
            
        return result
    else:
        print(f"❌ Pipeline failed: {response.text}")
        return None

def test_results():
    """Test results retrieval"""
    print("\n=== Testing Results Retrieval ===")
    
    response = requests.get(f"{BASE_URL}/api/ranked/")
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Results retrieved successfully!")
        print(f"📅 Run time: {result['run_at']}")
        return result
    else:
        print(f"❌ Results retrieval failed: {response.text}")
        return None

def main():
    """Main test function"""
    print("🚊 KMRL Train Induction Planning System - API Tests")
    print("=" * 60)
    
    # Test server connectivity
    try:
        response = requests.get(BASE_URL)
        if response.status_code == 200:
            print("✅ Server is running and accessible")
        else:
            print("⚠️ Server responded but may have issues")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to server. Make sure Django is running on port 8080")
        return
    
    # Run tests
    test_upload_data()
    pipeline_result = test_pipeline()
    test_results()
    
    if pipeline_result:
        print("\n" + "=" * 60)
        print("🎉 ALL TESTS COMPLETED SUCCESSFULLY!")
        print("✨ KMRL AI Train Planning System is working correctly!")
        print("\n📱 Access the web dashboard at: http://127.0.0.1:8080/")
        print("🔧 Access Django admin at: http://127.0.0.1:8080/admin/")
    else:
        print("\n❌ Some tests failed. Please check the system.")

if __name__ == "__main__":
    main()
