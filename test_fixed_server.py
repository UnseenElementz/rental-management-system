#!/usr/bin/env python3
"""
Test the fixed license server on Render.com
"""
import json
import urllib.request

# Server URL
SERVER_URL = "https://license-server1-ojoz.onrender.com"

def test_fixed_server():
    """Test the fixed server functionality"""
    
    print("=== TESTING FIXED LICENSE SERVER ===\n")
    
    # Test 1: Create a test license
    print("1. Creating test license...")
    test_license = {
        'license_key': 'FIXED-TEST-67890',
        'agency_name': 'Fixed Test Agency',
        'contact_email': 'fixed@test.com',
        'password': 'fixedpass',
        'active': True,
        'expires_at': '2026-12-31',
        'seats': 2,
        'machine_ids': ''
    }
    
    try:
        req_data = json.dumps(test_license).encode('utf-8')
        request = urllib.request.Request(
            f"{SERVER_URL}/api/license/create",
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            print(f"   Create result: {result}")
            
            if not result.get('success'):
                print("   ❌ License creation failed")
                return False
    except Exception as e:
        print(f"   ❌ Create failed: {e}")
        return False
    
    # Test 2: Check the license (first time - should register machine)
    print("\n2. Checking license (first time)...")
    check_data = {
        'email': 'fixed@test.com',
        'password': 'fixedpass',
        'machine_id': 'machine001'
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
                print("   ✅ License check successful!")
            else:
                print("   ❌ License check failed")
                return False
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
        return False
    
    # Test 3: Check the license again (should still work)
    print("\n3. Checking license (second time)...")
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
                print("   ✅ License check still works!")
            else:
                print("   ❌ License check failed on second try")
                return False
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
        return False
    
    # Test 4: Try with different machine (should work - 2 seats)
    print("\n4. Checking with different machine...")
    check_data2 = {
        'email': 'fixed@test.com',
        'password': 'fixedpass',
        'machine_id': 'machine002'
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
            
            if result.get('success') and result.get('active'):
                print("   ✅ Second machine registered successfully!")
            else:
                print("   ❌ Second machine registration failed")
                return False
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
        return False
    
    # Test 5: Try with third machine (should fail - seat limit)
    print("\n5. Checking with third machine (should fail)...")
    check_data3 = {
        'email': 'fixed@test.com',
        'password': 'fixedpass',
        'machine_id': 'machine003'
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
            
            if not result.get('active') and 'seat limit' in result.get('message', '').lower():
                print("   ✅ Seat limit correctly enforced!")
            else:
                print("   ❌ Seat limit not enforced properly")
                return False
    except Exception as e:
        print(f"   ❌ Check failed: {e}")
        return False
    
    print("\n🎉 ALL TESTS PASSED! Server is working correctly!")
    return True

if __name__ == "__main__":
    test_fixed_server()
