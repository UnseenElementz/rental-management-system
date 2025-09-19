#!/usr/bin/env python3
"""
Test your actual license on the fixed server
"""
import json
import urllib.request
import csv

# Server URL
SERVER_URL = "https://license-server1-ojoz.onrender.com"

def test_your_license():
    """Test your actual license from licenses.csv"""
    
    print("=== TESTING YOUR ACTUAL LICENSE ===\n")
    
    # Read your license data
    try:
        with open('licenses.csv', 'r') as f:
            reader = csv.DictReader(f)
            licenses = list(reader)
        
        if not licenses:
            print("❌ No licenses found in licenses.csv")
            return False
        
        license_data = licenses[0]  # Get first license
        print(f"Testing license: {license_data['agency_name']}")
        print(f"Email: {license_data['contact_email']}")
        print(f"License Key: {license_data['license_key']}")
        
    except Exception as e:
        print(f"❌ Error reading licenses.csv: {e}")
        return False
    
    # Test 1: Check server status
    print("\n1. Checking server status...")
    try:
        req = urllib.request.Request(f"{SERVER_URL}/")
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   ✅ Server online: {result['message']}")
    except Exception as e:
        print(f"   ❌ Server offline: {e}")
        return False
    
    # Test 2: Sync your license to server
    print("\n2. Syncing your license to server...")
    server_data = {
        'license_key': license_data['license_key'],
        'agency_name': license_data['agency_name'],
        'contact_email': license_data['contact_email'],
        'password': license_data['password'],
        'active': license_data['active'].lower() == 'true',
        'expires_at': license_data['expires_at'],
        'seats': int(license_data['seats']),
        'machine_ids': ''
    }
    
    try:
        req_data = json.dumps(server_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/create",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   Create result: {result}")
            
            if not result.get('success') and 'already exists' in result.get('message', ''):
                print("   ℹ️  License already exists, trying to update...")
                
                # Try to update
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
                    print(f"   Update result: {result}")
    
    except Exception as e:
        print(f"   ❌ Sync failed: {e}")
        return False
    
    # Test 3: Check your license
    print("\n3. Checking your license...")
    check_data = {
        'email': license_data['contact_email'],
        'password': license_data['password'],
        'machine_id': 'your-machine-001'
    }
    
    try:
        req_data = json.dumps(check_data).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   Check result: {result}")
            
            if result.get('success') and result.get('active'):
                print("   🎉 SUCCESS! Your license is working on the server!")
                return True
            else:
                print("   ❌ License check failed")
                return False
                
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
        return False

if __name__ == "__main__":
    success = test_your_license()
    if success:
        print("\n✅ Your license server is working perfectly!")
        print("You can now use remote license management.")
    else:
        print("\n❌ License server still has issues.")
        print("Please check the deployment status on Render.com")
