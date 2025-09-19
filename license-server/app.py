from flask import Flask, request, jsonify
import json
import os
from datetime import datetime

app = Flask(__name__)

# Simple file-based storage
LICENSES_FILE = "server_licenses.json"

def load_licenses():
    if os.path.exists(LICENSES_FILE):
        with open(LICENSES_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_licenses(licenses):
    with open(LICENSES_FILE, 'w') as f:
        json.dump(licenses, f, indent=2)

@app.route('/api/license/check', methods=['POST'])
def check_license():
    data = request.json
    email = data.get('email')
    password = data.get('password')
    machine_id = data.get('machine_id')
    
    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password required'})
    
    licenses = load_licenses()
    
    # Debug: Log available licenses
    print(f"DEBUG: Checking license for email: {email}")
    print(f"DEBUG: Available licenses: {list(licenses.keys())}")
    
    # Find license by email
    license_data = None
    license_key = None
    for key, license_info in licenses.items():
        print(f"DEBUG: Checking license {key}: email={license_info.get('contact_email')}, password={license_info.get('password')}")
        if license_info.get('contact_email') == email and license_info.get('password') == password:
            license_data = license_info
            license_key = key
            break
    
    if not license_data:
        return jsonify({'success': False, 'message': 'Invalid email or password'})
    
    if not license_data.get('active', False):
        return jsonify({'success': True, 'active': False, 'message': 'License is inactive'})
    
    # Check expiry
    expires_at = license_data.get('expires_at')
    if expires_at and datetime.now().date() > datetime.strptime(expires_at, '%Y-%m-%d').date():
        return jsonify({'success': True, 'active': False, 'message': 'License expired'})
    
    # Check machine limits
    machine_ids = license_data.get('machine_ids', '').split(',')
    machine_ids = [mid.strip() for mid in machine_ids if mid.strip()]  # Clean up empty strings
    
    # If machine_id is not registered and we're at seat limit, deny access
    if machine_id not in machine_ids and len(machine_ids) >= license_data.get('seats', 1):
        return jsonify({'success': True, 'active': False, 'message': 'Seat limit exceeded'})
    
    # If machine_id is not registered and we have space, register it
    if machine_id not in machine_ids and len(machine_ids) < license_data.get('seats', 1):
        machine_ids.append(machine_id)
        # Update the license with the new machine_id
        licenses[license_key] = license_data
        licenses[license_key]['machine_ids'] = ','.join(machine_ids)
        save_licenses(licenses)
    
    return jsonify({'success': True, 'active': True, 'message': 'License valid'})

@app.route('/api/license/update', methods=['POST'])
def update_license():
    data = request.json
    license_key = data.get('license_key')
    
    licenses = load_licenses()
    if license_key in licenses:
        licenses[license_key].update({
            'active': data.get('active', licenses[license_key].get('active')),
            'expires_at': data.get('expires_at', licenses[license_key].get('expires_at')),
            'seats': data.get('seats', licenses[license_key].get('seats'))
        })
        save_licenses(licenses)
        return jsonify({'success': True, 'message': 'License updated'})
    
    return jsonify({'success': False, 'message': 'License not found'})

@app.route('/api/license/create', methods=['POST'])
def create_license():
    data = request.json
    license_key = data.get('license_key')
    email = data.get('contact_email')
    
    if not email:
        return jsonify({'success': False, 'message': 'Email is required'})
    
    licenses = load_licenses()
    if license_key in licenses:
        return jsonify({'success': False, 'message': 'License already exists'})
    
    licenses[license_key] = {
        'agency_name': data.get('agency_name', ''),
        'contact_email': email,
        'password': data.get('password', ''),
        'active': data.get('active', True),
        'expires_at': data.get('expires_at', ''),
        'seats': data.get('seats', 1),
        'machine_ids': data.get('machine_ids', ''),
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    save_licenses(licenses)
    return jsonify({'success': True, 'message': 'License created'})

@app.route('/api/license/update_password', methods=['POST'])
def update_password():
    """Update license password"""
    data = request.form
    email = data.get('email')
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    license_key = data.get('license_key')
    
    if not all([email, old_password, new_password, license_key]):
        return jsonify({'success': False, 'message': 'All fields required'})
    
    licenses = load_licenses()
    
    # Find license by email and verify old password
    license_data = None
    license_key_found = None
    for key, license_info in licenses.items():
        if (license_info.get('contact_email') == email and 
            license_info.get('password') == old_password and
            license_info.get('license_key') == license_key):
            license_data = license_info
            license_key_found = key
            break
    
    if not license_data:
        return jsonify({'success': False, 'message': 'Invalid credentials or license not found'})
    
    # Update password
    licenses[license_key_found]['password'] = new_password
    licenses[license_key_found]['last_updated'] = datetime.now().isoformat()
    
    save_licenses(licenses)
    
    return jsonify({'success': True, 'message': 'Password updated successfully'})

@app.route('/api/license/reset_password', methods=['POST'])
def reset_password():
    """Reset license password (admin only)"""
    data = request.form
    email = data.get('email')
    new_password = data.get('new_password')
    admin_key = data.get('admin_key')
    
    # Simple admin key check (you can make this more secure)
    if admin_key != "maz_admin_2024":
        return jsonify({'success': False, 'message': 'Invalid admin key'})
    
    if not email or not new_password:
        return jsonify({'success': False, 'message': 'Email and new password required'})
    
    licenses = load_licenses()
    
    # Find license by email
    license_data = None
    license_key_found = None
    for key, license_info in licenses.items():
        if license_info.get('contact_email') == email:
            license_data = license_info
            license_key_found = key
            break
    
    if not license_data:
        return jsonify({'success': False, 'message': 'License not found'})
    
    # Update password
    licenses[license_key_found]['password'] = new_password
    licenses[license_key_found]['last_updated'] = datetime.now().isoformat()
    licenses[license_key_found]['password_reset_by'] = 'admin'
    
    save_licenses(licenses)
    
    return jsonify({'success': True, 'message': 'Password reset successfully'})

@app.route('/')
def home():
    return jsonify({'message': 'Unseen Elementz License Server v1.0', 'status': 'online'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
