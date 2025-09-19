#!/usr/bin/env python3
"""
Sync local license to Render.com server
"""
import json
import urllib.request
import csv

# Server URL
SERVER_URL = "https://license-server1-ojoz.onrender.com"

def sync_license_to_server():
    """Sync the local license to the server"""
    
    # Read local license data
    with open('licenses.csv', 'r') as f:
        reader = csv.DictReader(f)
        licenses = list(reader)
    
    if not licenses:
        print("No licenses found locally")
        return
    
    license_data = licenses[0]  # Get first license
    
    # Prepare data for server
    server_data = {
        'license_key': license_data['license_key'],
        'agency_name': license_data['agency_name'],
        'contact_email': license_data['contact_email'],
        'password': license_data['password'],
        'active': license_data['active'].lower() == 'true',
        'expires_at': license_data['expires_at'],
        'seats': int(license_data['seats']),
        'machine_ids': license_data['machine_ids']
    }
    
    print(f"Syncing license: {license_data['agency_name']}")
    print(f"License Key: {license_data['license_key']}")
    print(f"Email: {license_data['contact_email']}")
    
    try:
        # Try to create license on server
        req_data = json.dumps(server_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/create",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"Create result: {result}")
            
            if not result.get('success') and 'already exists' in result.get('message', ''):
                print("License already exists, trying to update...")
                
                # Try to update instead
                update_data = {
                    'license_key': license_data['license_key'],
                    'active': server_data['active'],
                    'expires_at': server_data['expires_at'],
                    'seats': server_data['seats']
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
        print(f"Error syncing license: {e}")
        return False
    
    # Test the license check
    print("\nTesting license check...")
    try:
        check_data = {
            'email': license_data['contact_email'],
            'password': license_data['password'],
            'machine_id': 'test123'
        }
        
        req_data = json.dumps(check_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"License check result: {result}")
            
            if result.get('success') and result.get('active'):
                print("✅ License is working on server!")
                return True
            else:
                print("❌ License check failed")
                return False
                
    except Exception as e:
        print(f"Error checking license: {e}")
        return False

if __name__ == "__main__":
    sync_license_to_server()
