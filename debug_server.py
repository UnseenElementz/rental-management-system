#!/usr/bin/env python3
"""
Debug the server license storage
"""
import json
import urllib.request

# Server URL
SERVER_URL = "https://license-server1-ojoz.onrender.com"

def debug_server():
    """Debug what's stored on the server"""
    
    print("=== DEBUGGING LICENSE SERVER ===\n")
    
    # Test 1: Check server status
    print("1. Server Status:")
    try:
        req = urllib.request.Request(f"{SERVER_URL}/")
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   ✅ {result}")
    except Exception as e:
        print(f"   ❌ {e}")
    
    # Test 2: Try to create a fresh license
    print("\n2. Creating fresh license:")
    fresh_license = {
        'license_key': 'DEBUG-TEST-12345',
        'agency_name': 'Debug Agency',
        'contact_email': 'debug@test.com',
        'password': 'debugpass',
        'active': True,
        'expires_at': '2026-12-31',
        'seats': 1,
        'machine_ids': 'debug123'
    }
    
    try:
        req_data = json.dumps(fresh_license).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/create",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   Create result: {result}")
    except Exception as e:
        print(f"   ❌ Create failed: {e}")
    
    # Test 3: Try to check the fresh license
    print("\n3. Checking fresh license:")
    check_data = {
        'email': 'debug@test.com',
        'password': 'debugpass',
        'machine_id': 'debug123'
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
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
    
    # Test 4: Try to check without machine_id
    print("\n4. Checking without machine_id:")
    check_data2 = {
        'email': 'debug@test.com',
        'password': 'debugpass'
    }
    
    try:
        req_data = json.dumps(check_data2).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   Check result: {result}")
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
    
    # Test 5: Try to check with wrong password
    print("\n5. Checking with wrong password:")
    check_data3 = {
        'email': 'debug@test.com',
        'password': 'wrongpass',
        'machine_id': 'debug123'
    }
    
    try:
        req_data = json.dumps(check_data3).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/check",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   Check result: {result}")
    except Exception as e:
        print(f"   ❌ Check failed: {e}")

if __name__ == "__main__":
    debug_server()
