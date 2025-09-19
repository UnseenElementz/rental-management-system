# -*- coding: utf-8 -*-
"""
Tanzys Properties - Rent Manager
Enhanced version: Add/Edit Properties with Landlord Email, Log Payments, View Due Rents, 
Generate PDF Rent Statements, Send PDFs via Email, Gas Safety Management
Software created by Unseen elementz - For support message +447368417555
"""

import csv
import os
import calendar
import smtplib
import tempfile
import json
import urllib.request
import urllib.parse
from datetime import datetime, date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import tkinter as tk
from tkinter import messagebox, ttk, simpledialog, filedialog
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
try:
    from PIL import Image as PILImage, ImageTk
except ImportError:
    PILImage = None
    ImageTk = None

# --- FILE PATHS --- #
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROPERTIES_FILE = os.path.join(SCRIPT_DIR, "rent_properties.csv")
PAYMENTS_FILE   = os.path.join(SCRIPT_DIR, "rent_payments.csv")
LOGO_FILE       = os.path.join(SCRIPT_DIR, "logo.png")  # Place your logo here
MAIN_LOGO_FILE  = os.path.join(SCRIPT_DIR, "main_logo.png")  # Main screen logo
EMAIL_CONFIG_FILE = os.path.join(SCRIPT_DIR, "email_config.csv")  # Email configuration
GAS_SAFETY_DIR = os.path.join(SCRIPT_DIR, "gas_safety_certificates")  # Gas safety PDFs directory
ELEC_CERT_DIR = os.path.join(SCRIPT_DIR, "electrical_certificates")  # Electrical certificates PDFs directory
RENT_LOGS_DIR = os.path.join(SCRIPT_DIR, "rent_logs")  # Rent statement PDFs directory
ARREARS_FILE   = os.path.join(SCRIPT_DIR, "arrears_ledger.csv")  # Monthly arrears ledger
LICENSE_FILE = os.path.join(SCRIPT_DIR, "license.json")  # License file for access control

# Remote license checking (you can change this to your server)
LICENSE_SERVER_URL = "https://license-server1-ojoz.onrender.com/api/license/check"
LICENSE_SERVER_TIMEOUT = 10  # seconds


# --- EMAIL CONFIGURATION --- #
def load_email_config():
    """Load email configuration from file"""
    config = {
        'smtp_server': 'smtp-mail.outlook.com',
        'smtp_port': 587,
        'email': '',
        'password': ''
    }
    if os.path.exists(EMAIL_CONFIG_FILE):
        try:
            with open(EMAIL_CONFIG_FILE, 'r', newline='') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    config.update(row)
                    break
        except:
            pass
    return config

def save_email_config(email, password, smtp_server='smtp-mail.outlook.com', smtp_port=587):
    """Save email configuration to file"""
    with open(EMAIL_CONFIG_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['email', 'password', 'smtp_server', 'smtp_port'])
        writer.writerow([email, password, smtp_server, smtp_port])

# --- SERVER-BASED LICENSE SYSTEM --- #
def is_license_valid():
    """Check if license is valid (online first, then offline)"""
    try:
        # Load license data first
        if not os.path.exists(LICENSE_FILE):
            return False, "No license file found"
            
        with open(LICENSE_FILE, 'r') as f:
            license_data = json.load(f)
        
        # Try online validation first
        online_result, online_message = check_license_online(license_data)
        
        if online_result is not None:  # Server responded
            if online_result:
                return True, f"License valid (online): {online_message}"
            else:
                # Check if it's a "not found" error - if so, fall back to offline
                if 'not found' in online_message.lower() or 'not exist' in online_message.lower():
                    return validate_license_offline(license_data)
                else:
                    return False, f"License disabled remotely: {online_message}"
        
        # Fallback to offline validation
        return validate_license_offline(license_data)
        
    except Exception as e:
        return False, f"License validation error: {str(e)}"

def check_license_online(license_data):
    """Check license with online server"""
    try:
        # Prepare data for server
        data = {
            'email': license_data.get('contact_email', ''),
            'password': license_data.get('password', '')
        }
        
        # Make request to server
        req = urllib.request.Request(
            LICENSE_SERVER_URL,
            data=json.dumps(data).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(req, timeout=LICENSE_SERVER_TIMEOUT) as response:
            result = json.loads(response.read().decode('utf-8'))
            
        if result.get('valid'):
            return True, result.get('message', 'License valid')
        else:
            return False, result.get('message', 'License invalid')
            
    except Exception as e:
        return None, f"Server error: {str(e)}"

def validate_license_offline(license_data):
    """Validate license offline"""
    try:
        # Check if license is active
        if license_data.get('status') != 'active':
            return False, "License is not active"
            
        # Check seat limits (if specified)
        seats = license_data.get('seats', 10)  # Default to 10 seats
        seats_used = license_data.get('seats_used', 1)  # Default to 1 used
        
        if seats_used >= seats:
            return False, f"Seat limit exceeded ({seats_used}/{seats} seats used)"
            
        # Check expiration date
        expires = license_data.get('expires', '')
        if expires:
            try:
                expire_date = datetime.strptime(expires, '%Y-%m-%d').date()
                if expire_date < date.today():
                    return False, f"License expired on {expires}"
            except ValueError:
                return False, "Invalid expiration date format"
                
        return True, f"License valid (offline) - {seats - seats_used} seats available"
        
    except Exception as e:
        return False, f"License validation error: {str(e)}"

# --- EMAIL/PASSWORD LICENSE SYSTEM --- #
def validate_email_password_license(email, password):
    """Validate email/password against license system"""
    # First try online validation
    online_result, online_message = check_license_online_email(email, password)
    
    if online_result is not None:  # Server responded
        if online_result:
            return True, f"License valid (online): {online_message}"
        else:
            # Check if it's a "not found" error - if so, fall back to offline
            if 'not found' in online_message.lower() or 'not exist' in online_message.lower():
                return validate_license_offline_email(email, password)
            else:
                return False, f"License disabled remotely: {online_message}"
    
    # Fallback to offline validation
    return validate_license_offline_email(email, password)

def check_license_online_email(email, password):
    """Check license with online server using email/password"""
    try:
        data = {
            'email': email,
            'password': password
        }
        
        req = urllib.request.Request(
            LICENSE_SERVER_URL,
            data=json.dumps(data).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(req, timeout=LICENSE_SERVER_TIMEOUT) as response:
            result = json.loads(response.read().decode('utf-8'))
            
        if result.get('valid'):
            return True, result.get('message', 'License valid')
        elif 'seat' in result.get('message', '').lower() or 'limit' in result.get('message', '').lower():
            # Handle seat limit exceeded - allow offline fallback
            print("Debug: Seat limit exceeded, falling back to offline validation")
            return None, "Seat limit exceeded - using offline validation"
        else:
            return False, result.get('message', 'License invalid')
            
    except Exception as e:
        return None, f"Server error: {str(e)}"

def validate_license_offline_email(email, password):
    """Validate license offline using email/password"""
    try:
        if not os.path.exists(LICENSE_FILE):
            return False, "No license file found"
            
        with open(LICENSE_FILE, 'r') as f:
            license_data = json.load(f)
            
        # Check email and password
        stored_email = license_data.get('contact_email', '').lower()
        input_email = email.lower()
        stored_password = license_data.get('password', '')
        
        
        if stored_email != input_email:
            return False, f"Invalid email address (stored: {stored_email}, input: {input_email})"
            
        if stored_password != password:
            return False, f"Invalid password (stored: {stored_password}, input: {password})"
            
        # Check if license is active
        if license_data.get('status') != 'active':
            return False, "License is not active"
            
        # Check seat limits (if specified)
        seats = license_data.get('seats', 10)  # Default to 10 seats
        seats_used = license_data.get('seats_used', 1)  # Default to 1 used
        
        if seats_used >= seats:
            return False, f"Seat limit exceeded ({seats_used}/{seats} seats used)"
            
        # Check expiration date
        expires = license_data.get('expires', '')
        if expires:
            try:
                expire_date = datetime.strptime(expires, '%Y-%m-%d').date()
                if expire_date < date.today():
                    return False, f"License expired on {expires}"
            except ValueError:
                return False, "Invalid expiration date format"
                
        return True, f"License valid (offline) - {seats - seats_used} seats available"
        
    except Exception as e:
        return False, f"License validation error: {str(e)}"

def setup_email_config():
    """Setup email configuration window with detailed instructions"""
    config = load_email_config()
    
    def save_config():
        email = entry_email.get().strip()
        password = entry_password.get().strip()
        
        if not email or not password:
            messagebox.showerror("Error", "Please fill in all fields.")
            return
            
        save_email_config(email, password)
        messagebox.showinfo("Success", "Email configuration saved successfully!\n\nYou can now send rent statements and gas safety certificates via email.")
        config_window.destroy()
    
    def show_instructions():
        instructions_window = tk.Toplevel(config_window)
        instructions_window.title("How to Get Outlook App Password")
        instructions_window.geometry("600x500")
        instructions_window.configure(bg="black")
        
        tk.Label(instructions_window, text="How to Get Your Outlook App Password", 
                 font=("Arial", 14, "bold"), fg="orange", bg="black").pack(pady=10)
        
        instructions_text = """
📧 STEP-BY-STEP INSTRUCTIONS:

1️⃣ Go to Microsoft Account Security:
   • Visit: account.microsoft.com
   • Sign in with your Outlook email

2️⃣ Navigate to Security:
   • Click "Security" in the top menu
   • Find "Advanced security options"

3️⃣ Enable 2-Step Verification:
   • If not already enabled, turn on 2-step verification
   • This is REQUIRED for app passwords

4️⃣ Create App Password:
   • Look for "App passwords" section
   • Click "Create a new app password"
   • Give it a name like "Tanzys Rent Manager"

5️⃣ Copy the Generated Password:
   • Microsoft will show a 16-character password
   • Example: abcd-efgh-ijkl-mnop
   • Copy this ENTIRE password (including dashes)

6️⃣ Use in This Software:
   • Paste the app password in the "App Password" field
   • Do NOT use your regular email password
   • Keep the app password safe for future use

⚠️ IMPORTANT NOTES:
• Regular email passwords will NOT work
• You must use the special "App Password"
• App passwords work for Outlook, Hotmail, Live emails
• If you can't find app passwords, enable 2FA first

🔧 TROUBLESHOOTING:
• "Sign-in failed" = Wrong app password or 2FA not enabled
• "Authentication failed" = Check email address spelling
• Contact support: +447368417555
        """
        
        text_widget = tk.Text(instructions_window, bg="black", fg="white", 
                              font=("Arial", 10), wrap=tk.WORD, padx=10, pady=10)
        text_widget.insert(tk.END, instructions_text)
        text_widget.config(state=tk.DISABLED)  # Make read-only
        
        scrollbar_inst = tk.Scrollbar(instructions_window)
        scrollbar_inst.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10,0), pady=10)
        scrollbar_inst.config(command=text_widget.yview)
        text_widget.config(yscrollcommand=scrollbar_inst.set)
        
        tk.Button(instructions_window, text="Close Instructions", bg="orange", fg="black", 
                  command=instructions_window.destroy).pack(pady=10)

    config_window = tk.Toplevel(root)
    config_window.title("Email Configuration")
    config_window.geometry("500x400")
    config_window.configure(bg="black")
    
    tk.Label(config_window, text="📧 Email Configuration", font=("Arial", 14, "bold"), fg="orange", bg="black").pack(pady=10)
    
    # Email field
    tk.Label(config_window, text="Your Outlook/Hotmail/Live Email:", fg="orange", bg="black", font=("Arial", 10)).pack(pady=5)
    entry_email = tk.Entry(config_window, width=40, font=("Arial", 11))
    entry_email.insert(0, config.get('email', ''))
    entry_email.pack(pady=5)
    
    # App Password field
    tk.Label(config_window, text="App Password (NOT your regular password):", fg="orange", bg="black", font=("Arial", 10)).pack(pady=5)
    entry_password = tk.Entry(config_window, width=40, show="*", font=("Arial", 11))
    entry_password.insert(0, config.get('password', ''))
    entry_password.pack(pady=5)
    
    # Instructions button
    tk.Button(config_window, text="📖 How to Get App Password (CLICK HERE FIRST!)", bg="#00BFFF", fg="black", 
              font=("Arial", 10, "bold"), command=show_instructions).pack(pady=10)
    
    # Warning text
    warning_text = "⚠️ IMPORTANT: You MUST use an App Password, not your regular email password!\nClick the blue button above for step-by-step instructions."
    tk.Label(config_window, text=warning_text, fg="yellow", bg="black", 
             font=("Arial", 9), wraplength=450, justify=tk.CENTER).pack(pady=10)
    
    # Current config status
    status_text = "✅ Email Configured" if config.get('email') else "❌ Email Not Configured"
    tk.Label(config_window, text=f"Current Status: {status_text}", fg="white", bg="black", 
             font=("Arial", 10)).pack(pady=5)
    
    # Save button
    tk.Button(config_window, text="💾 Save Configuration", bg="orange", fg="black", 
              font=("Arial", 11, "bold"), width=20, height=2, command=save_config).pack(pady=15)

def manage_license():
    """Open license management window"""
    license_window = tk.Tk()
    license_window.title("License Management")
    license_window.geometry("500x400")
    license_window.configure(bg="black")
    license_window.resizable(False, False)
    
    # Center the window
    license_window.update_idletasks()
    x = (license_window.winfo_screenwidth() // 2) - (500 // 2)
    y = (license_window.winfo_screenheight() // 2) - (400 // 2)
    license_window.geometry(f"500x400+{x}+{y}")
    
    # Title
    tk.Label(license_window, text="🔐 License Management", 
             font=("Arial", 16, "bold"), fg="orange", bg="black").pack(pady=20)
    
    # Current license info
    current_frame = tk.Frame(license_window, bg="black")
    current_frame.pack(pady=10)
    
    if os.path.exists(LICENSE_FILE):
        try:
            with open(LICENSE_FILE, 'r') as f:
                license_data = json.load(f)
            
            tk.Label(current_frame, text="Current License:", 
                     font=("Arial", 12, "bold"), fg="white", bg="black").pack()
            tk.Label(current_frame, text=f"Email: {license_data.get('email', 'Not set')}", 
                     font=("Arial", 10), fg="gray", bg="black").pack()
            tk.Label(current_frame, text=f"Status: {'Active' if license_data.get('active', False) else 'Inactive'}", 
                     font=("Arial", 10), fg="gray", bg="black").pack()
            tk.Label(current_frame, text=f"Expires: {license_data.get('expires_at', 'Not set')}", 
                     font=("Arial", 10), fg="gray", bg="black").pack()
        except:
            tk.Label(current_frame, text="No valid license found", 
                     font=("Arial", 10), fg="red", bg="black").pack()
    else:
        tk.Label(current_frame, text="No license file found", 
                 font=("Arial", 10), fg="red", bg="black").pack()
    
    # Instructions
    instructions = """This software uses email/password as the license system.

To get a license:
1. Contact your administrator
2. Provide your email address
3. Receive your password
4. Use email + password to login

Your administrator can:
• Create licenses for your email
• Disable your license remotely
• Set expiration dates
• Monitor usage"""
    
    tk.Label(license_window, text=instructions, fg="white", bg="black", 
             font=("Arial", 9), wraplength=450, justify=tk.LEFT).pack(pady=20)
    
    # Contact info
    contact_frame = tk.Frame(license_window, bg="black")
    contact_frame.pack(pady=10)
    
    tk.Label(contact_frame, text="For license support:", 
             font=("Arial", 10, "bold"), fg="orange", bg="black").pack()
    tk.Label(contact_frame, text="Phone: +447368417555", 
             font=("Arial", 9), fg="gray", bg="black").pack()
    
    # Close button
    tk.Button(license_window, text="Close", bg="orange", fg="black", 
              font=("Arial", 11, "bold"), width=15, height=2, 
              command=license_window.destroy).pack(pady=20)

# --- LICENSE CHECKING --- #
def load_license():
    """Load license from JSON file"""
    if not os.path.exists(LICENSE_FILE):
        return None
    
    try:
        with open(LICENSE_FILE, 'r') as f:
            return json.load(f)
    except:
        return None

def check_license_online(license_data):
    """Check license status with remote server"""
    if not license_data or not license_data.get('license_key'):
        return False, "No license key found"
    
    try:
        # Prepare data to send to server
        data = {
            'license_key': license_data['license_key'],
            'agency_name': license_data.get('agency_name', ''),
            'machine_id': get_machine_id(),
            'product': 'tanzys-rent-manager'
        }
        
        # Send request to server
        req_data = json.dumps(data).encode('utf-8')
        request = urllib.request.Request(
            LICENSE_SERVER_URL,
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(request, timeout=LICENSE_SERVER_TIMEOUT) as response:
            result = json.loads(response.read().decode('utf-8'))
            
            if result.get('success', False):
                return result.get('active', False), result.get('message', 'License checked online')
            else:
                return False, result.get('message', 'Server rejected license')
                
    except urllib.error.URLError:
        return None, "No internet connection - using offline license"
    except Exception as e:
        return None, f"Online check failed: {str(e)}"

def get_machine_id():
    """Get unique machine identifier"""
    try:
        import uuid
        return str(uuid.getnode())
    except:
        return os.environ.get("COMPUTERNAME", "unknown")


# (select_license_file function removed - now handled directly in the button click)

def license_check_window():
    """Show license check window with options"""
    win = tk.Tk()
    win.title("Unseens Elementz License Centre")
    win.geometry("500x400")
    win.configure(bg="black")
    win.resizable(False, False)
    
    # Center the window
    win.update_idletasks()
    x = (win.winfo_screenwidth() // 2) - (500 // 2)
    y = (win.winfo_screenheight() // 2) - (400 // 2)
    win.geometry(f"500x400+{x}+{y}")
    
    # Make sure the window is properly initialized
    win.lift()
    win.focus_force()
    
    # Header
    header_frame = tk.Frame(win, bg="#FF6B35", height=60)
    header_frame.pack(fill=tk.X)
    header_frame.pack_propagate(False)
    
    tk.Label(header_frame, text="🔐 Unseens Elementz License Centre", 
             font=("Arial", 18, "bold"), fg="black", bg="#FF6B35").pack(expand=True)
    
    # Content
    content_frame = tk.Frame(win, bg="black")
    content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
    
    tk.Label(content_frame, text="A valid license is required to run this application.", 
             font=("Arial", 12), fg="white", bg="black").pack(pady=10)
    
    # Add real-time license status
    license_status_frame = tk.Frame(content_frame, bg="#2A2A2A", relief="solid", bd=1)
    license_status_frame.pack(fill=tk.X, pady=10)
    
    tk.Label(license_status_frame, text="🔍 License Status Check:", 
             font=("Arial", 10, "bold"), fg="#FFD700", bg="#2A2A2A").pack(pady=5)
    
    def check_license_status():
        valid, message = is_license_valid()
        status_color = "#00FF00" if valid else "#FF4444"
        status_text = f"Status: {'✅ VALID' if valid else '❌ INVALID'}\n{message}"
        status_label.config(text=status_text, fg=status_color)
    
    status_label = tk.Label(license_status_frame, text="Checking license...", 
                           font=("Arial", 9), fg="white", bg="#2A2A2A", wraplength=450)
    status_label.pack(pady=5)
    
    # Check status immediately
    check_license_status()
    
    # Drag and drop area
    drop_frame = tk.Frame(content_frame, bg="#2A2A2A", relief="solid", bd=2, height=120)
    drop_frame.pack(fill=tk.X, pady=10)
    drop_frame.pack_propagate(False)
    
    tk.Label(drop_frame, text="📁 DRAG & DROP LICENSE FILE HERE", 
             font=("Arial", 14, "bold"), fg="#FFD700", bg="#2A2A2A").pack(expand=True)
    
    tk.Label(drop_frame, text="Or click the button below to browse", 
             font=("Arial", 10), fg="orange", bg="#2A2A2A").pack()
    
    # Drag and drop functionality
    def handle_drop(event):
        files = event.data.split()
        if files:
            file_path = files[0].strip('{}')  # Remove curly braces if present
            if file_path.lower().endswith('.json'):
                try:
                    import shutil
                    shutil.copy2(file_path, LICENSE_FILE)
                    update_license_info()
                    # Check if license is now valid
                    license_data = load_license()
                    valid, message = is_license_valid()
                    if valid:
                        messagebox.showinfo("Success", "License loaded successfully!")
                        win.destroy()
                    else:
                        messagebox.showerror("Invalid License", message)
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to load license: {str(e)}")
            else:
                messagebox.showerror("Error", "Please drop a JSON file")
    
    def handle_drag_enter(event):
        drop_frame.configure(bg="#4A4A4A")
    
    def handle_drag_leave(event):
        drop_frame.configure(bg="#2A2A2A")
    
    # Bind drag and drop events
    drop_frame.bind("<Button-1>", lambda e: browse_for_file())
    win.bind("<B1-Motion>", lambda e: None)  # Prevent drag issues
    
    # Try to enable drag and drop (Windows specific)
    try:
        win.tk.call('tk', 'windowingsystem')
        # Enable drag and drop
        win.tk.call('tk', 'dnd', 'bind', drop_frame, '<Drop>', handle_drop)
        win.tk.call('tk', 'dnd', 'bind', drop_frame, '<DragEnter>', handle_drag_enter)
        win.tk.call('tk', 'dnd', 'bind', drop_frame, '<DragLeave>', handle_drag_leave)
    except:
        # Fallback if drag and drop not available
        pass
    
    tk.Label(content_frame, text="Alternative: Click the button below to browse for file", 
             font=("Arial", 10), fg="gray", bg="black").pack(pady=5)
    
    # License info display
    info_frame = tk.Frame(content_frame, bg="#1A1A1A", relief="solid", bd=1)
    info_frame.pack(fill=tk.X, pady=10)
    
    tk.Label(info_frame, text="License Information:", 
             font=("Arial", 10, "bold"), fg="#FFD700", bg="#1A1A1A").pack(pady=5)
    
    license_info = tk.Text(info_frame, height=6, bg="#1A1A1A", fg="white", 
                          font=("Arial", 9), wrap=tk.WORD)
    license_info.pack(fill=tk.X, padx=10, pady=5)
    
    def update_license_info():
        license_data = load_license()
        if license_data:
            info_text = f"""Agency: {license_data.get('agency_name', 'Unknown')}
License Key: {license_data.get('license_key', 'Unknown')}
Seats: {license_data.get('seats', 'Unknown')}
Expires: {license_data.get('expires_at', 'Unknown')}
Status: {'Active' if license_data.get('active', False) else 'Inactive'}"""
        else:
            info_text = "No license file found. Please select a license file."
        
        license_info.delete("1.0", tk.END)
        license_info.insert("1.0", info_text)
    
    update_license_info()
    
    # Browse function
    def browse_for_file():
        try:
            file_path = filedialog.askopenfilename(
                title="Select License File",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
            )
            
            if file_path:
                try:
                    import shutil
                    shutil.copy2(file_path, LICENSE_FILE)
                    update_license_info()
                    # Check if license is now valid
                    license_data = load_license()
                    valid, message = is_license_valid()
                    if valid:
                        messagebox.showinfo("Success", "License loaded successfully!")
                        win.destroy()
                    else:
                        messagebox.showerror("Invalid License", message)
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to copy license file: {str(e)}")
        except Exception as e:
            messagebox.showerror("Error", f"File dialog error: {str(e)}")
    
    # Buttons
    button_frame = tk.Frame(content_frame, bg="black")
    button_frame.pack(fill=tk.X, pady=20)
    
    def check_license():
        license_data = load_license()
        valid, message = is_license_valid()
        if valid:
            messagebox.showinfo("License Valid", message)
            win.destroy()
        else:
            messagebox.showerror("Invalid License", message)
    
    def exit_app():
        win.destroy()
        root.quit()
    
    tk.Button(button_frame, text="Browse for File", bg="green", fg="white", 
              font=("Arial", 10, "bold"), width=15, command=browse_for_file).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Check License", bg="blue", fg="white", 
              font=("Arial", 10, "bold"), width=15, command=check_license).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Exit", bg="red", fg="white", 
              font=("Arial", 10, "bold"), width=15, command=exit_app).pack(side=tk.LEFT, padx=5)
    
    # Footer
    footer_frame = tk.Frame(win, bg="#1A1A1A", height=40)
    footer_frame.pack(side=tk.BOTTOM, fill=tk.X)
    footer_frame.pack_propagate(False)
    
    tk.Label(footer_frame, text="Contact support: +447368417555", 
             font=("Arial", 8), fg="gray", bg="#1A1A1A").pack(expand=True)
    
    win.mainloop()

def check_license_before_start():
    """Check license before starting the main application"""
    valid, message = is_license_valid()
    
    if not valid:
        # Show license check window
        license_check_window()
        
        # Check again after license window
        valid, message = is_license_valid()
        
        if not valid:
            return False
    
    return True

# (license and backup functionality removed as per request)

def send_email_with_pdf(recipient_email, subject, body, pdf_path, landlord_name=""):
    """Send email with PDF attachment using Outlook SMTP"""
    config = load_email_config()
    
    if not config['email'] or not config['password']:
        messagebox.showerror("Email Error", "Please configure your email settings first.")
        return False
    
    try:
        # Create message
        msg = MIMEMultipart()
        msg['From'] = config['email']
        msg['To'] = recipient_email
        msg['Subject'] = subject
        
        # Add body to email
        msg.attach(MIMEText(body, 'plain'))
        
        # Add PDF attachment
        if os.path.exists(pdf_path):
            with open(pdf_path, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
            
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename= {os.path.basename(pdf_path)}'
            )
            msg.attach(part)
        
        # Connect to server and send email
        server = smtplib.SMTP(config['smtp_server'], int(config['smtp_port']))
        server.starttls()
        server.login(config['email'], config['password'])
        text = msg.as_string()
        server.sendmail(config['email'], recipient_email, text)
        server.quit()
        
        return True
        
    except Exception as e:
        messagebox.showerror("Email Error", f"Failed to send email: {str(e)}")
        return False

# --- HELPERS --- #
def add_months(dt: datetime, months: int) -> datetime:
    y, m = dt.year, dt.month
    m0 = m - 1 + months
    y2 = y + (m0 // 12)
    m2 = (m0 % 12) + 1
    last_day = calendar.monthrange(y2, m2)[1]
    day = min(dt.day, last_day)
    return dt.replace(year=y2, month=m2, day=day)

def fmt_money(v) -> str:
    return f"£{float(v):.2f}"

def get_total_balance(prop):
    """Calculate total balance: negative=arrears, positive=credit"""
    arrears = float(prop.get("arrears_balance", 0))
    credit = float(prop.get("credit_balance", 0))
    return credit - arrears  # Positive = credit, Negative = owed

def fmt_balance(balance):
    """Format balance with +/- prefix"""
    if balance > 0:
        return f"+{fmt_money(balance)}"
    elif balance < 0:
        return f"-{fmt_money(abs(balance))}"
    else:
        return fmt_money(0)

def allocate_payment(property_data, payment_amount):
    """Smart payment allocation: arrears first, then current rent, then credit"""
    rent_amount = float(property_data.get("rent_amount", 0))
    current_arrears = float(property_data.get("arrears_balance", 0))
    current_credit = float(property_data.get("credit_balance", 0))
    
    remaining_payment = payment_amount
    allocation_details = []
    
    # Step 1: Apply existing credit first
    if current_credit > 0:
        credit_used = min(current_credit, remaining_payment)
        remaining_payment -= credit_used
        property_data["credit_balance"] = current_credit - credit_used
        allocation_details.append(f"Applied existing credit: {fmt_money(credit_used)}")
    
    # Step 2: Pay off arrears
    if current_arrears > 0 and remaining_payment > 0:
        arrears_payment = min(current_arrears, remaining_payment)
        remaining_payment -= arrears_payment
        property_data["arrears_balance"] = current_arrears - arrears_payment
        allocation_details.append(f"Paid arrears: {fmt_money(arrears_payment)}")
    
    # Step 3: Pay current rent
    rent_payment = 0
    if remaining_payment > 0:
        rent_payment = min(rent_amount, remaining_payment)
        remaining_payment -= rent_payment
        allocation_details.append(f"Paid current rent: {fmt_money(rent_payment)}")
        
        # If not enough to cover full rent, add to arrears
        if rent_payment < rent_amount:
            shortage = rent_amount - rent_payment
            property_data["arrears_balance"] = float(property_data.get("arrears_balance", 0)) + shortage
            allocation_details.append(f"Rent shortage added to arrears: {fmt_money(shortage)}")
    else:
        # No money left for current rent, add full amount to arrears
        property_data["arrears_balance"] = float(property_data.get("arrears_balance", 0)) + rent_amount
        allocation_details.append(f"No rent paid, full rent added to arrears: {fmt_money(rent_amount)}")
    
    # Step 4: Store excess as credit
    if remaining_payment > 0:
        property_data["credit_balance"] = float(property_data.get("credit_balance", 0)) + remaining_payment
        allocation_details.append(f"Excess stored as credit: {fmt_money(remaining_payment)}")
    
    # Only advance due date if full current rent was paid
    advance_due_date = (rent_payment >= rent_amount)
    
    return {
        "allocation_details": allocation_details,
        "advance_due_date": advance_due_date,
        "final_arrears": float(property_data.get("arrears_balance", 0)),
        "final_credit": float(property_data.get("credit_balance", 0)),
        "total_balance": get_total_balance(property_data)
    }

def parse_date(date_str):
    for fmt in ("%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    raise ValueError("Date must be in DD/MM/YYYY or DD.MM.YYYY format")

def get_property_folder(base_dir, property_name, create_if_missing=True):
    """Get property-specific subfolder path and create if needed"""
    # Clean property name for folder name
    safe_name = property_name.replace(' ', '_').replace('/', '_').replace('\\', '_').replace(':', '_')
    property_folder = os.path.join(base_dir, safe_name)
    
    if create_if_missing and not os.path.exists(property_folder):
        os.makedirs(property_folder)
    
    return property_folder

# --- INIT FILES --- #
def init_files():
    # Create gas safety certificates directory
    if not os.path.exists(GAS_SAFETY_DIR):
        os.makedirs(GAS_SAFETY_DIR)
    
    # Create electrical certificates directory
    if not os.path.exists(ELEC_CERT_DIR):
        os.makedirs(ELEC_CERT_DIR)
    
    # Create rent logs directory
    if not os.path.exists(RENT_LOGS_DIR):
        os.makedirs(RENT_LOGS_DIR)
        
    if not os.path.exists(PROPERTIES_FILE):
        with open(PROPERTIES_FILE, mode="w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "property_name", "tenant", "tenant_phone", "rent_amount", "rent_due_date",
                "landlord_name", "landlord_email", "commission_amount",
                "gas_safety_expiry", "gas_safety_pdf_path",
                "elec_cert_expiry", "elec_cert_pdf_path",
                "elec_start_reading", "gas_start_reading", "water_start_reading", "council_tax_ref",
                "arrears_balance", "credit_balance"
            ])
    if not os.path.exists(PAYMENTS_FILE):
        with open(PAYMENTS_FILE, mode="w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "property_name", "payment_date", "amount", "paid",
                "signed_by", "maintenance_amount", "maintenance_notes", "apply_commission"
            ])
    # (no licensing/backup files to initialize)

    # Create arrears ledger file if missing
    if not os.path.exists(ARREARS_FILE):
        with open(ARREARS_FILE, mode="w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "property_name", "due_month", "rent_amount", "paid_amount", "balance_amount",
                "status", "last_update"
            ])

# --- LOAD / SAVE --- #
def load_properties():
    props = []
    if not os.path.exists(PROPERTIES_FILE):
        return props
    with open(PROPERTIES_FILE, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["rent_amount"] = float(row.get("rent_amount", 0) or 0)
            row["tenant_phone"] = row.get("tenant_phone", "")
            try:
                row["rent_due_date"] = datetime.strptime(row["rent_due_date"], "%Y-%m-%d")
            except:
                row["rent_due_date"] = datetime.today()
            row["commission_amount"] = float(row.get("commission_amount", 0) or 0)
            row["landlord_email"] = row.get("landlord_email", "")
            # Handle gas safety fields (backward compatibility)
            row["gas_safety_expiry"] = row.get("gas_safety_expiry", "")
            if row["gas_safety_expiry"]:
                try:
                    row["gas_safety_expiry"] = datetime.strptime(row["gas_safety_expiry"], "%Y-%m-%d")
                except:
                    row["gas_safety_expiry"] = ""
            row["gas_safety_pdf_path"] = row.get("gas_safety_pdf_path", "")
            
            # Handle electrical certificate fields (backward compatibility)
            row["elec_cert_expiry"] = row.get("elec_cert_expiry", "")
            if row["elec_cert_expiry"]:
                try:
                    row["elec_cert_expiry"] = datetime.strptime(row["elec_cert_expiry"], "%Y-%m-%d")
                except:
                    row["elec_cert_expiry"] = ""
            row["elec_cert_pdf_path"] = row.get("elec_cert_pdf_path", "")
            
            # Handle meter readings and council tax (backward compatibility)
            row["elec_start_reading"] = row.get("elec_start_reading", "")
            row["gas_start_reading"] = row.get("gas_start_reading", "")
            row["water_start_reading"] = row.get("water_start_reading", "")
            row["council_tax_ref"] = row.get("council_tax_ref", "")
            
            # Handle balance fields (backward compatibility)
            row["arrears_balance"] = float(row.get("arrears_balance", 0) or 0)
            row["credit_balance"] = float(row.get("credit_balance", 0) or 0)
            
            props.append(row)
    return props

def load_payments():
    pays = []
    if not os.path.exists(PAYMENTS_FILE):
        return pays
    with open(PAYMENTS_FILE, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["amount"] = float(row.get("amount", 0) or 0)
            try:
                row["payment_date"] = datetime.strptime(row["payment_date"], "%Y-%m-%d")
            except:
                row["payment_date"] = datetime.today()
            row["maintenance_amount"] = float(row.get("maintenance_amount", 0) or 0)
            row["maintenance_notes"] = row.get("maintenance_notes", "")
            row["paid"] = row.get("paid", "Yes")
            # Commission flag (default True for backward compatibility)
            ac = row.get("apply_commission", "Yes")
            row["apply_commission"] = "Yes" if str(ac).strip().lower() in ("yes", "true", "1") else "No"
            row["property_name"] = row.get("property_name", "")
            pays.append(row)
    return pays

def save_properties_all(properties):
    with open(PROPERTIES_FILE, mode="w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "property_name", "tenant", "tenant_phone", "rent_amount", "rent_due_date",
            "landlord_name", "landlord_email", "commission_amount",
            "gas_safety_expiry", "gas_safety_pdf_path",
            "elec_cert_expiry", "elec_cert_pdf_path",
            "elec_start_reading", "gas_start_reading", "water_start_reading", "council_tax_ref",
            "arrears_balance", "credit_balance"
        ])
        for p in properties:
            gas_safety_expiry = ""
            if p.get("gas_safety_expiry") and isinstance(p["gas_safety_expiry"], datetime):
                gas_safety_expiry = p["gas_safety_expiry"].strftime("%Y-%m-%d")
            elec_cert_expiry = ""
            if p.get("elec_cert_expiry") and isinstance(p["elec_cert_expiry"], datetime):
                elec_cert_expiry = p["elec_cert_expiry"].strftime("%Y-%m-%d")
            writer.writerow([
                p["property_name"], p["tenant"], p.get("tenant_phone", ""), p["rent_amount"],
                p["rent_due_date"].strftime("%Y-%m-%d"),
                p["landlord_name"], p.get("landlord_email", ""), p["commission_amount"],
                gas_safety_expiry, p.get("gas_safety_pdf_path", ""),
                elec_cert_expiry, p.get("elec_cert_pdf_path", ""),
                p.get("elec_start_reading", ""), p.get("gas_start_reading", ""), 
                p.get("water_start_reading", ""), p.get("council_tax_ref", ""),
                p.get("arrears_balance", 0), p.get("credit_balance", 0)
            ])

def save_property(name, tenant, tenant_phone, rent, due_date, landlord_name, landlord_email, commission, gas_safety_expiry="", gas_safety_pdf_path="", elec_cert_expiry="", elec_cert_pdf_path="", elec_start_reading="", gas_start_reading="", water_start_reading="", council_tax_ref=""):
    with open(PROPERTIES_FILE, mode="a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([name, tenant, tenant_phone, rent, due_date, landlord_name, landlord_email, commission, gas_safety_expiry, gas_safety_pdf_path, elec_cert_expiry, elec_cert_pdf_path, elec_start_reading, gas_start_reading, water_start_reading, council_tax_ref])

def save_payment(name, pay_date, amount, paid, signed_by, maintenance_amount, maintenance_notes):
    # Persist the raw payment record
    with open(PAYMENTS_FILE, mode="a", newline="") as f:
        writer = csv.writer(f)
        # Default apply_commission to Yes for now; UI will set appropriately
        writer.writerow([name, pay_date, amount, paid, signed_by, maintenance_amount, maintenance_notes, "Yes"])

    # Always allocate (we no longer support unpaid logs)

    # Load property and ledger for allocation
    props = load_properties()
    prop = next((p for p in props if p["property_name"] == name), None)
    if not prop:
        save_properties_all(props)
        return

    rent_amount = float(prop.get("rent_amount", 0))
    current_due_dt = prop["rent_due_date"] if isinstance(prop["rent_due_date"], datetime) else datetime.today()
    entries = load_arrears_ledger()

    # Any existing credit reduces the effective arrears first
    existing_credit = float(prop.get("credit_balance", 0))
    payment_pool = existing_credit + float(amount)
    prop["credit_balance"] = 0.0

    remaining_payment = payment_pool
    today_str = datetime.today().strftime("%Y-%m-%d")

    # 1) Apply to existing OPEN arrears (oldest first)
    open_arrears = [e for e in entries if e["property_name"] == name and e.get("status", "Open") == "Open" and e.get("balance_amount", 0) > 0]
    open_arrears.sort(key=lambda e: e["due_month"])  # YYYY-MM sorts by time
    for e in open_arrears:
        if remaining_payment <= 0:
            break
        needed = e["balance_amount"]
        applied = min(needed, remaining_payment)
        e["paid_amount"] = round(e["paid_amount"] + applied, 2)
        e["balance_amount"] = round(e["balance_amount"] - applied, 2)
        e["last_update"] = today_str
        if e["balance_amount"] <= 0.00001:
            e["balance_amount"] = 0.0
            e["status"] = "Settled"
        remaining_payment -= applied

    # 2) Apply to current and subsequent months
    months_covered = 0
    while remaining_payment > 0 and rent_amount > 0:
        due_key = month_key(current_due_dt)
        ledger_entry = upsert_ledger_entry(entries, name, due_key, rent_amount)
        needed = ledger_entry["balance_amount"]
        if needed <= 0:
            # Already settled, move to next month
            current_due_dt = add_months(current_due_dt, 1)
            months_covered += 1
            continue
        applied = min(needed, remaining_payment)
        ledger_entry["paid_amount"] = round(ledger_entry["paid_amount"] + applied, 2)
        ledger_entry["balance_amount"] = round(ledger_entry["balance_amount"] - applied, 2)
        ledger_entry["last_update"] = today_str
        if ledger_entry["balance_amount"] <= 0.00001:
            ledger_entry["balance_amount"] = 0.0
            ledger_entry["status"] = "Settled"
            # Only count a month as covered when fully paid
            months_covered += 1
            current_due_dt = add_months(current_due_dt, 1)
        remaining_payment -= applied
        if applied < needed:
            # Partial month applied, stop monthly roll-forward
            break

    # 3) Any leftover becomes credit on the property
    if remaining_payment > 0:
        prop["credit_balance"] = float(prop.get("credit_balance", 0)) + remaining_payment
        remaining_payment = 0.0

    # Recompute property-level balances from ledger
    prop_open_entries = [e for e in entries if e["property_name"] == name and e.get("status", "Open") == "Open"]
    total_arrears_balance = round(sum(e.get("balance_amount", 0.0) for e in prop_open_entries), 2)
    prop["arrears_balance"] = total_arrears_balance

    # Advance due date by number of fully covered months
    if months_covered > 0:
        prop["rent_due_date"] = add_months(prop["rent_due_date"], months_covered)

    # Save everything back
    save_arrears_ledger_all(entries)
    save_properties_all(props)
    # Trigger dashboard refresh immediately if available
    try:
        if callable(refresh_dashboard_counts_fn):
            refresh_dashboard_counts_fn()
    except:
        pass

def save_payments_all(payments):
    with open(PAYMENTS_FILE, mode="w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "property_name", "payment_date", "amount", "paid",
            "signed_by", "maintenance_amount", "maintenance_notes", "apply_commission"
        ])
        for p in payments:
            writer.writerow([
                p["property_name"], p["payment_date"].strftime("%Y-%m-%d"), p["amount"], p["paid"],
                p["signed_by"], p["maintenance_amount"], p["maintenance_notes"], p.get("apply_commission", "Yes")
            ])

# --- ARREARS LEDGER (MONTHLY) --- #
def month_key(dt: datetime) -> str:
    return dt.strftime("%Y-%m")

def parse_month_key(key: str) -> datetime:
    return datetime.strptime(key + "-01", "%Y-%m-%d")

def load_arrears_ledger():
    entries = []
    if not os.path.exists(ARREARS_FILE):
        return entries
    with open(ARREARS_FILE, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["rent_amount"] = float(row.get("rent_amount", 0) or 0)
            row["paid_amount"] = float(row.get("paid_amount", 0) or 0)
            row["balance_amount"] = float(row.get("balance_amount", 0) or 0)
            row["due_month"] = row.get("due_month", "")
            row["status"] = row.get("status", "Open")
            row["property_name"] = row.get("property_name", "")
            row["last_update"] = row.get("last_update", "")
            entries.append(row)
    return entries

def save_arrears_ledger_all(entries):
    with open(ARREARS_FILE, mode="w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "property_name", "due_month", "rent_amount", "paid_amount", "balance_amount",
            "status", "last_update"
        ])
        for e in entries:
            writer.writerow([
                e["property_name"], e["due_month"], e["rent_amount"], e["paid_amount"],
                e["balance_amount"], e.get("status", "Open"), e.get("last_update", "")
            ])

def get_property_ledger(property_name: str):
    return [e for e in load_arrears_ledger() if e["property_name"] == property_name]

def upsert_ledger_entry(entries, property_name: str, due_month: str, rent_amount: float):
    for e in entries:
        if e["property_name"] == property_name and e["due_month"] == due_month:
            # Ensure rent amount reflects current rent if zero balance not yet paid
            if e.get("rent_amount", 0) == 0 and rent_amount:
                e["rent_amount"] = rent_amount
                e["balance_amount"] = max(0.0, round(rent_amount - e.get("paid_amount", 0.0), 2))
            return e
    new_e = {
        "property_name": property_name,
        "due_month": due_month,
        "rent_amount": rent_amount,
        "paid_amount": 0.0,
        "balance_amount": rent_amount,
        "status": "Open",
        "last_update": datetime.today().strftime("%Y-%m-%d")
    }
    entries.append(new_e)
    return new_e

# --- ADD / EDIT PROPERTY --- #
def add_property_window():
    def upload_gas_safety_pdf():
        property_name = entry_name.get().strip()
        if not property_name:
            messagebox.showerror("Error", "Please enter property name first.")
            return
            
        file_path = filedialog.askopenfilename(
            title="Select Gas Safety Certificate PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Copy PDF to property-specific subfolder
            import shutil
            from datetime import datetime
            
            # Get property-specific folder
            property_folder = get_property_folder(GAS_SAFETY_DIR, property_name)
            
            # Create filename: GasSafety_YYYYMMDD.pdf
            date_str = datetime.today().strftime('%Y%m%d')
            filename = f"GasSafety_{date_str}.pdf"
            dest_path = os.path.join(property_folder, filename)
            
            try:
                shutil.copy2(file_path, dest_path)
                entry_gas_pdf_path.config(state="normal")
                entry_gas_pdf_path.delete(0, tk.END)
                entry_gas_pdf_path.insert(0, dest_path)
                entry_gas_pdf_path.config(state="readonly")
                messagebox.showinfo("Success", f"PDF uploaded successfully!\n\nSaved as: {filename}\nLocation: {property_folder}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy PDF: {str(e)}")
    
    def upload_elec_cert_pdf():
        property_name = entry_name.get().strip()
        if not property_name:
            messagebox.showerror("Error", "Please enter property name first.")
            return
            
        file_path = filedialog.askopenfilename(
            title="Select Electrical Certificate PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Copy PDF to property-specific subfolder
            import shutil
            from datetime import datetime
            
            # Get property-specific folder
            property_folder = get_property_folder(ELEC_CERT_DIR, property_name)
            
            # Create filename: Electrical_YYYYMMDD.pdf
            date_str = datetime.today().strftime('%Y%m%d')
            filename = f"Electrical_{date_str}.pdf"
            dest_path = os.path.join(property_folder, filename)
            
            try:
                shutil.copy2(file_path, dest_path)
                entry_elec_pdf_path.config(state="normal")
                entry_elec_pdf_path.delete(0, tk.END)
                entry_elec_pdf_path.insert(0, dest_path)
                entry_elec_pdf_path.config(state="readonly")
                messagebox.showinfo("Success", f"PDF uploaded successfully!\n\nSaved as: {filename}\nLocation: {property_folder}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy PDF: {str(e)}")
    
    def save_new():
        name = entry_name.get().strip()
        tenant = entry_tenant.get().strip()
        tenant_phone = entry_tenant_phone.get().strip()
        rent = entry_rent.get().strip()
        due = entry_due.get().strip()
        landlord = entry_landlord.get().strip()
        landlord_email = entry_landlord_email.get().strip()
        commission = entry_commission.get().strip()
        gas_safety_expiry = entry_gas_safety.get().strip()
        gas_pdf_path = entry_gas_pdf_path.get().strip()
        elec_cert_expiry = entry_elec_cert.get().strip()
        elec_pdf_path = entry_elec_pdf_path.get().strip()
        elec_start_reading = entry_elec_reading.get().strip()
        gas_start_reading = entry_gas_reading.get().strip()
        water_start_reading = entry_water_reading.get().strip()
        council_tax_ref = entry_council_tax.get().strip()
        
        if not name or not tenant or not rent or not due or not landlord or not commission:
            messagebox.showerror("Error", "Please fill in all required fields.")
            return
            
        try:
            rent_val = float(rent)
            due_dt = parse_date(due)
            commission_val = float(commission)
            # Handle gas safety expiry (optional)
            gas_safety_expiry_formatted = ""
            if gas_safety_expiry:
                gas_safety_dt = parse_date(gas_safety_expiry)
                gas_safety_expiry_formatted = gas_safety_dt.strftime("%Y-%m-%d")
            # Handle electrical certificate expiry (optional)
            elec_cert_expiry_formatted = ""
            if elec_cert_expiry:
                elec_cert_dt = parse_date(elec_cert_expiry)
                elec_cert_expiry_formatted = elec_cert_dt.strftime("%Y-%m-%d")
        except ValueError as e:
            messagebox.showerror("Error", "Check rent/commission are numbers and date format is correct")
            return
            
        save_property(name, tenant, tenant_phone, rent_val, due_dt.strftime("%Y-%m-%d"), landlord, landlord_email, commission_val, gas_safety_expiry_formatted, gas_pdf_path, elec_cert_expiry_formatted, elec_pdf_path, elec_start_reading, gas_start_reading, water_start_reading, council_tax_ref)
        messagebox.showinfo("Saved", f"Property {name} added.")
        window_add.destroy()

    window_add = tk.Toplevel(root)
    window_add.title("Add Property")
    window_add.geometry("500x920")
    window_add.configure(bg="black")
    register_window("add_property", window_add)
    
    tk.Label(window_add, text="Add New Rental Property", font=("Arial", 12, "bold"), fg="orange", bg="black").pack(pady=5)
    
    tk.Label(window_add, text="Property Name:", fg="orange", bg="black").pack()
    entry_name = tk.Entry(window_add, width=30); entry_name.pack()
    
    tk.Label(window_add, text="Tenant:", fg="orange", bg="black").pack()
    entry_tenant = tk.Entry(window_add, width=30); entry_tenant.pack()
    
    tk.Label(window_add, text="Tenant Phone:", fg="orange", bg="black").pack()
    entry_tenant_phone = tk.Entry(window_add, width=30); entry_tenant_phone.pack()
    
    tk.Label(window_add, text="Rent Amount (£):", fg="orange", bg="black").pack()
    entry_rent = tk.Entry(window_add, width=30); entry_rent.pack()
    
    tk.Label(window_add, text="Next Rent Due (DD/MM/YYYY):", fg="orange", bg="black").pack()
    entry_due = tk.Entry(window_add, width=30); entry_due.pack()
    
    tk.Label(window_add, text="Landlord Name:", fg="orange", bg="black").pack()
    entry_landlord = tk.Entry(window_add, width=30); entry_landlord.pack()
    
    tk.Label(window_add, text="Landlord Email:", fg="orange", bg="black").pack()
    entry_landlord_email = tk.Entry(window_add, width=30); entry_landlord_email.pack()
    
    tk.Label(window_add, text="Commission (£):", fg="orange", bg="black").pack()
    entry_commission = tk.Entry(window_add, width=30); entry_commission.pack()
    
    # Gas Safety Section
    tk.Label(window_add, text="━━━━━ Gas Safety Certificate ━━━━━", font=("Arial", 10, "bold"), fg="orange", bg="black").pack(pady=(10,5))
    
    tk.Label(window_add, text="Gas Safety Expiry (DD/MM/YYYY) - Optional:", fg="orange", bg="black").pack()
    entry_gas_safety = tk.Entry(window_add, width=30); entry_gas_safety.pack()
    
    tk.Label(window_add, text="Gas Safety Certificate PDF:", fg="orange", bg="black").pack()
    pdf_frame = tk.Frame(window_add, bg="black")
    pdf_frame.pack(pady=2)
    entry_gas_pdf_path = tk.Entry(pdf_frame, width=25, state="readonly")
    entry_gas_pdf_path.pack(side=tk.LEFT, padx=(0,5))
    tk.Button(pdf_frame, text="Browse", bg="orange", fg="black", command=upload_gas_safety_pdf).pack(side=tk.LEFT)
    
    # Electrical Certificate Section
    tk.Label(window_add, text="━━━━━ Electrical Certificate ━━━━━", font=("Arial", 10, "bold"), fg="#00BFFF", bg="black").pack(pady=(10,5))
    
    tk.Label(window_add, text="Electrical Certificate Expiry (DD/MM/YYYY) - Optional:", fg="#00BFFF", bg="black").pack()
    entry_elec_cert = tk.Entry(window_add, width=30); entry_elec_cert.pack()
    
    tk.Label(window_add, text="Electrical Certificate PDF:", fg="#00BFFF", bg="black").pack()
    elec_pdf_frame = tk.Frame(window_add, bg="black")
    elec_pdf_frame.pack(pady=2)
    entry_elec_pdf_path = tk.Entry(elec_pdf_frame, width=25, state="readonly")
    entry_elec_pdf_path.pack(side=tk.LEFT, padx=(0,5))
    tk.Button(elec_pdf_frame, text="Browse", bg="#00BFFF", fg="black", command=upload_elec_cert_pdf).pack(side=tk.LEFT)
    
    # Meter Readings and Council Tax Section
    tk.Label(window_add, text="━━━━━ Meter Readings & Council Tax ━━━━━", font=("Arial", 10, "bold"), fg="#FFD700", bg="black").pack(pady=(15,10))
    
    # Meter readings in a grid layout
    readings_frame = tk.Frame(window_add, bg="black")
    readings_frame.pack(pady=5)
    
    # Electricity reading
    elec_frame = tk.Frame(readings_frame, bg="black")
    elec_frame.pack(side=tk.LEFT, padx=10)
    tk.Label(elec_frame, text="⚡ Electricity:", fg="#FFD700", bg="black", font=("Arial", 9)).pack()
    entry_elec_reading = tk.Entry(elec_frame, width=12, font=("Arial", 10)); entry_elec_reading.pack()
    
    # Gas reading
    gas_frame = tk.Frame(readings_frame, bg="black")
    gas_frame.pack(side=tk.LEFT, padx=10)
    tk.Label(gas_frame, text="🔥 Gas:", fg="#FFD700", bg="black", font=("Arial", 9)).pack()
    entry_gas_reading = tk.Entry(gas_frame, width=12, font=("Arial", 10)); entry_gas_reading.pack()
    
    # Water reading
    water_frame = tk.Frame(readings_frame, bg="black")
    water_frame.pack(side=tk.LEFT, padx=10)
    tk.Label(water_frame, text="💧 Water:", fg="#FFD700", bg="black", font=("Arial", 9)).pack()
    entry_water_reading = tk.Entry(water_frame, width=12, font=("Arial", 10)); entry_water_reading.pack()
    
    # Council Tax Reference
    tk.Label(window_add, text="Council Tax Reference:", fg="#FFD700", bg="black").pack(pady=(10,5))
    entry_council_tax = tk.Entry(window_add, width=30); entry_council_tax.pack()
    
    tk.Button(window_add, text="Save Property", bg="orange", fg="black", command=save_new, width=20, height=2).pack(pady=20)

def edit_property_window():
    props = load_properties()
    if not props:
        messagebox.showwarning("No Properties", "Add a property first.")
        return

    def upload_gas_safety_pdf():
        property_name = combo_name.get().strip()
        if not property_name:
            messagebox.showerror("Error", "Please select a property first.")
            return
            
        file_path = filedialog.askopenfilename(
            title="Select Gas Safety Certificate PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Copy PDF to property-specific subfolder
            import shutil
            from datetime import datetime
            
            # Get property-specific folder
            property_folder = get_property_folder(GAS_SAFETY_DIR, property_name)
            
            # Create filename: GasSafety_YYYYMMDD.pdf
            date_str = datetime.today().strftime('%Y%m%d')
            filename = f"GasSafety_{date_str}.pdf"
            dest_path = os.path.join(property_folder, filename)
            
            try:
                shutil.copy2(file_path, dest_path)
                entry_gas_pdf_path.config(state="normal")
                entry_gas_pdf_path.delete(0, tk.END)
                entry_gas_pdf_path.insert(0, dest_path)
                entry_gas_pdf_path.config(state="readonly")
                messagebox.showinfo("Success", f"PDF uploaded successfully!\n\nSaved as: {filename}\nLocation: {property_folder}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy PDF: {str(e)}")
    
    def upload_elec_cert_pdf():
        property_name = combo_name.get().strip()
        if not property_name:
            messagebox.showerror("Error", "Please select a property first.")
            return
            
        file_path = filedialog.askopenfilename(
            title="Select Electrical Certificate PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Copy PDF to property-specific subfolder
            import shutil
            from datetime import datetime
            
            # Get property-specific folder
            property_folder = get_property_folder(ELEC_CERT_DIR, property_name)
            
            # Create filename: Electrical_YYYYMMDD.pdf
            date_str = datetime.today().strftime('%Y%m%d')
            filename = f"Electrical_{date_str}.pdf"
            dest_path = os.path.join(property_folder, filename)
            
            try:
                shutil.copy2(file_path, dest_path)
                entry_elec_pdf_path.config(state="normal")
                entry_elec_pdf_path.delete(0, tk.END)
                entry_elec_pdf_path.insert(0, dest_path)
                entry_elec_pdf_path.config(state="readonly")
                messagebox.showinfo("Success", f"PDF uploaded successfully!\n\nSaved as: {filename}\nLocation: {property_folder}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy PDF: {str(e)}")

    def load_selected(event=None):
        selected = combo_name.get()
        for p in props:
            if p["property_name"] == selected:
                entry_tenant.delete(0, tk.END); entry_tenant.insert(0, p["tenant"])
                entry_tenant_phone.delete(0, tk.END); entry_tenant_phone.insert(0, p.get("tenant_phone", ""))
                entry_rent.delete(0, tk.END); entry_rent.insert(0, str(p["rent_amount"]))
                entry_due.delete(0, tk.END); entry_due.insert(0, p["rent_due_date"].strftime("%d/%m/%Y"))
                entry_landlord.delete(0, tk.END); entry_landlord.insert(0, p["landlord_name"])
                entry_landlord_email.delete(0, tk.END); entry_landlord_email.insert(0, p.get("landlord_email", ""))
                entry_commission.delete(0, tk.END); entry_commission.insert(0, str(p["commission_amount"]))
                # Handle gas safety fields
                gas_expiry = p.get("gas_safety_expiry", "")
                if gas_expiry and isinstance(gas_expiry, datetime):
                    entry_gas_safety.delete(0, tk.END); entry_gas_safety.insert(0, gas_expiry.strftime("%d/%m/%Y"))
                else:
                    entry_gas_safety.delete(0, tk.END)
                entry_gas_pdf_path.delete(0, tk.END); entry_gas_pdf_path.insert(0, p.get("gas_safety_pdf_path", ""))
                # Handle electrical certificate fields
                elec_expiry = p.get("elec_cert_expiry", "")
                if elec_expiry and isinstance(elec_expiry, datetime):
                    entry_elec_cert.delete(0, tk.END); entry_elec_cert.insert(0, elec_expiry.strftime("%d/%m/%Y"))
                else:
                    entry_elec_cert.delete(0, tk.END)
                entry_elec_pdf_path.delete(0, tk.END); entry_elec_pdf_path.insert(0, p.get("elec_cert_pdf_path", ""))
                # Handle meter readings and council tax
                entry_elec_reading.delete(0, tk.END); entry_elec_reading.insert(0, p.get("elec_start_reading", ""))
                entry_gas_reading.delete(0, tk.END); entry_gas_reading.insert(0, p.get("gas_start_reading", ""))
                entry_water_reading.delete(0, tk.END); entry_water_reading.insert(0, p.get("water_start_reading", ""))
                entry_council_tax.delete(0, tk.END); entry_council_tax.insert(0, p.get("council_tax_ref", ""))
                break

    def save_changes():
        selected = combo_name.get()
        for p in props:
            if p["property_name"] == selected:
                try:
                    p["tenant"] = entry_tenant.get().strip()
                    p["tenant_phone"] = entry_tenant_phone.get().strip()
                    p["rent_amount"] = float(entry_rent.get().strip())
                    p["rent_due_date"] = parse_date(entry_due.get().strip())
                    p["landlord_name"] = entry_landlord.get().strip()
                    p["landlord_email"] = entry_landlord_email.get().strip()
                    p["commission_amount"] = float(entry_commission.get().strip())
                    # Handle gas safety fields
                    gas_safety_expiry = entry_gas_safety.get().strip()
                    if gas_safety_expiry:
                        p["gas_safety_expiry"] = parse_date(gas_safety_expiry)
                    else:
                        p["gas_safety_expiry"] = ""
                    p["gas_safety_pdf_path"] = entry_gas_pdf_path.get().strip()
                    # Handle electrical certificate fields
                    elec_cert_expiry = entry_elec_cert.get().strip()
                    if elec_cert_expiry:
                        p["elec_cert_expiry"] = parse_date(elec_cert_expiry)
                    else:
                        p["elec_cert_expiry"] = ""
                    p["elec_cert_pdf_path"] = entry_elec_pdf_path.get().strip()
                    # Handle meter readings and council tax
                    p["elec_start_reading"] = entry_elec_reading.get().strip()
                    p["gas_start_reading"] = entry_gas_reading.get().strip()
                    p["water_start_reading"] = entry_water_reading.get().strip()
                    p["council_tax_ref"] = entry_council_tax.get().strip()
                except ValueError:
                    messagebox.showerror("Error", "Check numbers and date format")
                    return
                save_properties_all(props)
                messagebox.showinfo("Updated", f"Property {selected} updated.")
                window_edit.destroy()
                return
    
    def delete_property():
        selected = combo_name.get()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a property to delete.")
            return
            
        # Confirmation dialog with warning
        confirm = messagebox.askyesno(
            "Delete Property - CONFIRM", 
            f"⚠️ WARNING ⚠️\n\n" +
            f"You are about to PERMANENTLY DELETE:\n" +
            f"Property: {selected}\n\n" +
            f"This will also delete:\n" +
            f"• All payment records for this property\n" +
            f"• Gas safety certificate data\n" +
            f"• All related history\n\n" +
            f"This action CANNOT be undone!\n\n" +
            f"Are you absolutely sure you want to delete this property?",
            icon="warning"
        )
        
        if confirm:
            # Double confirmation for safety
            final_confirm = messagebox.askyesno(
                "Final Confirmation", 
                f"LAST CHANCE!\n\n" +
                f"Delete '{selected}' and ALL its data?\n\n" +
                f"This is irreversible!",
                icon="warning"
            )
            
            if final_confirm:
                try:
                    # Remove property from properties list
                    updated_props = [p for p in props if p["property_name"] != selected]
                    save_properties_all(updated_props)
                    
                    # Remove all payments for this property
                    payments = load_payments()
                    updated_payments = [p for p in payments if p["property_name"] != selected]
                    save_payments_all(updated_payments)
                    
                    # Try to delete gas safety PDF if it exists
                    deleted_prop = next((p for p in props if p["property_name"] == selected), None)
                    if deleted_prop and deleted_prop.get("gas_safety_pdf_path"):
                        try:
                            if os.path.exists(deleted_prop["gas_safety_pdf_path"]):
                                os.remove(deleted_prop["gas_safety_pdf_path"])
                        except:
                            pass  # Don't fail if PDF can't be deleted
                    
                    messagebox.showinfo(
                        "Property Deleted", 
                        f"Property '{selected}' has been permanently deleted.\n\n" +
                        f"All associated data has been removed."
                    )
                    
                    window_edit.destroy()
                    
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to delete property: {str(e)}")

    window_edit = tk.Toplevel(root)
    window_edit.title("Edit Property")
    window_edit.geometry("520x1000")
    window_edit.configure(bg="black")
    register_window("edit_property", window_edit)
    
    tk.Label(window_edit, text="Select Property:", fg="orange", bg="black").pack()
    combo_name = ttk.Combobox(window_edit, values=[p["property_name"] for p in props], width=30); combo_name.pack()
    combo_name.bind("<<ComboboxSelected>>", load_selected)
    
    tk.Label(window_edit, text="Tenant:", fg="orange", bg="black").pack()
    entry_tenant = tk.Entry(window_edit, width=30); entry_tenant.pack()
    
    tk.Label(window_edit, text="Tenant Phone:", fg="orange", bg="black").pack()
    entry_tenant_phone = tk.Entry(window_edit, width=30); entry_tenant_phone.pack()
    
    tk.Label(window_edit, text="Rent Amount (£):", fg="orange", bg="black").pack()
    entry_rent = tk.Entry(window_edit, width=30); entry_rent.pack()
    
    tk.Label(window_edit, text="Next Rent Due (DD/MM/YYYY):", fg="orange", bg="black").pack()
    entry_due = tk.Entry(window_edit, width=30); entry_due.pack()
    
    tk.Label(window_edit, text="Landlord Name:", fg="orange", bg="black").pack()
    entry_landlord = tk.Entry(window_edit, width=30); entry_landlord.pack()
    
    tk.Label(window_edit, text="Landlord Email:", fg="orange", bg="black").pack()
    entry_landlord_email = tk.Entry(window_edit, width=30); entry_landlord_email.pack()
    
    tk.Label(window_edit, text="Commission (£):", fg="orange", bg="black").pack()
    entry_commission = tk.Entry(window_edit, width=30); entry_commission.pack()
    
    # Gas Safety Section
    tk.Label(window_edit, text="━━━━━ Gas Safety Certificate ━━━━━", font=("Arial", 10, "bold"), fg="orange", bg="black").pack(pady=(10,5))
    
    tk.Label(window_edit, text="Gas Safety Expiry (DD/MM/YYYY):", fg="orange", bg="black").pack()
    entry_gas_safety = tk.Entry(window_edit, width=30); entry_gas_safety.pack()
    
    tk.Label(window_edit, text="Gas Safety Certificate PDF:", fg="orange", bg="black").pack()
    pdf_frame = tk.Frame(window_edit, bg="black")
    pdf_frame.pack(pady=2)
    entry_gas_pdf_path = tk.Entry(pdf_frame, width=25, state="readonly")
    entry_gas_pdf_path.pack(side=tk.LEFT, padx=(0,5))
    tk.Button(pdf_frame, text="Browse", bg="orange", fg="black", command=upload_gas_safety_pdf).pack(side=tk.LEFT)
    
    # Electrical Certificate Section
    tk.Label(window_edit, text="━━━━━ Electrical Certificate ━━━━━", font=("Arial", 10, "bold"), fg="#00BFFF", bg="black").pack(pady=(10,5))
    
    tk.Label(window_edit, text="Electrical Certificate Expiry (DD/MM/YYYY):", fg="#00BFFF", bg="black").pack()
    entry_elec_cert = tk.Entry(window_edit, width=30); entry_elec_cert.pack()
    
    tk.Label(window_edit, text="Electrical Certificate PDF:", fg="#00BFFF", bg="black").pack()
    elec_pdf_frame = tk.Frame(window_edit, bg="black")
    elec_pdf_frame.pack(pady=2)
    entry_elec_pdf_path = tk.Entry(elec_pdf_frame, width=25, state="readonly")
    entry_elec_pdf_path.pack(side=tk.LEFT, padx=(0,5))
    tk.Button(elec_pdf_frame, text="Browse", bg="#00BFFF", fg="black", command=upload_elec_cert_pdf).pack(side=tk.LEFT)
    
    # Meter Readings and Council Tax Section
    tk.Label(window_edit, text="━━━━━ Meter Readings & Council Tax ━━━━━", font=("Arial", 10, "bold"), fg="#FFD700", bg="black").pack(pady=(15,10))
    
    # Meter readings in a grid layout
    readings_frame = tk.Frame(window_edit, bg="black")
    readings_frame.pack(pady=5)
    
    # Electricity reading
    elec_frame = tk.Frame(readings_frame, bg="black")
    elec_frame.pack(side=tk.LEFT, padx=10)
    tk.Label(elec_frame, text="⚡ Electricity:", fg="#FFD700", bg="black", font=("Arial", 9)).pack()
    entry_elec_reading = tk.Entry(elec_frame, width=12, font=("Arial", 10)); entry_elec_reading.pack()
    
    # Gas reading
    gas_frame = tk.Frame(readings_frame, bg="black")
    gas_frame.pack(side=tk.LEFT, padx=10)
    tk.Label(gas_frame, text="🔥 Gas:", fg="#FFD700", bg="black", font=("Arial", 9)).pack()
    entry_gas_reading = tk.Entry(gas_frame, width=12, font=("Arial", 10)); entry_gas_reading.pack()
    
    # Water reading
    water_frame = tk.Frame(readings_frame, bg="black")
    water_frame.pack(side=tk.LEFT, padx=10)
    tk.Label(water_frame, text="💧 Water:", fg="#FFD700", bg="black", font=("Arial", 9)).pack()
    entry_water_reading = tk.Entry(water_frame, width=12, font=("Arial", 10)); entry_water_reading.pack()
    
    # Council Tax Reference
    tk.Label(window_edit, text="Council Tax Reference:", fg="#FFD700", bg="black").pack(pady=(10,5))
    entry_council_tax = tk.Entry(window_edit, width=30); entry_council_tax.pack()
    
    # Button section with Save and Delete
    button_frame = tk.Frame(window_edit, bg="black")
    button_frame.pack(pady=15)
    
    tk.Button(button_frame, text="Save Changes", bg="orange", fg="black", font=("Arial", 10, "bold"), 
              width=15, height=2, command=save_changes).pack(side=tk.LEFT, padx=10)
    
    tk.Button(button_frame, text="🗑️ Delete Property", bg="red", fg="white", font=("Arial", 10, "bold"), 
              width=15, height=2, command=delete_property).pack(side=tk.LEFT, padx=10)

# --- LOG PAYMENT --- #
def log_payment_window():
    props = load_properties()
    if not props:
        messagebox.showwarning("No Properties", "Add a property first.")
        return

    def save_new_payment():
        name = combo_name.get().strip()
        amount = entry_amount.get().strip()
        pay_date = entry_date.get().strip()
        signed_by = entry_signed.get().strip()
        maintenance_amount = entry_maintenance.get().strip()
        maintenance_notes = entry_maintenance_notes.get().strip()
        apply_commission_flag = var_apply_commission.get()

        if not name or not amount or not pay_date:
            messagebox.showerror("Error", "Please fill in Property, Amount and Date.")
            return
        try:
            amt_val = float(amount)
            dt_val = parse_date(pay_date)
            maint_val = float(maintenance_amount) if maintenance_amount else 0.0
        except ValueError:
            messagebox.showerror("Error", "Check numbers and date format")
            return

        # Always treat logged payments as paid
        save_payment(name, dt_val.strftime("%Y-%m-%d"), amt_val, "Yes", signed_by, maint_val, maintenance_notes)
        # Update the last saved payment's apply_commission flag (reload and flip last entry for this property+date+amount)
        payments = load_payments()
        for p in reversed(payments):
            if p.get("property_name") == name and abs(p.get("amount", 0) - amt_val) < 0.0001 and p.get("payment_date").date() == dt_val.date():
                p["apply_commission"] = "Yes" if apply_commission_flag else "No"
                break
        save_payments_all(payments)
        messagebox.showinfo("Saved", f"Payment logged for {name}")
        window_pay.destroy()

    window_pay = tk.Toplevel(root)
    window_pay.title("Log Rent Payment")
    window_pay.geometry("420x460")
    window_pay.configure(bg="black")
    register_window("log_payment", window_pay)
    tk.Label(window_pay, text="Log Payment", font=("Arial", 12, "bold"), fg="orange", bg="black").pack(pady=5)
    tk.Label(window_pay, text="Property:", fg="orange", bg="black").pack()
    combo_name = ttk.Combobox(window_pay, values=[p["property_name"] for p in props], width=32); combo_name.pack()
    tk.Label(window_pay, text="Amount (£):", fg="orange", bg="black").pack()
    entry_amount = tk.Entry(window_pay, width=32); entry_amount.pack()
    tk.Label(window_pay, text="Payment Date (DD/MM/YYYY):", fg="orange", bg="black").pack()
    entry_date = tk.Entry(window_pay, width=32); entry_date.insert(0, datetime.today().strftime("%d/%m/%Y")); entry_date.pack()
    tk.Label(window_pay, text="Signed By:", fg="orange", bg="black").pack()
    entry_signed = tk.Entry(window_pay, width=32); entry_signed.pack()
    tk.Label(window_pay, text="Maintenance (£):", fg="orange", bg="black").pack()
    entry_maintenance = tk.Entry(window_pay, width=32); entry_maintenance.insert(0, "0"); entry_maintenance.pack()
    tk.Label(window_pay, text="Maintenance Notes:", fg="orange", bg="black").pack()
    entry_maintenance_notes = tk.Entry(window_pay, width=45); entry_maintenance_notes.pack()
    var_apply_commission = tk.BooleanVar(value=True)
    tk.Checkbutton(window_pay, text="Apply commission to this payment", variable=var_apply_commission,
                   onvalue=True, offvalue=False, bg="black", fg="orange", selectcolor="black").pack(pady=6)
    tk.Button(window_pay, text="Save Payment", bg="orange", fg="black", command=save_new_payment).pack(pady=10)

# --- VIEW / EDIT PAYMENTS --- #
def view_edit_payments_window():
    payments = load_payments()
    if not payments:
        messagebox.showwarning("No Payments", "No payments recorded yet.")
        return

    def edit_selected():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a payment to edit.")
            return
        item = selected[0]
        values = tree.item(item, "values")
        index = int(tree.item(item, "tags")[0])
        
        edit_payment_window(index, payments[index])

    def delete_selected():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a payment to delete.")
            return
        if not messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this payment?"):
            return
            
        item = selected[0]
        index = int(tree.item(item, "tags")[0])
        
        # Remove the payment
        del payments[index]
        save_payments_all(payments)
        messagebox.showinfo("Deleted", "Payment deleted successfully.")
        refresh_list()

    def refresh_list():
        # Clear the treeview
        for item in tree.get_children():
            tree.delete(item)
        
        # Reload payments
        payments.clear()
        payments.extend(load_payments())
        
        # Repopulate the treeview
        for i, p in enumerate(payments):
            tree.insert("", "end", values=(
                p["property_name"],
                p["payment_date"].strftime("%d/%m/%Y"),
                fmt_money(p["amount"]),
                p["paid"],
                p["signed_by"],
                fmt_money(p["maintenance_amount"]),
                p["maintenance_notes"]
            ), tags=(i,))

    window_payments = tk.Toplevel(root)
    window_payments.title("View / Edit Payments")
    window_payments.geometry("900x400")
    window_payments.configure(bg="black")
    register_window("view_edit_payments", window_payments)

    # Create frame for buttons
    button_frame = tk.Frame(window_payments, bg="black")
    button_frame.pack(pady=5)

    tk.Button(button_frame, text="Refresh", bg="orange", fg="black", command=refresh_list).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Edit Selected", bg="orange", fg="black", command=edit_selected).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Delete Selected", bg="red", fg="white", command=delete_selected).pack(side=tk.LEFT, padx=5)

    # Create treeview with scrollbar
    tree_frame = tk.Frame(window_payments)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    cols = ("Property", "Date", "Amount", "Signed By", "Maintenance", "Notes")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=15)
    
    for col in cols:
        tree.heading(col, text=col)
        tree.column(col, width=120)
    
    tree.column("Property", width=120)
    tree.column("Date", width=100)
    tree.column("Amount", width=80)
    
    tree.column("Signed By", width=100)
    tree.column("Maintenance", width=80)
    tree.column("Notes", width=200)
    
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)

    # Style the treeview
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="orange", fieldbackground="black", font=("Arial", 9))
    style.configure("Treeview.Heading", background="orange", foreground="black", font=("Arial", 9, "bold"))
    style.map("Treeview", background=[("selected", "orange")], foreground=[("selected", "black")])

    # Populate the treeview
    for i, p in enumerate(payments):
        tree.insert("", "end", values=(
            p["property_name"],
            p["payment_date"].strftime("%d/%m/%Y"),
            fmt_money(p["amount"]),
            p["signed_by"],
            fmt_money(p["maintenance_amount"]),
            p["maintenance_notes"]
        ), tags=(i,))

def view_arrears_ledger_window():
    entries = load_arrears_ledger()
    if not entries:
        messagebox.showinfo("Arrears Ledger", "No arrears recorded yet.")
        return

    window = tk.Toplevel(root)
    window.title("Arrears Ledger (Monthly)")
    window.geometry("900x450")
    window.configure(bg="black")
    register_window("arrears_ledger", window)

    # Filters
    filter_frame = tk.Frame(window, bg="black")
    filter_frame.pack(fill=tk.X, padx=10, pady=5)

    tk.Label(filter_frame, text="Property:", fg="orange", bg="black").pack(side=tk.LEFT)
    props = sorted(set(e["property_name"] for e in entries))
    combo_prop = ttk.Combobox(filter_frame, values=["All"] + props, width=30)
    combo_prop.set("All")
    combo_prop.pack(side=tk.LEFT, padx=5)

    var_show_settled = tk.BooleanVar(value=False)
    tk.Checkbutton(filter_frame, text="Show settled", variable=var_show_settled,
                   onvalue=True, offvalue=False, bg="black", fg="orange", selectcolor="black").pack(side=tk.LEFT, padx=10)

    def delete_selected():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select an arrears entry to delete.")
            return
        
        if not messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this arrears entry?\n\nThis action cannot be undone."):
            return
        
        # Get the selected entry details
        item = selected[0]
        values = tree.item(item, "values")
        property_name = values[0]
        due_month = values[1]
        
        # Find and remove the entry
        global entries
        entries = [e for e in entries if not (e["property_name"] == property_name and e["due_month"] == due_month)]
        save_arrears_ledger_all(entries)
        
        messagebox.showinfo("Deleted", "Arrears entry deleted successfully.")
        refresh()

    def refresh():
        for item in tree.get_children():
            tree.delete(item)
        filtered = entries
        sel = combo_prop.get()
        if sel and sel != "All":
            filtered = [e for e in entries if e["property_name"] == sel]
        if not var_show_settled.get():
            filtered = [e for e in filtered if e.get("status", "Open") != "Settled"]
        # Sort by property then month
        filtered.sort(key=lambda e: (e["property_name"], e["due_month"]))
        total_balance = 0.0
        for e in filtered:
            total_balance += float(e.get("balance_amount", 0))
            tree.insert("", "end", values=(
                e["property_name"], e["due_month"], fmt_money(e["rent_amount"]),
                fmt_money(e["paid_amount"]), fmt_money(e["balance_amount"]), e.get("status", "Open"), e.get("last_update", "")
            ))
        label_total.config(text=f"Total Outstanding: {fmt_money(total_balance)}")

    # Button frame
    button_frame = tk.Frame(window, bg="black")
    button_frame.pack(pady=5)

    tk.Button(button_frame, text="Refresh", bg="orange", fg="black", command=refresh).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Delete Selected", bg="red", fg="white", command=delete_selected).pack(side=tk.LEFT, padx=5)

    # Table
    tree_frame = tk.Frame(window)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    cols = ("Property", "Due Month", "Rent", "Paid", "Balance", "Status", "Updated")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=16)
    for col in cols:
        tree.heading(col, text=col)
        tree.column(col, width=120)
    tree.column("Due Month", width=90)
    tree.column("Rent", width=90)
    tree.column("Paid", width=90)
    tree.column("Balance", width=90)
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)

    # Style
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="orange", fieldbackground="black", font=("Arial", 9))
    style.configure("Treeview.Heading", background="orange", foreground="black", font=("Arial", 9, "bold"))
    style.map("Treeview", background=[("selected", "orange")], foreground=[("selected", "black")])

    # Footer total
    label_total = tk.Label(window, text="Total Outstanding: £0.00", fg="#FFD700", bg="black", font=("Arial", 10, "bold"))
    label_total.pack(pady=6)

    refresh()

def edit_payment_window(index, payment):
    props = load_properties()
    
    def save_edited_payment():
        name = combo_name.get().strip()
        amount = entry_amount.get().strip()
        pay_date = entry_date.get().strip()
        signed_by = entry_signed.get().strip()
        maintenance_amount = entry_maintenance.get().strip()
        maintenance_notes = entry_maintenance_notes.get().strip()

        if not name or not amount or not pay_date:
            messagebox.showerror("Error", "Please fill in Property, Amount and Date.")
            return
        try:
            amt_val = float(amount)
            dt_val = parse_date(pay_date)
            maint_val = float(maintenance_amount) if maintenance_amount else 0.0
        except ValueError:
            messagebox.showerror("Error", "Check numbers and date format")
            return

        # Load all payments and update the specific one
        payments = load_payments()
        payments[index] = {
            "property_name": name,
            "payment_date": dt_val,
            "amount": amt_val,
            "paid": "Yes",
            "signed_by": signed_by,
            "maintenance_amount": maint_val,
            "maintenance_notes": maintenance_notes,
            "apply_commission": "Yes" if var_apply_commission.get() else "No"
        }
        
        save_payments_all(payments)
        messagebox.showinfo("Saved", f"Payment updated for {name}")
        window_edit.destroy()

    window_edit = tk.Toplevel(root)
    window_edit.title("Edit Payment")
    window_edit.geometry("420x460")
    window_edit.configure(bg="black")
    tk.Label(window_edit, text="Edit Payment", font=("Arial", 12, "bold"), fg="orange", bg="black").pack(pady=5)
    tk.Label(window_edit, text="Property:", fg="orange", bg="black").pack()
    combo_name = ttk.Combobox(window_edit, values=[p["property_name"] for p in props], width=32)
    combo_name.set(payment["property_name"])
    combo_name.pack()
    tk.Label(window_edit, text="Amount (£):", fg="orange", bg="black").pack()
    entry_amount = tk.Entry(window_edit, width=32)
    entry_amount.insert(0, str(payment["amount"]))
    entry_amount.pack()
    tk.Label(window_edit, text="Payment Date (DD/MM/YYYY):", fg="orange", bg="black").pack()
    entry_date = tk.Entry(window_edit, width=32)
    entry_date.insert(0, payment["payment_date"].strftime("%d/%m/%Y"))
    entry_date.pack()
    # Removed Paid selector; all logged payments are treated as paid
    tk.Label(window_edit, text="Signed By:", fg="orange", bg="black").pack()
    entry_signed = tk.Entry(window_edit, width=32)
    entry_signed.insert(0, payment["signed_by"])
    entry_signed.pack()
    tk.Label(window_edit, text="Maintenance (£):", fg="orange", bg="black").pack()
    entry_maintenance = tk.Entry(window_edit, width=32)
    entry_maintenance.insert(0, str(payment["maintenance_amount"]))
    entry_maintenance.pack()
    tk.Label(window_edit, text="Maintenance Notes:", fg="orange", bg="black").pack()
    entry_maintenance_notes = tk.Entry(window_edit, width=45)
    entry_maintenance_notes.insert(0, payment["maintenance_notes"])
    entry_maintenance_notes.pack()
    var_apply_commission = tk.BooleanVar(value=(payment.get("apply_commission", "Yes") == "Yes"))
    tk.Checkbutton(window_edit, text="Apply commission to this payment", variable=var_apply_commission,
                   onvalue=True, offvalue=False, bg="black", fg="orange", selectcolor="black").pack(pady=6)
    tk.Button(window_edit, text="Save Changes", bg="orange", fg="black", command=save_edited_payment).pack(pady=10)

# --- GAS SAFETY CERTIFICATE MANAGEMENT --- #
def send_gas_safety_email(prop, pdf_path):
    """Send gas safety certificate to landlord"""
    landlord_email = prop.get("landlord_email", "").strip()
    if not landlord_email:
        messagebox.showerror("No Email", "No email address found for this landlord.")
        return False
        
    if not os.path.exists(pdf_path):
        messagebox.showerror("File Not Found", "Gas safety certificate PDF not found.")
        return False
        
    # Create email content
    expiry_date = prop.get("gas_safety_expiry", "")
    expiry_str = ""
    if expiry_date and isinstance(expiry_date, datetime):
        expiry_str = expiry_date.strftime("%d/%m/%Y")
        
    subject = f"Gas Safety Certificate - {prop['property_name']}"
    
    body = f"""Dear {prop['landlord_name']},

Please find attached the Gas Safety Certificate for your property: {prop['property_name']}

{f"Certificate Expiry Date: {expiry_str}" if expiry_str else ""}

Please ensure the certificate is renewed before expiry to maintain compliance with gas safety regulations.

If you have any questions, please don't hesitate to contact us.

Best regards,
Tanzys Properties LTD

---
This email was generated automatically by Tanzys Rent Management System
Software created by Unseen elementz - For support message +447368417555"""

    # Send the email
    if send_email_with_pdf(landlord_email, subject, body, pdf_path, prop['landlord_name']):
        messagebox.showinfo("Email Sent", f"Gas safety certificate successfully sent to {landlord_email}")
        return True
    else:
        messagebox.showinfo("Email Failed", "Gas safety certificate could not be sent. Please check your email configuration.")
        return False

def view_all_gas_safety_window():
    """View all gas safety certificates with expiry dates"""
    props = load_properties()
    gas_safety_props = [p for p in props if p.get("gas_safety_expiry")]
    
    if not gas_safety_props:
        messagebox.showwarning("No Gas Safety Certificates", "No properties have gas safety certificates recorded.")
        return

    def send_selected_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to send.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find the property for landlord info
        prop = next((p for p in gas_safety_props if p["property_name"] == prop_name), None)
        if not prop:
            messagebox.showerror("Error", "Property not found.")
            return
        
        # First try to find the most recent PDF file in the property-specific gas safety directory
        property_pdfs = []
        property_folder = get_property_folder(GAS_SAFETY_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    if os.path.exists(file_path):
                        # Get file modification time to find the most recent
                        mod_time = os.path.getmtime(file_path)
                        property_pdfs.append((file, file_path, mod_time))
        
        if property_pdfs:
            # Sort by modification time (most recent first)
            property_pdfs.sort(key=lambda x: x[2], reverse=True)
            most_recent_pdf = property_pdfs[0]
            pdf_path = most_recent_pdf[1]
            filename = most_recent_pdf[0]
            
            print(f"Debug: Sending most recent PDF: {filename}")  # Debug line
            print(f"Debug: Path: {pdf_path}")  # Debug line
            
            # Send the most recent certificate
            send_gas_safety_email(prop, pdf_path)
        else:
            # Fallback to database path if no files found in directory
            if prop.get("gas_safety_pdf_path") and os.path.exists(prop["gas_safety_pdf_path"]):
                send_gas_safety_email(prop, prop["gas_safety_pdf_path"])
            else:
                messagebox.showerror("No Certificate Found", f"No gas safety certificate found for {prop_name}.\n\nPlease upload a certificate first using the property management section.")

    def view_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to view.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # First try to find the most recent PDF file in the property-specific gas safety directory
        property_pdfs = []
        property_folder = get_property_folder(GAS_SAFETY_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    if os.path.exists(file_path):
                        # Get file modification time to find the most recent
                        mod_time = os.path.getmtime(file_path)
                        property_pdfs.append((file, file_path, mod_time))
        
        if property_pdfs:
            # Sort by modification time (most recent first)
            property_pdfs.sort(key=lambda x: x[2], reverse=True)
            most_recent_pdf = property_pdfs[0]
            pdf_path = most_recent_pdf[1]
            filename = most_recent_pdf[0]
            
            print(f"Debug: Found most recent PDF: {filename}")  # Debug line
            print(f"Debug: Path: {pdf_path}")  # Debug line
            
            try:
                # Try to open the most recent PDF
                if os.name == 'nt':  # Windows
                    os.startfile(pdf_path)
                else:  # Mac/Linux
                    import subprocess
                    subprocess.run(['xdg-open', pdf_path])
                messagebox.showinfo("Opening Current Certificate", f"Opening most recent certificate: {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to open PDF: {str(e)}\nPath: {pdf_path}")
        else:
            # Fallback to database path if no files found in directory
            prop = next((p for p in gas_safety_props if p["property_name"] == prop_name), None)
            if prop and prop.get("gas_safety_pdf_path"):
                pdf_path = prop["gas_safety_pdf_path"]
                print(f"Debug: Fallback to database path: {pdf_path}")  # Debug line
                
                if os.path.exists(pdf_path):
                    try:
                        if os.name == 'nt':  # Windows
                            os.startfile(pdf_path)
                        else:  # Mac/Linux
                            import subprocess
                            subprocess.run(['xdg-open', pdf_path])
                        messagebox.showinfo("Opening PDF", f"Opening: {os.path.basename(pdf_path)}")
                    except Exception as e:
                        messagebox.showerror("Error", f"Failed to open PDF: {str(e)}\nPath: {pdf_path}")
                else:
                    messagebox.showerror("File Not Found", f"No gas safety certificates found for {prop_name}.\n\nPlease check if certificates have been uploaded or try using 'View All Certificates History' to see available files.")
            else:
                messagebox.showerror("No Certificate", f"No gas safety certificate found for {prop_name}.\n\nPlease upload a certificate first or check 'View All Certificates History'.")
    
    def view_all_certificates_history():
        """Show all gas safety certificates for the selected property"""
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a property to view certificate history.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find all PDFs for this property in the property-specific gas safety directory
        property_pdfs = []
        property_folder = get_property_folder(GAS_SAFETY_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    property_pdfs.append((file, file_path))
        
        if not property_pdfs:
            messagebox.showinfo("No Certificates", f"No gas safety certificates found for {prop_name}")
            return
        
        # Create window to show all certificates
        cert_window = tk.Toplevel(root)
        cert_window.title(f"Gas Safety Certificate History - {prop_name}")
        cert_window.geometry("600x400")
        cert_window.configure(bg="black")
        
        tk.Label(cert_window, text=f"All Gas Safety Certificates - {prop_name}", 
                 font=("Arial", 12, "bold"), fg="orange", bg="black").pack(pady=10)
        
        # Create listbox for certificates
        listbox_frame = tk.Frame(cert_window, bg="black")
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        scrollbar = tk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        listbox = tk.Listbox(listbox_frame, yscrollcommand=scrollbar.set, 
                            bg="black", fg="orange", font=("Arial", 10))
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=listbox.yview)
        
        # Populate listbox
        for filename, filepath in property_pdfs:
            listbox.insert(tk.END, filename)
        
        def open_selected_cert():
            selection = listbox.curselection()
            if selection:
                filename, filepath = property_pdfs[selection[0]]
                try:
                    if os.name == 'nt':  # Windows
                        os.startfile(filepath)
                    else:  # Mac/Linux
                        import subprocess
                        subprocess.run(['xdg-open', filepath])
                    messagebox.showinfo("Opening PDF", f"Opening: {filename}")
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to open PDF: {str(e)}")
            else:
                messagebox.showwarning("No Selection", "Please select a certificate to open.")
        
        # Buttons
        button_frame = tk.Frame(cert_window, bg="black")
        button_frame.pack(pady=10)
        
        tk.Button(button_frame, text="Open Selected Certificate", bg="orange", fg="black", 
                  command=open_selected_cert).pack(side=tk.LEFT, padx=10)
        tk.Button(button_frame, text="Close", bg="gray", fg="white", 
                  command=cert_window.destroy).pack(side=tk.LEFT, padx=10)

    window_gas = tk.Toplevel(root)
    window_gas.title("Gas Safety Certificates")
    window_gas.geometry("800x500")
    window_gas.configure(bg="black")

    # Create frame for buttons
    button_frame = tk.Frame(window_gas, bg="black")
    button_frame.pack(pady=10)

    tk.Button(button_frame, text="Send Certificate", bg="orange", fg="black", command=send_selected_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="📄 View Latest Certificate", bg="orange", fg="black", font=("Arial", 9, "bold"), command=view_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="📋 View All Certificates History", bg="#00BFFF", fg="black", font=("Arial", 9, "bold"), command=view_all_certificates_history).pack(side=tk.LEFT, padx=5)

    # Create treeview with scrollbar
    tree_frame = tk.Frame(window_gas)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    cols = ("Property", "Tenant", "Landlord", "Expiry Date", "Status", "Days Until Expiry")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=15)
    
    for col in cols:
        tree.heading(col, text=col)
    
    tree.column("Property", width=130)
    tree.column("Tenant", width=120)
    tree.column("Landlord", width=120)
    tree.column("Expiry Date", width=100)
    tree.column("Status", width=100)
    tree.column("Days Until Expiry", width=120)
    
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)

    # Style the treeview
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="orange", fieldbackground="black", font=("Arial", 9))
    style.configure("Treeview.Heading", background="orange", foreground="black", font=("Arial", 9, "bold"))
    style.map("Treeview", background=[("selected", "orange")], foreground=[("selected", "black")])

    # Populate the treeview
    today = datetime.today().date()
    for p in gas_safety_props:
        expiry_date = p.get("gas_safety_expiry")
        if isinstance(expiry_date, datetime):
            expiry_date_obj = expiry_date.date()
            days_until_expiry = (expiry_date_obj - today).days
            
            if days_until_expiry < 0:
                status = "EXPIRED"
                status_color = "red"
            elif days_until_expiry <= 30:
                status = "DUE SOON"
                status_color = "orange"
            else:
                status = "VALID"
                status_color = "green"
            
            tree.insert("", "end", values=(
                p["property_name"],
                p["tenant"],
                p["landlord_name"],
                expiry_date.strftime("%d/%m/%Y"),
                status,
                str(days_until_expiry)
            ))

def help_documentation_window():
    window = tk.Toplevel(root)
    window.title("Help & Documentation")
    window.geometry("900x650")
    window.configure(bg="black")
    register_window("help_docs", window)

    # Header
    tk.Label(window, text="📖 Tanzys Property Manager — Beginner Guide",
             font=("Segoe UI", 14, "bold"), fg="#FF6B35", bg="black").pack(pady=10)

    # Scrollable text area
    frame = tk.Frame(window, bg="black")
    frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scrollbar = tk.Scrollbar(frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    text = tk.Text(frame, wrap=tk.WORD, bg="black", fg="white", insertbackground="white",
                   font=("Segoe UI", 10), padx=12, pady=12, yscrollcommand=scrollbar.set)
    text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=text.yview)

    def add_section(title, body):
        text.insert(tk.END, title + "\n", ("h1",))
        text.insert(tk.END, body + "\n\n")

    # Styles
    text.tag_config("h1", foreground="#FFD700", font=("Segoe UI", 12, "bold"))
    text.tag_config("bullet", lmargin1=25, lmargin2=45)
    text.tag_config("code", foreground="#00BFFF")
    text.tag_config("warning", foreground="#FF6B35")

    add_section("🚀 Quick Start",
                "1) Log in.\n"
                "2) Add your first property.\n"
                "3) Log a payment when a tenant pays.\n"
                "4) View Due/Overdue Rents to see who’s behind.\n"
                "5) Use Arrears Ledger to see monthly breakdown of part-payments.")

    add_section("🏠 Add a Property",
                "- From the main menu, click ‘Property Management’ → ‘Add New Property’.\n"
                "- Required: Property Name, Tenant, Rent Amount, Next Rent Due, Landlord Name, Commission.\n"
                "- Optional: Landlord Email, Gas/Electrical certs, meter readings, council tax ref.\n"
                "- Date format: DD/MM/YYYY (e.g., 05/10/2025).\n"
                "- Click ‘Save Property’.")

    add_section("✏️ Edit a Property",
                "- Click ‘Property Management’ → ‘Edit Property’.\n"
                "- Select a property, make changes, and click ‘Save Changes’.\n"
                "- You can update certificate files and dates here.")

    add_section("💳 Log a Payment",
                "- Click ‘Payment Management’ → ‘Log Payment’.\n"
                "- Enter Amount and Date, set Paid to ‘Yes’ if payment is received.\n"
                "- The system allocates payment to: (1) oldest open arrears, (2) current due month, then future months.\n"
                "- If payment is smaller than rent, it records the partial amount for that month and leaves a balance.")

    add_section("📉 Arrears Ledger (Monthly)",
                "- Click ‘Payment Management’ → ‘Arrears Ledger’.\n"
                "- See each month’s Rent, Paid, Balance, Status per property.\n"
                "- Fully paid months show ‘Settled’; partials remain ‘Open’.\n"
                "- ‘Total Outstanding’ is the sum of all open balances.")

    add_section("📋 View/Overdue Rents",
                "- Click ‘Property Management’ → ‘View Due/Overdue Rents’.\n"
                "- Shows who is due now or overdue based on Next Rent Due.\n"
                "- Due date only moves forward when a month is fully paid.")

    add_section("📄 Generate Rent Statement",
                "- Click ‘Payment Management’ → ‘Generate Rent Statement’.\n"
                "- Choose a property and date range to create a PDF statement.\n"
                "- You can email statements if Email Configuration is set up.")

    add_section("🔥 Gas & ⚡ Electrical Certificates",
                "- Use the Gas/Electrical sections to record expiry dates and upload PDFs.\n"
                "- ‘Due’ lists show upcoming expiries; ‘Update’ sets next expiry automatically.")

    add_section("📧 Email Configuration",
                "- Go to ‘System Settings’ → ‘Email Configuration’.\n"
                "- Use an Outlook/Hotmail/Live email with an App Password (see in-app instructions).\n"
                "- Required for sending PDFs via email.")

    add_section("❓ FAQ",
                "Q: Tenant pays less than rent — what happens?\n"
                "A: The partial amount is assigned to the correct month in the Arrears Ledger. The balance stays Open until fully paid. Only then the due date moves forward.\n\n"
                "Q: Can I keep track of credit?\n"
                "A: Overpayments automatically become credit and will be applied to future arrears/months.\n\n"
                "Q: What date format should I use?\n"
                "A: DD/MM/YYYY (for example, 05/10/2025).\n\n"
                "Q: How do I back up my data?\n"
                "A: Your CSV files are in the same folder as the app (rent_properties.csv, rent_payments.csv, arrears_ledger.csv). Copy them periodically to a safe place.")

    add_section("🛟 Need Help?",
                "- Support: +447368417555\n"
                "- Tip: Keep your data backed up.\n"
                "- The Help window content is printable: copy-paste to a document if needed.")

    # Final note
    text.insert(tk.END, "This guide is designed to be beginner-friendly and step-by-step.\n")

    text.config(state=tk.DISABLED)
    return window

def update_gas_safety_window(selected_property=None):
    """Quick update window for gas safety certificate completion"""
    props = load_properties()
    
    # If a property is pre-selected, filter to show only that one
    if selected_property:
        available_props = [p for p in props if p["property_name"] == selected_property]
    else:
        available_props = [p for p in props if p.get("gas_safety_expiry") or not p.get("gas_safety_expiry")]
    
    if not available_props:
        messagebox.showwarning("No Properties", "No properties available for gas safety update.")
        return

    def upload_new_certificate():
        file_path = filedialog.askopenfilename(
            title="Select New Gas Safety Certificate PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Copy PDF to property-specific subfolder
            import shutil
            property_name = combo_property.get()
            property_folder = get_property_folder(GAS_SAFETY_DIR, property_name)
            filename = f"GasSafety_{datetime.today().strftime('%Y%m%d')}.pdf"
            dest_path = os.path.join(property_folder, filename)
            try:
                shutil.copy2(file_path, dest_path)
                entry_pdf_path.delete(0, tk.END)
                entry_pdf_path.insert(0, dest_path)
                messagebox.showinfo("Success", f"New certificate uploaded: {filename}\nLocation: {property_folder}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy PDF: {str(e)}")
    
    def save_gas_safety_update():
        property_name = combo_property.get()
        completion_date_str = entry_completion_date.get().strip()
        new_pdf_path = entry_pdf_path.get().strip()
        
        if not property_name or not completion_date_str:
            messagebox.showerror("Error", "Please select property and enter completion date.")
            return
        
        try:
            # Parse completion date
            completion_date = parse_date(completion_date_str)
            # Calculate next expiry (1 year from completion)
            next_expiry = add_months(completion_date, 12)
            
            # Update the property
            all_props = load_properties()
            for prop in all_props:
                if prop["property_name"] == property_name:
                    prop["gas_safety_expiry"] = next_expiry
                    if new_pdf_path:
                        prop["gas_safety_pdf_path"] = new_pdf_path
                    break
            
            save_properties_all(all_props)
            
            messagebox.showinfo("Success", 
                f"Gas safety certificate updated for {property_name}!\n\n" +
                f"Completion Date: {completion_date.strftime('%d/%m/%Y')}\n" +
                f"Next Expiry: {next_expiry.strftime('%d/%m/%Y')}")
            
            update_window.destroy()
            
        except ValueError:
            messagebox.showerror("Error", "Please check the date format (DD/MM/YYYY).")
            return
    
    def load_property_details(event=None):
        selected_prop_name = combo_property.get()
        prop = next((p for p in available_props if p["property_name"] == selected_prop_name), None)
        if prop:
            # Show current expiry date
            current_expiry = prop.get("gas_safety_expiry")
            if current_expiry and isinstance(current_expiry, datetime):
                label_current_expiry.config(text=f"Current Expiry: {current_expiry.strftime('%d/%m/%Y')}")
            else:
                label_current_expiry.config(text="Current Expiry: Not Set")
            
            # Show current PDF path
            current_pdf = prop.get("gas_safety_pdf_path", "")
            if current_pdf:
                entry_pdf_path.delete(0, tk.END)
                entry_pdf_path.insert(0, current_pdf)
    
    update_window = tk.Toplevel(root)
    update_window.title("Update Gas Safety Certificate")
    update_window.geometry("500x400")
    update_window.configure(bg="black")
    
    # Header
    tk.Label(update_window, text="✅ Update Gas Safety Certificate", 
             font=("Arial", 14, "bold"), fg="#00FF00", bg="black").pack(pady=10)
    
    # Property selection
    tk.Label(update_window, text="Select Property:", fg="orange", bg="black", font=("Arial", 10)).pack(pady=5)
    combo_property = ttk.Combobox(update_window, values=[p["property_name"] for p in available_props], width=40)
    if selected_property:
        combo_property.set(selected_property)
    combo_property.pack(pady=5)
    combo_property.bind("<<ComboboxSelected>>", load_property_details)
    
    # Current expiry display
    label_current_expiry = tk.Label(update_window, text="Current Expiry: Select a property", 
                                    fg="yellow", bg="black", font=("Arial", 10))
    label_current_expiry.pack(pady=5)
    
    # Completion date
    tk.Label(update_window, text="Gas Safety Completion Date (DD/MM/YYYY):", 
             fg="orange", bg="black", font=("Arial", 10)).pack(pady=(15,5))
    entry_completion_date = tk.Entry(update_window, width=20, font=("Arial", 12))
    entry_completion_date.insert(0, datetime.today().strftime("%d/%m/%Y"))  # Default to today
    entry_completion_date.pack(pady=5)
    
    # PDF upload section
    tk.Label(update_window, text="New Gas Safety Certificate PDF (Optional):", 
             fg="orange", bg="black", font=("Arial", 10)).pack(pady=(15,5))
    
    pdf_frame = tk.Frame(update_window, bg="black")
    pdf_frame.pack(pady=5)
    entry_pdf_path = tk.Entry(pdf_frame, width=35, state="readonly")
    entry_pdf_path.pack(side=tk.LEFT, padx=(0,5))
    tk.Button(pdf_frame, text="Browse", bg="#00FF00", fg="black", 
              command=upload_new_certificate).pack(side=tk.LEFT)
    
    # Info text
    info_text = "Note: New expiry date will be automatically set to 1 year from completion date."
    tk.Label(update_window, text=info_text, fg="gray", bg="black", 
             font=("Arial", 8), wraplength=450).pack(pady=10)
    
    # Buttons
    button_frame = tk.Frame(update_window, bg="black")
    button_frame.pack(pady=20)
    
    tk.Button(button_frame, text="✅ Update Certificate", bg="#00FF00", fg="black", 
              font=("Arial", 11, "bold"), width=18, height=2,
              command=save_gas_safety_update).pack(side=tk.LEFT, padx=10)
    
    tk.Button(button_frame, text="Cancel", bg="gray", fg="white", 
              font=("Arial", 11), width=10, height=2,
              command=update_window.destroy).pack(side=tk.LEFT, padx=10)
    
    # Load initial property details if pre-selected
    if selected_property:
        load_property_details()

def view_due_gas_safety_window():
    """View gas safety certificates due within 30 days"""
    props = load_properties()
    today = datetime.today().date()
    
    due_props = []
    for p in props:
        expiry_date = p.get("gas_safety_expiry")
        if expiry_date and isinstance(expiry_date, datetime):
            days_until_expiry = (expiry_date.date() - today).days
            if days_until_expiry <= 30:  # Due within 30 days or expired
                due_props.append((p, days_until_expiry))
    
    if not due_props:
        messagebox.showinfo("No Due Certificates", "No gas safety certificates are due for renewal within 30 days.")
        return

    def send_selected_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to send.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find the property
        prop = next((p[0] for p in due_props if p[0]["property_name"] == prop_name), None)
        if not prop:
            messagebox.showerror("Error", "Property not found.")
            return
        
        # First try to find the most recent PDF file in the property-specific gas safety directory
        property_pdfs = []
        property_folder = get_property_folder(GAS_SAFETY_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    if os.path.exists(file_path):
                        # Get file modification time to find the most recent
                        mod_time = os.path.getmtime(file_path)
                        property_pdfs.append((file, file_path, mod_time))
        
        if property_pdfs:
            # Sort by modification time (most recent first)
            property_pdfs.sort(key=lambda x: x[2], reverse=True)
            most_recent_pdf = property_pdfs[0]
            pdf_path = most_recent_pdf[1]
            filename = most_recent_pdf[0]
            
            print(f"Debug: Sending most recent PDF: {filename}")  # Debug line
            print(f"Debug: Path: {pdf_path}")  # Debug line
            
            # Send the most recent certificate
            send_gas_safety_email(prop, pdf_path)
        else:
            # Fallback to database path if no files found in directory
            if prop.get("gas_safety_pdf_path") and os.path.exists(prop["gas_safety_pdf_path"]):
                send_gas_safety_email(prop, prop["gas_safety_pdf_path"])
            else:
                messagebox.showerror("No Certificate Found", f"No gas safety certificate found for {prop_name}.\n\nThis property needs a gas safety certificate uploaded before it can be sent.")
    
    def update_selected_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to update.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Close current window and open update window with pre-selected property
        window_due_gas.destroy()
        update_gas_safety_window(prop_name)
    
    def refresh_due_list():
        # Refresh the list after updates
        window_due_gas.destroy()
        view_due_gas_safety_window()

    window_due_gas = tk.Toplevel(root)
    window_due_gas.title("Due Gas Safety Certificates")
    window_due_gas.geometry("900x450")
    window_due_gas.configure(bg="black")
    
    # Warning header
    warning_frame = tk.Frame(window_due_gas, bg="red")
    warning_frame.pack(fill=tk.X, pady=(0,10))
    tk.Label(warning_frame, text="⚠️ GAS SAFETY CERTIFICATES DUE FOR RENEWAL ⚠️", 
             font=("Arial", 12, "bold"), fg="white", bg="red").pack(pady=5)

    # Create frame for buttons
    button_frame = tk.Frame(window_due_gas, bg="black")
    button_frame.pack(pady=5)

    tk.Button(button_frame, text="Send Certificate", bg="orange", fg="black", command=send_selected_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="✅ Update Certificate", bg="#00FF00", fg="black", font=("Arial", 10, "bold"), command=update_selected_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Refresh List", bg="gray", fg="white", command=refresh_due_list).pack(side=tk.LEFT, padx=5)

    # Create treeview with scrollbar
    tree_frame = tk.Frame(window_due_gas)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    cols = ("Property", "Tenant", "Landlord", "Email", "Expiry Date", "Status", "Days Until Expiry")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=12)
    
    for col in cols:
        tree.heading(col, text=col)
    
    tree.column("Property", width=120)
    tree.column("Tenant", width=100)
    tree.column("Landlord", width=100)
    tree.column("Email", width=150)
    tree.column("Expiry Date", width=90)
    tree.column("Status", width=80)
    tree.column("Days Until Expiry", width=100)
    
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)

    # Style the treeview
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="white", fieldbackground="black", font=("Arial", 9))
    style.configure("Treeview.Heading", background="red", foreground="white", font=("Arial", 9, "bold"))
    style.map("Treeview", background=[("selected", "red")], foreground=[("selected", "white")])

    # Populate the treeview
    for prop, days_until_expiry in due_props:
        expiry_date = prop.get("gas_safety_expiry")
        
        if days_until_expiry < 0:
            status = "EXPIRED"
        elif days_until_expiry <= 7:
            status = "URGENT"
        elif days_until_expiry <= 30:
            status = "DUE SOON"
        else:
            status = "VALID"
        
        tree.insert("", "end", values=(
            prop["property_name"],
            prop["tenant"],
            prop["landlord_name"],
            prop.get("landlord_email", ""),
            expiry_date.strftime("%d/%m/%Y"),
            status,
            str(days_until_expiry)
            ))

# --- ELECTRICAL CERTIFICATE MANAGEMENT --- #
def send_elec_cert_email(prop, pdf_path):
    """Send electrical certificate to landlord"""
    landlord_email = prop.get("landlord_email", "").strip()
    if not landlord_email:
        messagebox.showerror("No Email", "No email address found for this landlord.")
        return False
        
    if not os.path.exists(pdf_path):
        messagebox.showerror("File Not Found", "Electrical certificate PDF not found.")
        return False
        
    # Create email content
    expiry_date = prop.get("elec_cert_expiry", "")
    expiry_str = ""
    if expiry_date and isinstance(expiry_date, datetime):
        expiry_str = expiry_date.strftime("%d/%m/%Y")
        
    subject = f"Electrical Certificate - {prop['property_name']}"
    
    body = f"""Dear {prop['landlord_name']},

Please find attached the Electrical Certificate for your property: {prop['property_name']}

{f"Certificate Expiry Date: {expiry_str}" if expiry_str else ""}

Please ensure the certificate is renewed before expiry to maintain compliance with electrical safety regulations.

If you have any questions, please don't hesitate to contact us.

Best regards,
Tanzys Properties LTD

---
This email was generated automatically by Tanzys Rent Management System
Software created by Unseen elementz - For support message +447368417555"""

    # Send the email
    if send_email_with_pdf(landlord_email, subject, body, pdf_path, prop['landlord_name']):
        messagebox.showinfo("Email Sent", f"Electrical certificate successfully sent to {landlord_email}")
        return True
    else:
        messagebox.showinfo("Email Failed", "Electrical certificate could not be sent. Please check your email configuration.")
        return False

def view_all_elec_cert_window():
    """View all electrical certificates with expiry dates"""
    props = load_properties()
    elec_cert_props = [p for p in props if p.get("elec_cert_expiry")]
    
    if not elec_cert_props:
        messagebox.showwarning("No Electrical Certificates", "No properties have electrical certificates recorded.")
        return

    def send_selected_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to send.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find the property for landlord info
        prop = next((p for p in elec_cert_props if p["property_name"] == prop_name), None)
        if not prop:
            messagebox.showerror("Error", "Property not found.")
            return
        
        # First try to find the most recent PDF file in the property-specific electrical certificate directory
        property_pdfs = []
        property_folder = get_property_folder(ELEC_CERT_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    if os.path.exists(file_path):
                        # Get file modification time to find the most recent
                        mod_time = os.path.getmtime(file_path)
                        property_pdfs.append((file, file_path, mod_time))
        
        if property_pdfs:
            # Sort by modification time (most recent first)
            property_pdfs.sort(key=lambda x: x[2], reverse=True)
            most_recent_pdf = property_pdfs[0]
            pdf_path = most_recent_pdf[1]
            filename = most_recent_pdf[0]
            
            print(f"Debug: Sending most recent electrical PDF: {filename}")  # Debug line
            print(f"Debug: Path: {pdf_path}")  # Debug line
            
            # Send the most recent certificate
            send_elec_cert_email(prop, pdf_path)
        else:
            # Fallback to database path if no files found in directory
            if prop.get("elec_cert_pdf_path") and os.path.exists(prop["elec_cert_pdf_path"]):
                send_elec_cert_email(prop, prop["elec_cert_pdf_path"])
            else:
                messagebox.showerror("No Certificate Found", f"No electrical certificate found for {prop_name}.\n\nPlease upload a certificate first using the property management section.")

    def view_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to view.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # First try to find the most recent PDF file in the property-specific electrical certificate directory
        property_pdfs = []
        property_folder = get_property_folder(ELEC_CERT_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    if os.path.exists(file_path):
                        # Get file modification time to find the most recent
                        mod_time = os.path.getmtime(file_path)
                        property_pdfs.append((file, file_path, mod_time))
        
        if property_pdfs:
            # Sort by modification time (most recent first)
            property_pdfs.sort(key=lambda x: x[2], reverse=True)
            most_recent_pdf = property_pdfs[0]
            pdf_path = most_recent_pdf[1]
            filename = most_recent_pdf[0]
            
            print(f"Debug: Found most recent electrical PDF: {filename}")  # Debug line
            print(f"Debug: Path: {pdf_path}")  # Debug line
            
            try:
                # Try to open the most recent PDF
                if os.name == 'nt':  # Windows
                    os.startfile(pdf_path)
                else:  # Mac/Linux
                    import subprocess
                    subprocess.run(['xdg-open', pdf_path])
                messagebox.showinfo("Opening Current Certificate", f"Opening most recent certificate: {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to open PDF: {str(e)}\nPath: {pdf_path}")
        else:
            # Fallback to database path if no files found in directory
            prop = next((p for p in elec_cert_props if p["property_name"] == prop_name), None)
            if prop and prop.get("elec_cert_pdf_path"):
                pdf_path = prop["elec_cert_pdf_path"]
                print(f"Debug: Fallback to database path: {pdf_path}")  # Debug line
                
                if os.path.exists(pdf_path):
                    try:
                        if os.name == 'nt':  # Windows
                            os.startfile(pdf_path)
                        else:  # Mac/Linux
                            import subprocess
                            subprocess.run(['xdg-open', pdf_path])
                        messagebox.showinfo("Opening PDF", f"Opening: {os.path.basename(pdf_path)}")
                    except Exception as e:
                        messagebox.showerror("Error", f"Failed to open PDF: {str(e)}\nPath: {pdf_path}")
                else:
                    messagebox.showerror("File Not Found", f"No electrical certificates found for {prop_name}.\n\nPlease check if certificates have been uploaded or try using 'View All Certificates History' to see available files.")
            else:
                messagebox.showerror("No Certificate", f"No electrical certificate found for {prop_name}.\n\nPlease upload a certificate first or check 'View All Certificates History'.")
    
    def view_all_certificates_history():
        """Show all electrical certificates for the selected property"""
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a property to view certificate history.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find all PDFs for this property in the property-specific electrical certificate directory
        property_pdfs = []
        property_folder = get_property_folder(ELEC_CERT_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    property_pdfs.append((file, file_path))
        
        if not property_pdfs:
            messagebox.showinfo("No Certificates", f"No electrical certificates found for {prop_name}")
            return
        
        # Create window to show all certificates
        cert_window = tk.Toplevel(root)
        cert_window.title(f"Electrical Certificate History - {prop_name}")
        cert_window.geometry("600x400")
        cert_window.configure(bg="black")
        
        tk.Label(cert_window, text=f"All Electrical Certificates - {prop_name}", 
                 font=("Arial", 12, "bold"), fg="#00BFFF", bg="black").pack(pady=10)
        
        # Create listbox for certificates
        listbox_frame = tk.Frame(cert_window, bg="black")
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        scrollbar = tk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        listbox = tk.Listbox(listbox_frame, yscrollcommand=scrollbar.set, 
                            bg="black", fg="#00BFFF", font=("Arial", 10))
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=listbox.yview)
        
        # Populate listbox
        for filename, filepath in property_pdfs:
            listbox.insert(tk.END, filename)
        
        def open_selected_cert():
            selection = listbox.curselection()
            if selection:
                filename, filepath = property_pdfs[selection[0]]
                try:
                    if os.name == 'nt':  # Windows
                        os.startfile(filepath)
                    else:  # Mac/Linux
                        import subprocess
                        subprocess.run(['xdg-open', filepath])
                    messagebox.showinfo("Opening PDF", f"Opening: {filename}")
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to open PDF: {str(e)}")
            else:
                messagebox.showwarning("No Selection", "Please select a certificate to open.")
        
        # Buttons
        button_frame = tk.Frame(cert_window, bg="black")
        button_frame.pack(pady=10)
        
        tk.Button(button_frame, text="Open Selected Certificate", bg="#00BFFF", fg="black", 
                  command=open_selected_cert).pack(side=tk.LEFT, padx=10)
        tk.Button(button_frame, text="Close", bg="gray", fg="white", 
                  command=cert_window.destroy).pack(side=tk.LEFT, padx=10)

    window_elec = tk.Toplevel(root)
    window_elec.title("Electrical Certificates")
    window_elec.geometry("800x500")
    window_elec.configure(bg="black")

    # Create frame for buttons
    button_frame = tk.Frame(window_elec, bg="black")
    button_frame.pack(pady=10)

    tk.Button(button_frame, text="Send Certificate", bg="#00BFFF", fg="black", command=send_selected_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="📄 View Latest Certificate", bg="#00BFFF", fg="black", font=("Arial", 9, "bold"), command=view_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="📋 View All Certificates History", bg="#FFD700", fg="black", font=("Arial", 9, "bold"), command=view_all_certificates_history).pack(side=tk.LEFT, padx=5)

    # Create treeview with scrollbar
    tree_frame = tk.Frame(window_elec)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    cols = ("Property", "Tenant", "Landlord", "Expiry Date", "Status", "Days Until Expiry")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=15)
    
    for col in cols:
        tree.heading(col, text=col)
    
    tree.column("Property", width=130)
    tree.column("Tenant", width=120)
    tree.column("Landlord", width=120)
    tree.column("Expiry Date", width=100)
    tree.column("Status", width=100)
    tree.column("Days Until Expiry", width=120)
    
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)

    # Style the treeview
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="#00BFFF", fieldbackground="black", font=("Arial", 9))
    style.configure("Treeview.Heading", background="#00BFFF", foreground="black", font=("Arial", 9, "bold"))
    style.map("Treeview", background=[("selected", "#00BFFF")], foreground=[("selected", "black")])

    # Populate the treeview
    today = datetime.today().date()
    for p in elec_cert_props:
        expiry_date = p.get("elec_cert_expiry")
        if isinstance(expiry_date, datetime):
            expiry_date_obj = expiry_date.date()
            days_until_expiry = (expiry_date_obj - today).days
            
            if days_until_expiry < 0:
                status = "EXPIRED"
                status_color = "red"
            elif days_until_expiry <= 60:  # 60 days for electrical (3-year certs)
                status = "DUE SOON"
                status_color = "orange"
            else:
                status = "VALID"
                status_color = "green"
            
            tree.insert("", "end", values=(
                p["property_name"],
                p["tenant"],
                p["landlord_name"],
                expiry_date.strftime("%d/%m/%Y"),
                status,
                str(days_until_expiry)
            ))

def update_elec_cert_window(selected_property=None):
    """Quick update window for electrical certificate completion (3-year renewal)"""
    props = load_properties()
    
    # If a property is pre-selected, filter to show only that one
    if selected_property:
        available_props = [p for p in props if p["property_name"] == selected_property]
    else:
        available_props = [p for p in props if p.get("elec_cert_expiry") or not p.get("elec_cert_expiry")]
    
    if not available_props:
        messagebox.showwarning("No Properties", "No properties available for electrical certificate update.")
        return

    def upload_new_certificate():
        file_path = filedialog.askopenfilename(
            title="Select New Electrical Certificate PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Copy PDF to property-specific subfolder
            import shutil
            property_name = combo_property.get()
            property_folder = get_property_folder(ELEC_CERT_DIR, property_name)
            filename = f"Electrical_{datetime.today().strftime('%Y%m%d')}.pdf"
            dest_path = os.path.join(property_folder, filename)
            try:
                shutil.copy2(file_path, dest_path)
                entry_pdf_path.delete(0, tk.END)
                entry_pdf_path.insert(0, dest_path)
                messagebox.showinfo("Success", f"New certificate uploaded: {filename}\nLocation: {property_folder}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy PDF: {str(e)}")
    
    def save_elec_cert_update():
        property_name = combo_property.get()
        completion_date_str = entry_completion_date.get().strip()
        new_pdf_path = entry_pdf_path.get().strip()
        
        if not property_name or not completion_date_str:
            messagebox.showerror("Error", "Please select property and enter completion date.")
            return
        
        try:
            # Parse completion date
            completion_date = parse_date(completion_date_str)
            # Calculate next expiry (3 years from completion)
            next_expiry = add_months(completion_date, 36)  # 36 months = 3 years
            
            # Update the property
            all_props = load_properties()
            for prop in all_props:
                if prop["property_name"] == property_name:
                    prop["elec_cert_expiry"] = next_expiry
                    if new_pdf_path:
                        prop["elec_cert_pdf_path"] = new_pdf_path
                    break
            
            save_properties_all(all_props)
            
            messagebox.showinfo("Success", 
                f"Electrical certificate updated for {property_name}!\n\n" +
                f"Completion Date: {completion_date.strftime('%d/%m/%Y')}\n" +
                f"Next Expiry: {next_expiry.strftime('%d/%m/%Y')} (3 years)")
            
            update_window.destroy()
            
        except ValueError:
            messagebox.showerror("Error", "Please check the date format (DD/MM/YYYY).")
            return
    
    def load_property_details(event=None):
        selected_prop_name = combo_property.get()
        prop = next((p for p in available_props if p["property_name"] == selected_prop_name), None)
        if prop:
            # Show current expiry date
            current_expiry = prop.get("elec_cert_expiry")
            if current_expiry and isinstance(current_expiry, datetime):
                label_current_expiry.config(text=f"Current Expiry: {current_expiry.strftime('%d/%m/%Y')}")
            else:
                label_current_expiry.config(text="Current Expiry: Not Set")
            
            # Show current PDF path
            current_pdf = prop.get("elec_cert_pdf_path", "")
            if current_pdf:
                entry_pdf_path.delete(0, tk.END)
                entry_pdf_path.insert(0, current_pdf)
    
    update_window = tk.Toplevel(root)
    update_window.title("Update Electrical Certificate")
    update_window.geometry("520x450")
    update_window.configure(bg="black")
    
    # Header
    tk.Label(update_window, text="⚡ Update Electrical Certificate", 
             font=("Arial", 14, "bold"), fg="#00BFFF", bg="black").pack(pady=10)
    
    # Property selection
    tk.Label(update_window, text="Select Property:", fg="#00BFFF", bg="black", font=("Arial", 10)).pack(pady=5)
    combo_property = ttk.Combobox(update_window, values=[p["property_name"] for p in available_props], width=40)
    if selected_property:
        combo_property.set(selected_property)
    combo_property.pack(pady=5)
    combo_property.bind("<<ComboboxSelected>>", load_property_details)
    
    # Current expiry display
    label_current_expiry = tk.Label(update_window, text="Current Expiry: Select a property", 
                                    fg="yellow", bg="black", font=("Arial", 10))
    label_current_expiry.pack(pady=5)
    
    # Completion date
    tk.Label(update_window, text="Electrical Certificate Completion Date (DD/MM/YYYY):", 
             fg="#00BFFF", bg="black", font=("Arial", 10)).pack(pady=(15,5))
    entry_completion_date = tk.Entry(update_window, width=20, font=("Arial", 12))
    entry_completion_date.insert(0, datetime.today().strftime("%d/%m/%Y"))  # Default to today
    entry_completion_date.pack(pady=5)
    
    # PDF upload section
    tk.Label(update_window, text="New Electrical Certificate PDF (Optional):", 
             fg="#00BFFF", bg="black", font=("Arial", 10)).pack(pady=(15,5))
    
    pdf_frame = tk.Frame(update_window, bg="black")
    pdf_frame.pack(pady=5)
    entry_pdf_path = tk.Entry(pdf_frame, width=35, state="readonly")
    entry_pdf_path.pack(side=tk.LEFT, padx=(0,5))
    tk.Button(pdf_frame, text="Browse", bg="#00BFFF", fg="black", 
              command=upload_new_certificate).pack(side=tk.LEFT)
    
    # Info text
    info_text = "Note: New expiry date will be automatically set to 3 years from completion date."
    tk.Label(update_window, text=info_text, fg="gray", bg="black", 
             font=("Arial", 8), wraplength=500).pack(pady=10)
    
    # Buttons
    button_frame = tk.Frame(update_window, bg="black")
    button_frame.pack(pady=20)
    
    tk.Button(button_frame, text="⚡ Update Certificate", bg="#00BFFF", fg="black", 
              font=("Arial", 11, "bold"), width=18, height=2,
              command=save_elec_cert_update).pack(side=tk.LEFT, padx=10)
    
    tk.Button(button_frame, text="Cancel", bg="gray", fg="white", 
              font=("Arial", 11), width=10, height=2,
              command=update_window.destroy).pack(side=tk.LEFT, padx=10)
    
    # Load initial property details if pre-selected
    if selected_property:
        load_property_details()

def view_due_elec_cert_window():
    """View electrical certificates due within 60 days (since they're 3-year certificates)"""
    props = load_properties()
    today = datetime.today().date()
    
    due_props = []
    for p in props:
        expiry_date = p.get("elec_cert_expiry")
        if expiry_date and isinstance(expiry_date, datetime):
            days_until_expiry = (expiry_date.date() - today).days
            if days_until_expiry <= 60:  # Due within 60 days or expired
                due_props.append((p, days_until_expiry))
    
    if not due_props:
        messagebox.showinfo("No Due Certificates", "No electrical certificates are due for renewal within 60 days.")
        return

    def send_selected_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to send.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find the property
        prop = next((p[0] for p in due_props if p[0]["property_name"] == prop_name), None)
        if not prop:
            messagebox.showerror("Error", "Property not found.")
            return
        
        # First try to find the most recent PDF file in the property-specific electrical certificate directory
        property_pdfs = []
        property_folder = get_property_folder(ELEC_CERT_DIR, prop_name, create_if_missing=False)
        if os.path.exists(property_folder):
            for file in os.listdir(property_folder):
                if file.lower().endswith('.pdf'):
                    file_path = os.path.join(property_folder, file)
                    if os.path.exists(file_path):
                        # Get file modification time to find the most recent
                        mod_time = os.path.getmtime(file_path)
                        property_pdfs.append((file, file_path, mod_time))
        
        if property_pdfs:
            # Sort by modification time (most recent first)
            property_pdfs.sort(key=lambda x: x[2], reverse=True)
            most_recent_pdf = property_pdfs[0]
            pdf_path = most_recent_pdf[1]
            filename = most_recent_pdf[0]
            
            print(f"Debug: Sending most recent electrical PDF: {filename}")  # Debug line
            print(f"Debug: Path: {pdf_path}")  # Debug line
            
            # Send the most recent certificate
            send_elec_cert_email(prop, pdf_path)
        else:
            # Fallback to database path if no files found in directory
            if prop.get("elec_cert_pdf_path") and os.path.exists(prop["elec_cert_pdf_path"]):
                send_elec_cert_email(prop, prop["elec_cert_pdf_path"])
            else:
                messagebox.showerror("No Certificate Found", f"No electrical certificate found for {prop_name}.\n\nThis property needs an electrical certificate uploaded before it can be sent.")
    
    def update_selected_certificate():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a certificate to update.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Close current window and open update window with pre-selected property
        window_due_elec.destroy()
        update_elec_cert_window(prop_name)
    
    def refresh_due_list():
        # Refresh the list after updates
        window_due_elec.destroy()
        view_due_elec_cert_window()

    window_due_elec = tk.Toplevel(root)
    window_due_elec.title("Due Electrical Certificates")
    window_due_elec.geometry("900x450")
    window_due_elec.configure(bg="black")
    
    # Warning header
    warning_frame = tk.Frame(window_due_elec, bg="#FF6B35")
    warning_frame.pack(fill=tk.X, pady=(0,10))
    tk.Label(warning_frame, text="⚡ ELECTRICAL CERTIFICATES DUE FOR RENEWAL ⚡", 
             font=("Arial", 12, "bold"), fg="black", bg="#FF6B35").pack(pady=5)

    # Create frame for buttons
    button_frame = tk.Frame(window_due_elec, bg="black")
    button_frame.pack(pady=5)

    tk.Button(button_frame, text="Send Certificate", bg="#00BFFF", fg="black", command=send_selected_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="⚡ Update Certificate", bg="#FFD700", fg="black", font=("Arial", 10, "bold"), command=update_selected_certificate).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Refresh List", bg="gray", fg="white", command=refresh_due_list).pack(side=tk.LEFT, padx=5)

    # Create treeview with scrollbar
    tree_frame = tk.Frame(window_due_elec)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    cols = ("Property", "Tenant", "Landlord", "Email", "Expiry Date", "Status", "Days Until Expiry")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=12)
    
    for col in cols:
        tree.heading(col, text=col)
    
    tree.column("Property", width=120)
    tree.column("Tenant", width=100)
    tree.column("Landlord", width=100)
    tree.column("Email", width=150)
    tree.column("Expiry Date", width=90)
    tree.column("Status", width=80)
    tree.column("Days Until Expiry", width=100)
    
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)

    # Style the treeview
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="white", fieldbackground="black", font=("Arial", 9))
    style.configure("Treeview.Heading", background="#FF6B35", foreground="black", font=("Arial", 9, "bold"))
    style.map("Treeview", background=[("selected", "#FF6B35")], foreground=[("selected", "black")])

    # Populate the treeview
    for prop, days_until_expiry in due_props:
        expiry_date = prop.get("elec_cert_expiry")
        
        if days_until_expiry < 0:
            status = "EXPIRED"
        elif days_until_expiry <= 14:  # 2 weeks
            status = "URGENT"
        elif days_until_expiry <= 60:  # 60 days for electrical
            status = "DUE SOON"
        else:
            status = "VALID"
        
        tree.insert("", "end", values=(
            prop["property_name"],
            prop["tenant"],
            prop["landlord_name"],
            prop.get("landlord_email", ""),
            expiry_date.strftime("%d/%m/%Y"),
            status,
            str(days_until_expiry)
        ))

# --- VIEW PROPERTY DETAILS --- #
def view_property_details_window():
    """View detailed information for all properties including meter readings and council tax"""
    props = load_properties()
    if not props:
        messagebox.showwarning("No Properties", "Add a property first.")
        return

    def show_detailed_view():
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a property to view details.")
            return
        item = selected[0]
        prop_name = tree.item(item, "values")[0]
        
        # Find the property
        prop = next((p for p in props if p["property_name"] == prop_name), None)
        if not prop:
            messagebox.showerror("Error", "Property not found.")
            return
            
        # Create detailed view window
        detail_window = tk.Toplevel(root)
        detail_window.title(f"Property Details - {prop_name}")
        detail_window.geometry("600x700")
        detail_window.configure(bg="black")
        
        # Property name header
        tk.Label(detail_window, text=f"🏠 {prop_name}", 
                 font=("Arial", 16, "bold"), fg="orange", bg="black").pack(pady=10)
        
        # Create scrollable frame
        canvas = tk.Canvas(detail_window, bg="black")
        scrollbar = tk.Scrollbar(detail_window, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="black")
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Basic property info
        info_frame = tk.Frame(scrollable_frame, bg="black", relief=tk.RIDGE, bd=2)
        info_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(info_frame, text="📋 BASIC INFORMATION", 
                 font=("Arial", 12, "bold"), fg="orange", bg="black").pack(pady=5)
        
        basic_info = [
            ("👤 Tenant:", prop.get("tenant", "N/A")),
            ("💷 Rent Amount:", fmt_money(prop.get("rent_amount", 0))),
            ("📅 Next Due Date:", prop.get("rent_due_date", datetime.now()).strftime("%d/%m/%Y")),
            ("🏛️ Landlord:", prop.get("landlord_name", "N/A")),
            ("📧 Landlord Email:", prop.get("landlord_email", "N/A")),
            ("💰 Commission:", fmt_money(prop.get("commission_amount", 0)))
        ]
        
        for label, value in basic_info:
            info_row = tk.Frame(info_frame, bg="black")
            info_row.pack(fill=tk.X, padx=10, pady=2)
            tk.Label(info_row, text=label, fg="white", bg="black", 
                     font=("Arial", 10, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
            tk.Label(info_row, text=str(value), fg="lightblue", bg="black", 
                     font=("Arial", 10), anchor="w").pack(side=tk.LEFT, padx=(10,0))
        
        # Meter Readings Section
        meter_frame = tk.Frame(scrollable_frame, bg="black", relief=tk.RIDGE, bd=2)
        meter_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(meter_frame, text="📊 UTILITY METER READINGS (START)", 
                 font=("Arial", 12, "bold"), fg="#FFD700", bg="black").pack(pady=5)
        
        meter_readings = [
            ("⚡ Electricity Reading:", prop.get("elec_start_reading", "Not recorded")),
            ("🔥 Gas Reading:", prop.get("gas_start_reading", "Not recorded")),
            ("💧 Water Reading:", prop.get("water_start_reading", "Not recorded"))
        ]
        
        for label, value in meter_readings:
            reading_row = tk.Frame(meter_frame, bg="black")
            reading_row.pack(fill=tk.X, padx=10, pady=2)
            tk.Label(reading_row, text=label, fg="white", bg="black", 
                     font=("Arial", 10, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
            reading_value = str(value) if value else "Not recorded"
            color = "lightgreen" if value else "gray"
            tk.Label(reading_row, text=reading_value, fg=color, bg="black", 
                     font=("Arial", 10), anchor="w").pack(side=tk.LEFT, padx=(10,0))
        
        # Council Tax Section
        council_frame = tk.Frame(scrollable_frame, bg="black", relief=tk.RIDGE, bd=2)
        council_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(council_frame, text="🏛️ COUNCIL TAX INFORMATION", 
                 font=("Arial", 12, "bold"), fg="#FFD700", bg="black").pack(pady=5)
        
        council_ref = prop.get("council_tax_ref", "")
        council_status = "✅ Registered" if council_ref else "❌ Not Registered"
        council_color = "lightgreen" if council_ref else "red"
        
        council_row = tk.Frame(council_frame, bg="black")
        council_row.pack(fill=tk.X, padx=10, pady=2)
        tk.Label(council_row, text="📋 Reference Number:", fg="white", bg="black", 
                 font=("Arial", 10, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
        tk.Label(council_row, text=council_ref if council_ref else "Not provided", 
                 fg="lightblue" if council_ref else "gray", bg="black", 
                 font=("Arial", 10), anchor="w").pack(side=tk.LEFT, padx=(10,0))
        
        status_row = tk.Frame(council_frame, bg="black")
        status_row.pack(fill=tk.X, padx=10, pady=2)
        tk.Label(status_row, text="📊 Status:", fg="white", bg="black", 
                 font=("Arial", 10, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
        tk.Label(status_row, text=council_status, fg=council_color, bg="black", 
                 font=("Arial", 10, "bold"), anchor="w").pack(side=tk.LEFT, padx=(10,0))
        
        # Gas Safety Section
        gas_frame = tk.Frame(scrollable_frame, bg="black", relief=tk.RIDGE, bd=2)
        gas_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(gas_frame, text="🔥 GAS SAFETY CERTIFICATE", 
                 font=("Arial", 12, "bold"), fg="orange", bg="black").pack(pady=5)
        
        gas_expiry = prop.get("gas_safety_expiry")
        if gas_expiry and isinstance(gas_expiry, datetime):
            gas_expiry_str = gas_expiry.strftime("%d/%m/%Y")
            days_until_expiry = (gas_expiry.date() - datetime.today().date()).days
            if days_until_expiry < 0:
                gas_status = "❌ EXPIRED"
                gas_color = "red"
            elif days_until_expiry <= 30:
                gas_status = "⚠️ DUE SOON"
                gas_color = "orange"
            else:
                gas_status = "✅ VALID"
                gas_color = "lightgreen"
        else:
            gas_expiry_str = "Not set"
            gas_status = "❓ Unknown"
            gas_color = "gray"
        
        gas_info = [
            ("📅 Expiry Date:", gas_expiry_str),
            ("📊 Status:", gas_status)
        ]
        
        for label, value in gas_info:
            gas_row = tk.Frame(gas_frame, bg="black")
            gas_row.pack(fill=tk.X, padx=10, pady=2)
            tk.Label(gas_row, text=label, fg="white", bg="black", 
                     font=("Arial", 10, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
            color = gas_color if "Status" in label else "lightblue"
            tk.Label(gas_row, text=str(value), fg=color, bg="black", 
                     font=("Arial", 10, "bold" if "Status" in label else "normal"), 
                     anchor="w").pack(side=tk.LEFT, padx=(10,0))
        
        # Electrical Certificate Section
        elec_frame = tk.Frame(scrollable_frame, bg="black", relief=tk.RIDGE, bd=2)
        elec_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(elec_frame, text="⚡ ELECTRICAL CERTIFICATE", 
                 font=("Arial", 12, "bold"), fg="#00BFFF", bg="black").pack(pady=5)
        
        elec_expiry = prop.get("elec_cert_expiry")
        if elec_expiry and isinstance(elec_expiry, datetime):
            elec_expiry_str = elec_expiry.strftime("%d/%m/%Y")
            days_until_expiry = (elec_expiry.date() - datetime.today().date()).days
            if days_until_expiry < 0:
                elec_status = "❌ EXPIRED"
                elec_color = "red"
            elif days_until_expiry <= 90:  # 90 days for electrical
                elec_status = "⚠️ DUE SOON"
                elec_color = "orange"
            else:
                elec_status = "✅ VALID"
                elec_color = "lightgreen"
        else:
            elec_expiry_str = "Not set"
            elec_status = "❓ Unknown"
            elec_color = "gray"
        
        elec_info = [
            ("📅 Expiry Date:", elec_expiry_str),
            ("📊 Status:", elec_status)
        ]
        
        for label, value in elec_info:
            elec_row = tk.Frame(elec_frame, bg="black")
            elec_row.pack(fill=tk.X, padx=10, pady=2)
            tk.Label(elec_row, text=label, fg="white", bg="black", 
                     font=("Arial", 10, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
            color = elec_color if "Status" in label else "lightblue"
            tk.Label(elec_row, text=str(value), fg=color, bg="black", 
                     font=("Arial", 10, "bold" if "Status" in label else "normal"), 
                     anchor="w").pack(side=tk.LEFT, padx=(10,0))
        
        # Pack canvas and scrollbar
        canvas.pack(side="left", fill="both", expand=True, padx=(10,0), pady=10)
        scrollbar.pack(side="right", fill="y", pady=10)
        
        # Close button
        tk.Button(detail_window, text="Close", bg="gray", fg="white", 
                  font=("Arial", 11), width=15, height=2,
                  command=detail_window.destroy).pack(pady=10)
    
    window_props = tk.Toplevel(root)
    window_props.title("Property Details Viewer")
    window_props.geometry("1000x600")
    window_props.configure(bg="black")
    register_window("property_details", window_props)
    
    tk.Label(window_props, text="🏠 Property Details Viewer", 
             font=("Arial", 14, "bold"), fg="orange", bg="black").pack(pady=10)
    
    # Create frame for buttons
    button_frame = tk.Frame(window_props, bg="black")
    button_frame.pack(pady=5)
    
    tk.Button(button_frame, text="📋 View Detailed Information", bg="orange", fg="black", 
              font=("Arial", 10, "bold"), command=show_detailed_view).pack(side=tk.LEFT, padx=5)
    
    # Create treeview with scrollbar
    tree_frame = tk.Frame(window_props)
    tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    
    scrollbar = ttk.Scrollbar(tree_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    cols = ("Property", "Tenant", "Rent", "Due Date", "Elec Reading", "Gas Reading", "Water Reading", "Council Tax", "Gas Safety", "Electrical")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=scrollbar.set, height=15)
    
    for col in cols:
        tree.heading(col, text=col)
    
    tree.column("Property", width=120)
    tree.column("Tenant", width=100)
    tree.column("Rent", width=80)
    tree.column("Due Date", width=80)
    tree.column("Elec Reading", width=90)
    tree.column("Gas Reading", width=90)
    tree.column("Water Reading", width=90)
    tree.column("Council Tax", width=80)
    tree.column("Gas Safety", width=80)
    tree.column("Electrical", width=80)
    
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=tree.yview)
    
    # Style the treeview
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="orange", fieldbackground="black", font=("Arial", 8))
    style.configure("Treeview.Heading", background="orange", foreground="black", font=("Arial", 8, "bold"))
    style.map("Treeview", background=[("selected", "orange")], foreground=[("selected", "black")])
    
    # Populate the treeview
    today = datetime.today().date()
    for p in props:
        # Get meter readings with fallback
        elec_reading = p.get("elec_start_reading", "") or "Not set"
        gas_reading = p.get("gas_start_reading", "") or "Not set"
        water_reading = p.get("water_start_reading", "") or "Not set"
        
        # Council tax status
        council_tax = "✅ Yes" if p.get("council_tax_ref") else "❌ No"
        
        # Gas safety status
        gas_expiry = p.get("gas_safety_expiry")
        if gas_expiry and isinstance(gas_expiry, datetime):
            days_until_gas_expiry = (gas_expiry.date() - today).days
            if days_until_gas_expiry < 0:
                gas_status = "❌ Expired"
            elif days_until_gas_expiry <= 30:
                gas_status = "⚠️ Due Soon"
            else:
                gas_status = "✅ Valid"
        else:
            gas_status = "❓ Not set"
        
        # Electrical certificate status
        elec_expiry = p.get("elec_cert_expiry")
        if elec_expiry and isinstance(elec_expiry, datetime):
            days_until_elec_expiry = (elec_expiry.date() - today).days
            if days_until_elec_expiry < 0:
                elec_status = "❌ Expired"
            elif days_until_elec_expiry <= 90:
                elec_status = "⚠️ Due Soon"
            else:
                elec_status = "✅ Valid"
        else:
            elec_status = "❓ Not set"
        
        tree.insert("", "end", values=(
            p["property_name"],
            p["tenant"],
            fmt_money(p["rent_amount"]),
            p["rent_due_date"].strftime("%d/%m/%Y"),
            elec_reading,
            gas_reading,
            water_reading,
            council_tax,
            gas_status,
            elec_status
        ))

# --- VIEW DUE RENTS --- #
def view_due_rents():
    props = load_properties()
    today = datetime.today().date()

    window_due = tk.Toplevel(root)
    window_due.title("Due / Overdue Rents")
    window_due.geometry("650x320")
    window_due.configure(bg="black")
    register_window("due_rents", window_due)

    cols = ("Property", "Tenant", "Next Rent Due", "Amount")
    tree = ttk.Treeview(window_due, columns=cols, show="headings")
    for col in cols:
        tree.heading(col, text=col)
        tree.column(col, width=155)
    tree.pack(fill="both", expand=True, padx=10, pady=10)

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background="black", foreground="orange", fieldbackground="black", font=("Arial", 10))
    style.configure("Treeview.Heading", background="orange", foreground="black", font=("Arial", 10, "bold"))

    for p in props:
        due = p["rent_due_date"].date()
        if due <= today:
            tree.insert("", "end", values=(p["property_name"], p["tenant"], due.strftime("%d/%m/%Y"), fmt_money(p["rent_amount"])))

# --- PDF GENERATION --- #
def generate_pdf_statement(prop, payments, start_date: date, end_date: date):
    # Get property-specific folder for rent logs
    property_folder = get_property_folder(RENT_LOGS_DIR, prop['property_name'])
    filename = f"Rent_Statement_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.pdf"
    filepath = os.path.join(property_folder, filename)

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.grey)
        page = canvas.getPageNumber()
        footer_text = f"Tanzys Properties LTD  |  Page {page}"
        canvas.drawCentredString(A4[0] / 2, 20, footer_text)

    doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=50, bottomMargin=40)
    elements = []
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Heading", fontSize=16, leading=20, spaceAfter=8, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="Subhead", fontSize=11, leading=14, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="Tiny", fontSize=8, leading=10))

    if os.path.exists(LOGO_FILE):
        elements.append(Image(LOGO_FILE, width=2.8*inch, height=1.0*inch))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"Rent Statement – {prop['property_name']}", styles["Heading"]))
    elements.append(Spacer(1, 6))

    details = [
        ["Tenant:", prop["tenant"]],
        ["Landlord:", prop["landlord_name"]],
        ["Landlord Email:", prop.get("landlord_email", "")],
        ["Rent Amount:", fmt_money(prop["rent_amount"])],
        ["Commission (per paid):", fmt_money(prop["commission_amount"])],
        ["Period:", f"{start_date.strftime('%d/%m/%Y')} - {end_date.strftime('%d/%m/%Y')}"],
    ]
    details_tbl = Table(details, colWidths=[160, 340])
    details_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (0,-1), colors.orange),
        ("TEXTCOLOR",  (0,0), (0,-1), colors.black),
        ("FONTNAME",   (0,0), (-1,-1), "Helvetica"),
        ("FONTSIZE",   (0,0), (-1,-1), 10),
        ("VALIGN",     (0,0), (-1,-1), "MIDDLE"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    elements.append(details_tbl)
    elements.append(Spacer(1, 12))

    elements.append(Paragraph("Payments", styles["Subhead"]))
    header = ["Date", "Amount (£)", "Commission (£)", "Maintenance (£)", "Notes"]
    rows = [header]
    total_rent = total_commission = total_maintenance = 0.0

    for p in payments:
        d = p["payment_date"].date()
        if start_date <= d <= end_date:
            commission_amt = prop["commission_amount"] if p.get("apply_commission", "Yes") == "Yes" else 0.0
            rows.append([
                d.strftime("%d/%m/%Y"), fmt_money(p["amount"]), fmt_money(commission_amt),
                fmt_money(p["maintenance_amount"]), p["maintenance_notes"]
            ])
            total_rent += p["amount"]
            total_commission += commission_amt
            total_maintenance += p["maintenance_amount"]

    rows.append(["Total", fmt_money(total_rent), "", fmt_money(total_commission), fmt_money(total_maintenance), ""])
    tbl = Table(rows, colWidths=[70, 70, 80, 80, 150])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.orange),
        ("TEXTCOLOR", (0,0), (-1,0), colors.black),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey)
    ]))
    elements.append(tbl)
    
    # Arrears and balance section from ledger
    try:
        ledger_entries = [e for e in load_arrears_ledger() if e.get("property_name") == prop["property_name"]]
    except Exception:
        ledger_entries = []

    open_entries = [e for e in ledger_entries if e.get("status", "Open") == "Open"]
    arrears_outstanding = round(sum(float(e.get("balance_amount", 0) or 0) for e in open_entries), 2)
    credit_balance = float(prop.get("credit_balance", 0) or 0)
    total_balance = round(credit_balance - arrears_outstanding, 2)

    elements.append(Spacer(1, 14))
    elements.append(Paragraph("Arrears & Balance", styles["Subhead"]))

    balance_rows = [
        ["Arrears Outstanding:", fmt_money(arrears_outstanding)],
        ["Credit Balance:", fmt_money(credit_balance)],
        ["TOTAL BALANCE:", ("+" if total_balance > 0 else "" ) + fmt_money(total_balance)]
    ]
    balance_tbl = Table(balance_rows, colWidths=[200, 100])
    balance_tbl.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 11),
        ("BACKGROUND", (0,2), (-1,2), colors.orange),
        ("TEXTCOLOR", (0,2), (-1,2), colors.black),
        ("ALIGN", (1,0), (1,-1), "RIGHT"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    elements.append(balance_tbl)

    if open_entries:
        # Sort by due month
        open_entries.sort(key=lambda e: e.get("due_month", ""))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Open Arrears by Month", styles["Subhead"]))
        ar_header = ["Due Month", "Rent", "Paid", "Balance", "Updated"]
        ar_rows = [ar_header]
        for e in open_entries:
            ar_rows.append([
                e.get("due_month", ""),
                fmt_money(e.get("rent_amount", 0)),
                fmt_money(e.get("paid_amount", 0)),
                fmt_money(e.get("balance_amount", 0)),
                e.get("last_update", "")
            ])
        ar_tbl = Table(ar_rows, colWidths=[85, 70, 70, 80, 130])
        ar_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.orange),
            ("TEXTCOLOR", (0,0), (-1,0), colors.black),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 9),
            ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(ar_tbl)

    # Add summary section for landlord
    elements.append(Spacer(1, 20))
    elements.append(Paragraph("Landlord Summary", styles["Subhead"]))
    
    net_amount = total_rent - total_commission - total_maintenance
    
    summary_data = [
        ["Total Rent Collected:", fmt_money(total_rent)],
        ["Total Commission:", fmt_money(total_commission)],
        ["Total Maintenance:", fmt_money(total_maintenance)],
        ["NET AMOUNT:", fmt_money(net_amount)]
    ]
    
    summary_tbl = Table(summary_data, colWidths=[200, 100])
    summary_tbl.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 12),
        ("BACKGROUND", (0,3), (-1,3), colors.orange),
        ("TEXTCOLOR", (0,3), (-1,3), colors.black),
        ("ALIGN", (1,0), (1,-1), "RIGHT"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    
    elements.append(summary_tbl)
    
    doc.build(elements, onFirstPage=footer, onLaterPages=footer)
    return filepath

def generate_rent_statement_window():
    props = load_properties()
    if not props:
        messagebox.showwarning("No Properties", "Add a property first.")
        return
    pays = load_payments()
    
    def gen_pdf():
        selected_name = combo_prop.get()
        try:
            start = parse_date(entry_start.get()).date()
            end = parse_date(entry_end.get()).date()
        except:
            messagebox.showerror("Error", "Check date format")
            return
        prop = next((p for p in props if p["property_name"]==selected_name), None)
        if not prop:
            messagebox.showerror("Error", "Select a property")
            return
        prop_payments = [p for p in pays if p["property_name"]==selected_name]
        
        # Generate PDF
        pdf_filename = generate_pdf_statement(prop, prop_payments, start, end)
        
        # Check if landlord has email and offer to send
        landlord_email = prop.get("landlord_email", "").strip()
        if landlord_email:
            response = messagebox.askyesno("Send Email", f"📄 PDF generated successfully!\n\nWould you like to email it to:\n{prop['landlord_name']} at {landlord_email}?")
            if response:
                send_pdf_email(prop, pdf_filename, start, end)
            else:
                messagebox.showinfo("PDF Saved", f"✅ PDF saved as: {pdf_filename}\n\nYou can email it manually later if needed.")
        else:
            # Offer manual email option
            response = messagebox.askyesno("PDF Generated - Send Email?", 
                f"📄 PDF generated successfully: {pdf_filename}\n\n" +
                f"No email address found for {prop['landlord_name']}.\n\n" +
                f"Would you like to enter an email address to send it now?")
            if response:
                email = tk.simpledialog.askstring("Enter Email Address", 
                    f"Enter email address for {prop['landlord_name']}:", 
                    initialvalue="")
                if email and email.strip():
                    # Temporarily update property for sending
                    temp_prop = prop.copy()
                    temp_prop["landlord_email"] = email.strip()
                    send_pdf_email(temp_prop, pdf_filename, start, end)
                else:
                    messagebox.showinfo("PDF Saved", f"✅ PDF saved as: {pdf_filename}\n\nYou can email it manually later.")
            else:
                messagebox.showinfo("PDF Saved", f"✅ PDF saved as: {pdf_filename}\n\nYou can email it manually later.")
            
        window_pdf.destroy()
    
    def send_pdf_email(prop, pdf_filename, start_date, end_date):
        """Send the generated PDF to the landlord"""
        landlord_email = prop.get("landlord_email", "").strip()
        if not landlord_email:
            messagebox.showerror("No Email", "No email address found for this landlord.")
            return
            
        # Create email content
        subject = f"Rent Statement - {prop['property_name']} ({start_date.strftime('%B %Y')})"
        
        body = f"""Dear {prop['landlord_name']},

Please find attached the rent statement for your property: {prop['property_name']}

Statement Period: {start_date.strftime('%d/%m/%Y')} - {end_date.strftime('%d/%m/%Y')}

If you have any questions or concerns, please don't hesitate to contact us.

Best regards,
Tanzys Properties LTD

---
This email was generated automatically by Tanzys Rent Management System
Software created by Unseen elementz - For support message +447368417555"""

        # Send the email
        if send_email_with_pdf(landlord_email, subject, body, pdf_filename, prop['landlord_name']):
            messagebox.showinfo("Email Sent", f"PDF statement successfully sent to {landlord_email}")
        else:
            messagebox.showinfo("Email Failed", "PDF generated but email could not be sent. Please check your email configuration.")

    window_pdf = tk.Toplevel(root)
    window_pdf.title("Generate Rent Statement PDF")
    window_pdf.geometry("400x220")
    window_pdf.configure(bg="black")
    
    tk.Label(window_pdf, text="Select Property", fg="orange", bg="black").pack(pady=5)
    combo_prop = ttk.Combobox(window_pdf, values=[p["property_name"] for p in props], width=35); combo_prop.pack(pady=5)
    
    tk.Label(window_pdf, text="Start Date (DD/MM/YYYY)", fg="orange", bg="black").pack(pady=2)
    entry_start = tk.Entry(window_pdf, width=20); entry_start.pack()
    
    tk.Label(window_pdf, text="End Date (DD/MM/YYYY)", fg="orange", bg="black").pack(pady=2)
    entry_end = tk.Entry(window_pdf, width=20); entry_end.pack()
    
    entry_start.insert(0, datetime.today().strftime("%d/%m/%Y"))
    entry_end.insert(0, datetime.today().strftime("%d/%m/%Y"))

    tk.Button(window_pdf, text="Generate PDF", bg="orange", fg="black", command=gen_pdf).pack(pady=10)

# --- DASHBOARD HELPER FUNCTIONS --- #
def get_due_rents_count():
    """Count how many rents are due or overdue (based on open arrears)"""
    try:
        props = load_properties()
        today = datetime.today().date()
        due_count = 0
        
        # Load arrears ledger to check for open balances
        arrears_entries = load_arrears_ledger()
        
        for p in props:
            # Check if property has any open arrears
            property_arrears = [e for e in arrears_entries 
                              if e["property_name"] == p["property_name"] 
                              and e.get("status", "Open") == "Open" 
                              and float(e.get("balance_amount", 0)) > 0.01]
            
            if property_arrears:
                due_count += 1
            else:
                # If no arrears, check if rent is due today or overdue
                due_date = p["rent_due_date"].date()
                if due_date <= today:
                    due_count += 1
        
        return due_count
    except Exception as e:
        print(f"Error getting due rents count: {e}")
        return 0

def get_due_gas_safety_count():
    """Count how many gas safety certificates are due within 30 days or expired"""
    try:
        props = load_properties()
        today = datetime.today().date()
        due_count = 0
        
        for p in props:
            expiry_date = p.get("gas_safety_expiry")
            if expiry_date and isinstance(expiry_date, datetime):
                days_until_expiry = (expiry_date.date() - today).days
                if days_until_expiry <= 30:  # Due within 30 days or expired
                    due_count += 1
        
        return due_count
    except Exception as e:
        print(f"Error getting due gas safety count: {e}")
        return 0

def get_due_elec_cert_count():
    """Count how many electrical certificates are due within 60 days or expired"""
    try:
        props = load_properties()
        today = datetime.today().date()
        due_count = 0
        
        for p in props:
            expiry_date = p.get("elec_cert_expiry")
            if expiry_date and isinstance(expiry_date, datetime):
                days_until_expiry = (expiry_date.date() - today).days
                if days_until_expiry <= 60:  # Due within 60 days or expired
                    due_count += 1
        
        return due_count
    except Exception as e:
        print(f"Error getting due electrical certificate count: {e}")
        return 0

# --- WINDOW MANAGEMENT --- #
# Global variables to track open windows
open_windows = {}
refresh_dashboard_counts_fn = None  # set by main_menu, used to trigger real-time refresh

def close_window(window_name, window):
    """Close window and remove from tracking"""
    if window_name in open_windows:
        del open_windows[window_name]
    window.destroy()

def check_window_open(window_name):
    """Check if a window is already open"""
    if window_name in open_windows:
        window = open_windows[window_name]
        try:
            # Check if window still exists
            window.winfo_exists()
            # Bring window to front
            window.lift()
            window.focus_force()
            return True
        except tk.TclError:
            # Window was destroyed but not removed from tracking
            del open_windows[window_name]
            return False
    return False

def register_window(window_name, window):
    """Register a window as open"""
    open_windows[window_name] = window
    # Set up auto-cleanup when window is closed
    window.protocol("WM_DELETE_WINDOW", lambda: close_window(window_name, window))

# --- WRAPPER FUNCTIONS TO PREVENT MULTIPLE INSTANCES --- #
def safe_add_property_window():
    """Wrapper for add_property_window to prevent multiple instances"""
    if check_window_open("add_property"):
        return
    window = add_property_window()

def safe_edit_property_window():
    """Wrapper for edit_property_window to prevent multiple instances"""
    if check_window_open("edit_property"):
        return
    window = edit_property_window()

def safe_view_property_details_window():
    """Wrapper for view_property_details_window to prevent multiple instances"""
    if check_window_open("property_details"):
        return
    window = view_property_details_window()

def safe_view_due_rents():
    """Wrapper for view_due_rents to prevent multiple instances"""
    if check_window_open("due_rents"):
        return
    window = view_due_rents()

def safe_log_payment_window():
    """Wrapper for log_payment_window to prevent multiple instances"""
    if check_window_open("log_payment"):
        return
    window = log_payment_window()

def safe_view_edit_payments_window():
    """Wrapper for view_edit_payments_window to prevent multiple instances"""
    if check_window_open("view_edit_payments"):
        return
    window = view_edit_payments_window()

def safe_generate_rent_statement_window():
    """Wrapper for generate_rent_statement_window to prevent multiple instances"""
    if check_window_open("rent_statement"):
        return
    window = generate_rent_statement_window()

def safe_view_all_gas_safety_window():
    """Wrapper for view_all_gas_safety_window to prevent multiple instances"""
    if check_window_open("all_gas_safety"):
        return
    window = view_all_gas_safety_window()

def safe_view_due_gas_safety_window():
    """Wrapper for view_due_gas_safety_window to prevent multiple instances"""
    if check_window_open("due_gas_safety"):
        return
    window = view_due_gas_safety_window()

def safe_update_gas_safety_window():
    """Wrapper for update_gas_safety_window to prevent multiple instances"""
    if check_window_open("update_gas_safety"):
        return
    window = update_gas_safety_window()

def safe_view_all_elec_cert_window():
    """Wrapper for view_all_elec_cert_window to prevent multiple instances"""
    if check_window_open("all_elec_cert"):
        return
    window = view_all_elec_cert_window()

def safe_view_due_elec_cert_window():
    """Wrapper for view_due_elec_cert_window to prevent multiple instances"""
    if check_window_open("due_elec_cert"):
        return
    window = view_due_elec_cert_window()

def safe_update_elec_cert_window():
    """Wrapper for update_elec_cert_window to prevent multiple instances"""
    if check_window_open("update_elec_cert"):
        return
    window = update_elec_cert_window()

def safe_setup_email_config():
    """Wrapper for setup_email_config to prevent multiple instances"""
    if check_window_open("email_config"):
        return
    window = setup_email_config()

def safe_help_documentation_window():
    """Wrapper for help_documentation_window to prevent multiple instances"""
    if check_window_open("help_docs"):
        return
    window = help_documentation_window()

# --- MAIN MENU --- #
def main_menu():
    global root
    root = tk.Tk()
    root.title("Tanzys Property Manager")
    root.geometry("1200x800")
    root.configure(bg="#0A0A0A")  # Very dark background
    root.resizable(True, True)
    
    # Modern styling
    style = ttk.Style()
    style.theme_use('clam')
    
    # Create main container with modern layout
    main_container = tk.Frame(root, bg="#0A0A0A")
    main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
    
    # Header Section
    header_frame = tk.Frame(main_container, bg="#1A1A1A", relief="flat", bd=0)
    header_frame.pack(fill=tk.X, pady=(0, 20))
    
    # Modern gradient-like header with company branding
    header_canvas = tk.Canvas(header_frame, height=120, bg="#1A1A1A", highlightthickness=0)
    header_canvas.pack(fill=tk.X)
    
    # Create gradient effect
    for i in range(120):
        color_intensity = int(26 + (i * 0.3))  # Gradient from dark to slightly lighter
        color = f"#{color_intensity:02x}{color_intensity:02x}{color_intensity:02x}"
        header_canvas.create_line(0, i, 1200, i, fill=color, width=1)
    
    # Add modern geometric accents
    header_canvas.create_rectangle(0, 0, 8, 120, fill="#FF6B35", outline="")
    header_canvas.create_rectangle(1192, 0, 1200, 120, fill="#FF6B35", outline="")
    
    # Company logo and title
    if os.path.exists(MAIN_LOGO_FILE) and PILImage:
        try:
            logo_img = PILImage.open(MAIN_LOGO_FILE)
            logo_img = logo_img.resize((80, 40), PILImage.LANCZOS)
            logo_photo = ImageTk.PhotoImage(logo_img)
            header_canvas.create_image(60, 60, image=logo_photo)
            # Keep reference to prevent garbage collection
            header_canvas.logo_photo = logo_photo
        except:
            pass
    
    # Modern typography
    header_canvas.create_text(180, 35, text="TANZYS PROPERTIES", 
                             font=("Segoe UI", 24, "bold"), fill="#FF6B35", anchor="w")
    header_canvas.create_text(180, 65, text="Professional Property Management System", 
                             font=("Segoe UI", 12), fill="#CCCCCC", anchor="w")
    
    # Dashboard section in top right with counters
    dashboard_x = 900

    # Dashboard title
    header_canvas.create_text(dashboard_x, 25, text="📊 QUICK DASHBOARD", 
                             font=("Segoe UI", 12, "bold"), fill="#FF6B35", anchor="w")

    # Labels (static) for counters
    header_canvas.create_text(dashboard_x, 50, text="💰 Rents Due:", 
                             font=("Segoe UI", 10), fill="white", anchor="w")
    header_canvas.create_text(dashboard_x, 75, text="🔥 Gas Safety Due:", 
                             font=("Segoe UI", 9), fill="white", anchor="w")
    header_canvas.create_text(dashboard_x, 95, text="⚡ Electrical Due:", 
                             font=("Segoe UI", 9), fill="white", anchor="w")

    # Small green 'real time' tag next to the Rents Due counter label
    header_canvas.create_text(dashboard_x + 200, 50, text="real time", 
                             font=("Segoe UI", 8, "bold"), fill="#00FF00", anchor="w")

    # Create dynamic text items for counts (we'll update these periodically)
    due_rents_count = get_due_rents_count()
    due_gas_safety_count = get_due_gas_safety_count()
    due_elec_cert_count = get_due_elec_cert_count()

    def color_for(value, warn_threshold):
        if value == 0:
            return "#00FF00"  # green
        if value <= warn_threshold:
            return "#FFD700"  # yellow
        return "#FF4444"      # red

    rents_color = color_for(due_rents_count, 3)
    gas_color = color_for(due_gas_safety_count, 2)
    elec_color = color_for(due_elec_cert_count, 2)

    rents_item = header_canvas.create_text(dashboard_x + 95, 50, text=f"{due_rents_count}", 
                             font=("Segoe UI", 12, "bold"), fill=rents_color, anchor="w")
    gas_item = header_canvas.create_text(dashboard_x + 120, 75, text=f"{due_gas_safety_count}", 
                             font=("Segoe UI", 11, "bold"), fill=gas_color, anchor="w")
    elec_item = header_canvas.create_text(dashboard_x + 120, 95, text=f"{due_elec_cert_count}", 
                             font=("Segoe UI", 11, "bold"), fill=elec_color, anchor="w")

    # Add current date below dashboard
    current_time = datetime.now().strftime("%A, %d %B %Y")
    date_item = header_canvas.create_text(dashboard_x, 115, text=current_time, 
                             font=("Segoe UI", 8), fill="#999999", anchor="w")

    # Lightweight periodic refresh for dashboard counts
    def refresh_dashboard_counts():
        try:
            dr = get_due_rents_count()
            dg = get_due_gas_safety_count()
            de = get_due_elec_cert_count()

            header_canvas.itemconfig(rents_item, text=str(dr), fill=color_for(dr, 3))
            header_canvas.itemconfig(gas_item, text=str(dg), fill=color_for(dg, 2))
            header_canvas.itemconfig(elec_item, text=str(de), fill=color_for(de, 2))

            header_canvas.itemconfig(date_item, text=datetime.now().strftime("%A, %d %B %Y"))
        finally:
            # Schedule next refresh in 30 seconds
            root.after(30000, refresh_dashboard_counts)

    # Expose refresh to global so other actions (like payments) can trigger it
    global refresh_dashboard_counts_fn
    refresh_dashboard_counts_fn = refresh_dashboard_counts

    # Start periodic refresh
    root.after(30000, refresh_dashboard_counts)
    
    # Main content area with modern card layout
    content_container = tk.Frame(main_container, bg="#0A0A0A")
    content_container.pack(fill=tk.BOTH, expand=True)
    
    # Create four-column layout for compliance sections
    left_column = tk.Frame(content_container, bg="#0A0A0A")
    left_column.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
    
    center_column = tk.Frame(content_container, bg="#0A0A0A")
    center_column.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)
    
    right_column = tk.Frame(content_container, bg="#0A0A0A")
    right_column.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)
    
    far_right_column = tk.Frame(content_container, bg="#0A0A0A")
    far_right_column.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))
    
    # Modern card style
    card_style = {
        "bg": "#1A1A1A",
        "relief": "flat",
        "bd": 0
    }
    
    # Button style with modern flat design
    modern_button_style = {
        "font": ("Segoe UI", 11, "bold"),
        "relief": "flat",
        "bd": 0,
        "pady": 15,
        "cursor": "hand2",
        "activebackground": "#FF8C35",
        "activeforeground": "black"
    }
    
    # Property Management Section (Left Column)
    prop_card = tk.Frame(left_column, **card_style)
    prop_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
    
    # Card header with icon
    prop_header = tk.Frame(prop_card, bg="#FF6B35", height=50)
    prop_header.pack(fill=tk.X)
    prop_header.pack_propagate(False)
    
    tk.Label(prop_header, text="🏠 PROPERTY MANAGEMENT", 
             font=("Segoe UI", 12, "bold"), fg="black", bg="#FF6B35").pack(expand=True)
    
    # Property buttons
    prop_content = tk.Frame(prop_card, bg="#1A1A1A")
    prop_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
    
    tk.Button(prop_content, text="➕ Add New Property", bg="#FF6B35", fg="black",
              command=safe_add_property_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(prop_content, text="✏️ Edit Property", bg="#FF6B35", fg="black",
              command=safe_edit_property_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(prop_content, text="📊 View Property Details", bg="#FFD700", fg="black",
              command=safe_view_property_details_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(prop_content, text="📋 View Due/Overdue Rents", bg="#FF6B35", fg="black",
              command=safe_view_due_rents, **modern_button_style).pack(fill=tk.X)
    
    # Payment Management Section (Center Column)
    payment_card = tk.Frame(center_column, **card_style)
    payment_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
    
    # Card header
    payment_header = tk.Frame(payment_card, bg="#FF6B35", height=50)
    payment_header.pack(fill=tk.X)
    payment_header.pack_propagate(False)
    
    tk.Label(payment_header, text="💰 PAYMENT MANAGEMENT", 
             font=("Segoe UI", 12, "bold"), fg="black", bg="#FF6B35").pack(expand=True)
    
    # Payment buttons
    payment_content = tk.Frame(payment_card, bg="#1A1A1A")
    payment_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
    
    tk.Button(payment_content, text="💳 Log Payment", bg="#FF6B35", fg="black",
              command=safe_log_payment_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(payment_content, text="📊 View/Edit Payments", bg="#FF6B35", fg="black",
              command=safe_view_edit_payments_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(payment_content, text="📄 Generate Rent Statement", bg="#FF6B35", fg="black",
              command=safe_generate_rent_statement_window, **modern_button_style).pack(fill=tk.X)

    # Arrears/Ledger quick access
    tk.Button(payment_content, text="📉 Arrears Ledger", bg="#FFD700", fg="black",
              command=view_arrears_ledger_window, **modern_button_style).pack(fill=tk.X, pady=(10, 0))
    
    # Gas Safety Section (Right Column)
    gas_card = tk.Frame(right_column, **card_style)
    gas_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
    
    # Card header with warning color for safety
    gas_header = tk.Frame(gas_card, bg="#FF8C35", height=50)
    gas_header.pack(fill=tk.X)
    gas_header.pack_propagate(False)
    
    tk.Label(gas_header, text="🔥 GAS SAFETY COMPLIANCE", 
             font=("Segoe UI", 12, "bold"), fg="black", bg="#FF8C35").pack(expand=True)
    
    # Gas safety buttons
    gas_content = tk.Frame(gas_card, bg="#1A1A1A")
    gas_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
    
    tk.Button(gas_content, text="📋 All Certificates", bg="#FF8C35", fg="black",
              command=safe_view_all_gas_safety_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(gas_content, text="⚠️ Due Certificates", bg="#FF4444", fg="white",
              command=safe_view_due_gas_safety_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(gas_content, text="✅ Update Certificate", bg="#44DD44", fg="black",
              command=safe_update_gas_safety_window, **modern_button_style).pack(fill=tk.X)
    
    # Electrical Certificate Section (Far Right Column)
    elec_card = tk.Frame(far_right_column, **card_style)
    elec_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
    
    # Card header with electrical blue color
    elec_header = tk.Frame(elec_card, bg="#00BFFF", height=50)
    elec_header.pack(fill=tk.X)
    elec_header.pack_propagate(False)
    
    tk.Label(elec_header, text="⚡ ELECTRICAL COMPLIANCE", 
             font=("Segoe UI", 12, "bold"), fg="black", bg="#00BFFF").pack(expand=True)
    
    # Electrical certificate buttons
    elec_content = tk.Frame(elec_card, bg="#1A1A1A")
    elec_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
    
    tk.Button(elec_content, text="📋 All Certificates", bg="#00BFFF", fg="black",
              command=safe_view_all_elec_cert_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(elec_content, text="⚠️ Due Certificates", bg="#FF6B35", fg="black",
              command=safe_view_due_elec_cert_window, **modern_button_style).pack(fill=tk.X, pady=(0, 10))
    
    tk.Button(elec_content, text="⚡ Update Certificate", bg="#FFD700", fg="black",
              command=safe_update_elec_cert_window, **modern_button_style).pack(fill=tk.X)
    
    # Settings & System Section (Bottom)
    system_card = tk.Frame(main_container, **card_style, height=100)
    system_card.pack(fill=tk.X, pady=(10, 0))
    system_card.pack_propagate(False)
    
    # System header
    system_header = tk.Frame(system_card, bg="#333333", height=40)
    system_header.pack(fill=tk.X)
    system_header.pack_propagate(False)
    
    tk.Label(system_header, text="⚙️ SYSTEM SETTINGS", 
             font=("Segoe UI", 11, "bold"), fg="#FF6B35", bg="#333333").pack(expand=True)
    
    # System buttons in horizontal layout
    system_content = tk.Frame(system_card, bg="#1A1A1A")
    system_content.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
    
    system_button_style = modern_button_style.copy()
    system_button_style["pady"] = 8
    
    tk.Button(system_content, text="📧 Email Configuration", bg="#666666", fg="white",
              command=safe_setup_email_config, **system_button_style).pack(side=tk.LEFT, padx=(0, 10), fill=tk.X, expand=True)
    tk.Button(system_content, text="🔐 License Management", bg="#666666", fg="white",
              command=manage_license, **system_button_style).pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
    tk.Button(system_content, text="📖 Help & Documentation", bg="#666666", fg="white",
              command=safe_help_documentation_window, **system_button_style).pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
    tk.Button(system_content, text="🚺 Exit Application", bg="#666666", fg="white",
              command=root.quit, **system_button_style).pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
    
    # Modern footer
    footer_frame = tk.Frame(root, bg="#1A1A1A", height=60)
    footer_frame.pack(side=tk.BOTTOM, fill=tk.X)
    footer_frame.pack_propagate(False)
    
    # Footer content
    footer_canvas = tk.Canvas(footer_frame, height=60, bg="#1A1A1A", highlightthickness=0)
    footer_canvas.pack(fill=tk.X)
    
    # Footer gradient and accent
    footer_canvas.create_rectangle(0, 0, 1200, 4, fill="#FF6B35", outline="")
    
    # Footer text with modern styling
    footer_canvas.create_text(20, 20, text="© 2025 Tanzys Properties LTD", 
                             font=("Segoe UI", 9, "bold"), fill="#FF6B35", anchor="w")
    footer_canvas.create_text(20, 40, text="Professional Property Management Software", 
                             font=("Segoe UI", 8), fill="#999999", anchor="w")
    
    footer_canvas.create_text(1180, 20, text="Created by Unseen Elementz", 
                             font=("Segoe UI", 9), fill="#999999", anchor="e")
    footer_canvas.create_text(1180, 40, text="Support: +447368417555", 
                             font=("Segoe UI", 8), fill="#999999", anchor="e")
    
    root.mainloop()

# --- LOGIN --- #
def login_window():
    def check_login(event=None):
        email = entry_email.get().strip()
        password = entry_pass.get().strip()
        
        if not email or not password:
            messagebox.showerror("Login Failed", "Please enter both email and password")
            return
        
        # Validate email/password against license system
        is_valid, message = validate_email_password_license(email, password)
        
        if is_valid:
            # Save the validated credentials to license file for offline use
            license_data = {
                'contact_email': email,
                'password': password,
                'status': 'active',
                'expires': '2025-12-31',  # Default expiry, will be updated by server
                'last_login': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            try:
                with open(LICENSE_FILE, 'w') as f:
                    json.dump(license_data, f, indent=2)
            except:
                pass  # Continue even if we can't save
            
            win.destroy()
            main_menu()
        else:
            messagebox.showerror("Login Failed", f"License validation failed:\n{message}")

    win = tk.Tk()
    win.title("Login - Tanzys Rent Manager")
    win.geometry("450x400")
    win.configure(bg="black")
    
    # Bind the Enter key to the check_login function
    win.bind('<Return>', check_login)
    
    # Add logo to login screen if available
    if os.path.exists(MAIN_LOGO_FILE) and PILImage:
        try:
            logo_img = PILImage.open(MAIN_LOGO_FILE)
            logo_img = logo_img.resize((180, 90), PILImage.LANCZOS)
            logo_photo = ImageTk.PhotoImage(logo_img)
            logo_label = tk.Label(win, image=logo_photo, bg="black")
            logo_label.image = logo_photo
            logo_label.pack(pady=20)
        except:
            tk.Label(win, text="Tanzys Properties", font=("Arial", 16, "bold"), 
                    fg="orange", bg="black").pack(pady=20)
    else:
        tk.Label(win, text="Tanzys Properties", font=("Arial", 16, "bold"), 
                fg="orange", bg="black").pack(pady=20)
    
    # License info
    info_frame = tk.Frame(win, bg="black")
    info_frame.pack(pady=10)
    
    tk.Label(info_frame, text="🔐 License-Based Login", 
             font=("Arial", 12, "bold"), fg="orange", bg="black").pack()
    tk.Label(info_frame, text="Enter your licensed email and password", 
             font=("Arial", 9), fg="gray", bg="black").pack()
    
    login_frame = tk.Frame(win, bg="black")
    login_frame.pack(pady=20)
    
    tk.Label(login_frame, text="Email:", fg="orange", bg="black", 
             font=("Arial", 10, "bold")).grid(row=0, column=0, pady=10, padx=5, sticky="e")
    entry_email = tk.Entry(login_frame, width=30, font=("Arial", 10))
    entry_email.grid(row=0, column=1, pady=10, padx=5)
    
    tk.Label(login_frame, text="Password:", fg="orange", bg="black", 
             font=("Arial", 10, "bold")).grid(row=1, column=0, pady=10, padx=5, sticky="e")
    entry_pass = tk.Entry(login_frame, show="*", width=30, font=("Arial", 10))
    entry_pass.grid(row=1, column=1, pady=10, padx=5)
    
    tk.Button(win, text="🔐 Login", bg="orange", fg="black", font=("Arial", 11, "bold"),
              width=20, height=2, command=check_login).pack(pady=20)
    
    # License help
    help_frame = tk.Frame(win, bg="black")
    help_frame.pack(pady=10)
    
    tk.Label(help_frame, text="Need a license? Contact your administrator", 
             font=("Arial", 9), fg="white", bg="black").pack()
    tk.Button(help_frame, text="📞 Contact Support", bg="#666666", fg="white", 
              font=("Arial", 9), command=lambda: messagebox.showinfo("Support", 
              "Phone: +447368417555\nEmail: support@unseenelementz.com")).pack(pady=5)
    
    # Add support info to login screen as well
    support_frame = tk.Frame(win, bg="black")
    support_frame.pack(side=tk.BOTTOM, pady=10)
    
    tk.Label(support_frame, text="Software created by Unseen elementz", 
            font=("Arial", 7), fg="gray", bg="black").pack()
    tk.Label(support_frame, text="For support message +447368417555", 
            font=("Arial", 7), fg="gray", bg="black").pack()
    
    # Set focus to email field initially
    entry_email.focus()
    
    win.mainloop()

# --- LICENSE MANAGEMENT --- #
def create_license_file(agency_name, contact_email, expires_months=12, seats=10):
    """Create a new license file with default 10 seats"""
    expires_date = (date.today() + timedelta(days=expires_months * 30)).strftime('%Y-%m-%d')
    
    license_data = {
        'agency_name': agency_name,
        'contact_email': contact_email,
        'password': 'admin123',  # Default password
        'status': 'active',
        'expires': expires_date,
        'created_at': date.today().strftime('%Y-%m-%d'),
        'seats': seats,
        'seats_used': 1,
        'license_type': 'unlimited',
        'product': 'tanzys-rent-manager'
    }
    
    with open(LICENSE_FILE, 'w') as f:
        json.dump(license_data, f, indent=2)
    
    return True, f"License created successfully. Expires: {expires_date}, Seats: {seats}"

def increment_seat_usage():
    """Increment the seat usage count"""
    try:
        if os.path.exists(LICENSE_FILE):
            with open(LICENSE_FILE, 'r') as f:
                license_data = json.load(f)
            
            current_used = license_data.get('seats_used', 1)
            license_data['seats_used'] = current_used + 1
            
            with open(LICENSE_FILE, 'w') as f:
                json.dump(license_data, f, indent=2)
                
            return True, f"Seat usage updated: {license_data['seats_used']}/{license_data.get('seats', 10)}"
    except Exception as e:
        return False, f"Error updating seat usage: {str(e)}"

# --- RUN --- #
if __name__=="__main__":
    # Check license before starting
    if not check_license_before_start():
        exit()
    
    init_files()
    login_window()
