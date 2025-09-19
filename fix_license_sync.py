#!/usr/bin/env python3
"""
Fix license sync to Render.com server
"""
import json
import urllib.request
import csv

# Server URL
SERVER_URL = "https://license-server1-ojoz.onrender.com"

def fix_license_sync():
    """Fix the license sync with proper machine_id handling"""
    
    # Read local license data
    with open('licenses.csv', 'r') as f:
        reader = csv.DictReader(f)
        licenses = list(reader)
    
    if not licenses:
        print("No licenses found locally")
        return
    
    license_data = licenses[0]  # Get first license
    
    print(f"Fixing license: {license_data['agency_name']}")
    print(f"License Key: {license_data['license_key']}")
    print(f"Email: {license_data['contact_email']}")
    
    # First, let's check what's actually on the server
    print("\nChecking server status...")
    try:
        req = urllib.request.Request(f"{SERVER_URL}/")
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"Server status: {result}")
    except Exception as e:
        print(f"Server check failed: {e}")
        return
    
    # Test license check with different approaches
    print("\nTesting license check approaches...")
    
    # Approach 1: With machine_id
    test_data = {
        'email': license_data['contact_email'],
        'password': license_data['password'],
        'machine_id': 'test123'
    }
    
    try:
        req_data = json.dumps(test_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"With machine_id: {result}")
    except Exception as e:
        print(f"With machine_id failed: {e}")
    
    # Approach 2: Without machine_id
    test_data2 = {
        'email': license_data['contact_email'],
        'password': license_data['password']
    }
    
    try:
        req_data = json.dumps(test_data2).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"Without machine_id: {result}")
    except Exception as e:
        print(f"Without machine_id failed: {e}")
    
    # Update the license with proper machine_id handling
    print("\nUpdating license with machine_id...")
    try:
        update_data = {
            'license_key': license_data['license_key'],
            'active': license_data['active'].lower() == 'true',
            'expires_at': license_data['expires_at'],
            'seats': int(license_data['seats']),
            'machine_ids': 'test123'  # Add a test machine ID
        }
        
        req_data = json.dumps(update_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/update",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"Update result: {result}")
    
    except Exception as e:
        print(f"Error updating license: {e}")
        return
    
    # Test again after update
    print("\nTesting after update...")
    try:
        req_data = json.dumps(test_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"Final test result: {result}")
            
            if result.get('success') and result.get('active'):
                print("✅ License is now working on server!")
                return True
            else:
                print("❌ License still not working")
                return False
                
    except Exception as e:
        print(f"Final test failed: {e}")
        return False

if __name__ == "__main__":
    fix_license_sync()
