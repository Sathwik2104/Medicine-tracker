from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import datetime
import threading
import time
import pytesseract
from PIL import Image
import os
from flask import send_from_directory
app = Flask(__name__,static_folder="D:\\code\\Medicine Tracker\\frontend")
CORS(app)
@app.route('/')
def serve_frontend():
    return send_from_directory("D:\\code\\Medicine Tracker\\frontend", "index.html")
# Configure SQLite database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///medicines.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Ensure Tesseract OCR is installed and correctly configured
#pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'  # Update this path if needed

# Medicine Model
class Medicine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    expiry_date = db.Column(db.String(20), nullable=False)
    reminder_time = db.Column(db.String(10), nullable=False)

# Create database tables
with app.app_context():
    db.create_all()

# Function to extract text from an image
def extract_text_from_image(image_path):
    image = Image.open(image_path)
    text = pytesseract.image_to_string(image)
    return text

import re

def extract_expiry_date(text):
    # Regex pattern to match formats like "Jan 2025" or "August 2026"
    pattern = r'(?:EXP|Exp|Expiry|Valid Till|Use Before)?\s*([A-Za-z]{3,9}\s\d{4})'

    match = re.search(pattern, text)
    if match:
        return match.group(1)  # Return the matched expiry date

    return "Unknown"  # If no expiry date is found
def extract_medicine_name(text):
    # Remove unwanted lines (e.g., License No.)
    filtered_text = re.sub(r'License\s*No.*', '', text, flags=re.IGNORECASE)

    # Regex pattern to match medicine names (Assuming they are the first words in uppercase)
    pattern = r'\b[A-Z][a-zA-Z0-9\s-]{2,30}\b'

    matches = re.findall(pattern, filtered_text)

    if matches:
        return matches[0]  # Return the first match as the medicine name

    return "Unknown"  # If no name is found

# Modify the existing function to use the improved expiry date extraction
@app.route('/upload_medicine_image', methods=['POST'])
def upload_medicine_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image provided'}), 400

    image = request.files['image']
    image_path = os.path.join('uploads', image.filename)
    image.save(image_path)

    extracted_text = extract_text_from_image(image_path)

    # Extract medicine name (first line) and expiry date using regex
    lines = extracted_text.split("\n")
    medicine_name = extract_medicine_name(extracted_text)
    expiry_date = extract_expiry_date(extracted_text)  # Use regex to extract expiry date

    return jsonify({
        'name': medicine_name,
        'expiry_date': expiry_date
    })

# API Route to add medicine details manually (optional)
@app.route('/add_medicine', methods=['POST'])
def add_medicine():
    data = request.json
    new_medicine = Medicine(
        name=data['name'],
        expiry_date=data['expiry_date'],
        reminder_time=data['reminder_time']
    )
    db.session.add(new_medicine)
    db.session.commit()
    return jsonify({'message': 'Medicine added successfully'}), 201

# API Route to get all medicines
@app.route('/get_medicines', methods=['GET'])
def get_medicines():
    medicines = Medicine.query.all()
    return jsonify([{
        'id': med.id,
        'name': med.name,
        'expiry_date': med.expiry_date,
        'reminder_time': med.reminder_time
    } for med in medicines])

# Function to check reminders and send notifications
def reminder_scheduler():
    while True:
        with app.app_context():
            now = datetime.datetime.now().strftime('%H:%M')
            medicines = Medicine.query.filter_by(reminder_time=now).all()
            for med in medicines:
                print(f"Reminder: Take {med.name} now!")
        time.sleep(60)  # Check every minute
@app.route('/get_reminders', methods=['GET'])
def get_reminders():
    now = datetime.datetime.now().strftime('%H:%M')
    medicines = Medicine.query.filter_by(reminder_time=now).all()
    reminders = [{'name': med.name, 'reminder_time': med.reminder_time} for med in medicines]
    return jsonify(reminders)
# API Endpoint to Check for Expired Medicines
@app.route('/check_expired', methods=['GET'])
def check_expired():
    today = datetime.date.today().strftime('%Y-%m-%d')
    expired_meds = Medicine.query.filter(Medicine.expiry_date <= today).all()
    expired_list = [{'name': med.name, 'expiry_date': med.expiry_date} for med in expired_meds]
    return jsonify(expired_list)

# Start the reminder scheduler in a separate thread
threading.Thread(target=reminder_scheduler, daemon=True).start()

if __name__ == '__main__':
    app.run(debug=True)
