import streamlit as st
import pandas as pd
import numpy as np
import pymongo
from datetime import datetime, timedelta
import bcrypt
import re
import plotly.express as px
import plotly.graph_objects as go
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
import joblib
import os
from io import BytesIO
import base64
import json
import matplotlib.pyplot as plt
import seaborn as sns
from PIL import Image
import requests
from io import BytesIO
import torch
import torchvision.transforms as transforms
from torchvision import models
import shap
import lime
import lime.lime_tabular
import tensorflow as tf
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image
import nltk
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
import re
from bson.objectid import ObjectId

# Initialize MongoDB connection
@st.cache_resource
def init_mongodb_connection():
    # MongoDB connection string - replace with your actual connection string
    mongo_uri = "mongodb+srv://sureshboddeti509_db_user:foaRMPzWgh1EdQYH@cluster0.nmwuywu.mongodb.net/"
    
    try:
        client = pymongo.MongoClient(mongo_uri)
        db = client["healthcare_db"]
        
        # Test the connection
        client.admin.command('ping')
        st.success("Connected to MongoDB!")
        return db
    except Exception as e:
        st.error(f"Error connecting to MongoDB: {e}")
        return None

# Initialize database
db = init_mongodb_connection()

# Helper functions for MongoDB operations
def get_collection(collection_name):
    if db is None:
        st.error("Database not connected")
        return None
    return db[collection_name]

def insert_document(collection_name, document):
    collection = get_collection(collection_name)
    if collection is None:
        return False, "Database not connected"
    
    try:
        result = collection.insert_one(document)
        return True, str(result.inserted_id)
    except Exception as e:
        return False, f"Error inserting document: {e}"

def find_documents(collection_name, query=None, projection=None):
    collection = get_collection(collection_name)
    if collection is None:
        return []
    
    try:
        if query is None:
            query = {}
        documents = list(collection.find(query, projection))
        return documents
    except Exception as e:
        st.error(f"Error finding documents: {e}")
        return []

def update_document(collection_name, query, update_data):
    collection = get_collection(collection_name)
    if collection is None:
        return False, "Database not connected"
    
    try:
        result = collection.update_one(query, {"$set": update_data})
        return True, f"Updated {result.modified_count} document(s)"
    except Exception as e:
        return False, f"Error updating document: {e}"

def delete_document(collection_name, query):
    collection = get_collection(collection_name)
    if collection is None:
        return False, "Database not connected"
    
    try:
        result = collection.delete_one(query)
        return True, f"Deleted {result.deleted_count} document(s)"
    except Exception as e:
        return False, f"Error deleting document: {e}"

# Create default admin user if none exists
def create_default_admin():
    users_collection = get_collection("users")
    if users_collection is None:
        return
    
    admin_exists = users_collection.find_one({"username": "admin"})
    if not admin_exists:
        hashed_password = bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt())
        admin_user = {
            "username": "admin",
            "password": hashed_password,
            "role": "admin",
            "email": "admin@generalhospital.com",
            "phone": "+1 (555) 999-8888",
            "created_at": datetime.now()
        }
        insert_document("users", admin_user)

# Create default departments if none exist
def create_default_departments():
    departments_collection = get_collection("departments")
    if departments_collection is None:
        return
    
    if departments_collection.count_documents({}) == 0:
        default_departments = [
            {"name": "Cardiology", "head": "Dr. John Smith", "location": "Floor 2, Wing A"},
            {"name": "Neurology", "head": "Dr. Emily Johnson", "location": "Floor 3, Wing B"},
            {"name": "Pediatrics", "head": "Dr. Michael Brown", "location": "Floor 1, Wing C"},
            {"name": "Orthopedics", "head": "Dr. Sarah Davis", "location": "Floor 2, Wing B"},
            {"name": "Emergency", "head": "Dr. Robert Wilson", "location": "Ground Floor"}
        ]
        for dept in default_departments:
            insert_document("departments", dept)

# Create default rooms if none exist
def create_default_rooms():
    rooms_collection = get_collection("rooms")
    if rooms_collection is None:
        return
    
    if rooms_collection.count_documents({}) == 0:
        default_rooms = [
            {"number": "101", "type": "Examination", "department": "Cardiology", "capacity": 1},
            {"number": "102", "type": "Examination", "department": "Cardiology", "capacity": 1},
            {"number": "201", "type": "Examination", "department": "Neurology", "capacity": 1},
            {"number": "202", "type": "Examination", "department": "Neurology", "capacity": 1},
            {"number": "301", "type": "Examination", "department": "Pediatrics", "capacity": 1},
            {"number": "302", "type": "Examination", "department": "Pediatrics", "capacity": 1},
            {"number": "ER1", "type": "Emergency", "department": "Emergency", "capacity": 1},
            {"number": "ER2", "type": "Emergency", "department": "Emergency", "capacity": 1},
            {"number": "401", "type": "Surgery", "department": "Orthopedics", "capacity": 1},
            {"number": "402", "type": "Surgery", "department": "Orthopedics", "capacity": 1}
        ]
        for room in default_rooms:
            insert_document("rooms", room)

# Initialize default data
if db is not None:
    create_default_admin()
    create_default_departments()
    create_default_rooms()

# Helper functions for authentication
def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

def check_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed)

def check_admin_credentials(username, password):
    # Predefined admin credentials
    admin_username = "admin"
    admin_password = "admin123"
    
    return username == admin_username and password == admin_password

def register_user(username, password, role, email=None, phone=None):
    # Check if user already exists
    users_collection = get_collection("users")
    if users_collection is None:
        return False, "Database not connected"
    
    existing_user = users_collection.find_one({"username": username})
    if existing_user:
        return False, "Username already exists"
    
    # Hash password
    hashed_password = hash_password(password)
    
    # Create user
    user = {
        "username": username,
        "password": hashed_password,
        "role": role,
        "email": email,
        "phone": phone,
        "created_at": datetime.now()
    }
    
    # Add user to database
    success, message = insert_document("users", user)
    if not success:
        return False, message
    
    # If role is patient, create patient profile
    if role == "patient":
        patient = {
            "user_id": username,
            "name": "",
            "date_of_birth": "",
            "gender": "",
            "address": "",
            "emergency_contact": "",
            "blood_type": "",
            "allergies": "",
            "medical_history": ""
        }
        insert_document("patients", patient)
    
    # If role is doctor, create doctor profile
    elif role == "doctor":
        doctor = {
            "user_id": username,
            "name": "",
            "specialization": "",
            "license_number": "",
            "years_of_experience": 0,
            "contact_info": "",
            "department": ""
        }
        insert_document("doctors", doctor)
    
    # If role is nurse, create nurse profile
    elif role == "nurse":
        nurse = {
            "user_id": username,
            "name": "",
            "license_number": "",
            "years_of_experience": 0,
            "contact_info": "",
            "department": ""
        }
        insert_document("nurses", nurse)
    
    return True, "Registration successful"

def login_user(username, password):
    # Check if it's the admin login
    if check_admin_credentials(username, password):
        # Create admin user object
        admin_user = {
            "_id": "admin_id",
            "username": username,
            "role": "admin",
            "email": "admin@generalhospital.com",
            "phone": "+1 (555) 999-8888",
            "created_at": datetime.now()
        }
        return True, admin_user
    
    # Regular user login
    users_collection = get_collection("users")
    if users_collection is None:
        return False, "Database not connected"
    
    user = users_collection.find_one({"username": username})
    if user and check_password(password, user["password"]):
        # Convert ObjectId to string for serialization
        user["_id"] = str(user["_id"])
        return True, user
    else:
        return False, "Invalid username or password"

# Disease prediction model
@st.cache_resource
def get_disease_prediction_model():
    # In a real application, you would load a pre-trained model
    # For demo purposes, we'll create a more sophisticated model
    
    # Create sample data
    np.random.seed(42)
    n_samples = 2000
    
    # Features: age, gender (0: female, 1: male), blood_pressure, heart_rate, temperature, glucose_level, bmi, smoking, alcohol, family_history
    X = np.zeros((n_samples, 10))
    X[:, 0] = np.random.randint(18, 80, n_samples)  # age
    X[:, 1] = np.random.randint(0, 2, n_samples)    # gender
    X[:, 2] = np.random.randint(90, 180, n_samples) # blood_pressure
    X[:, 3] = np.random.randint(60, 100, n_samples) # heart_rate
    X[:, 4] = np.random.normal(37, 0.5, n_samples) # temperature
    X[:, 5] = np.random.randint(70, 200, n_samples) # glucose_level
    X[:, 6] = np.random.normal(25, 5, n_samples)   # bmi
    X[:, 7] = np.random.randint(0, 2, n_samples)   # smoking (0: no, 1: yes)
    X[:, 8] = np.random.randint(0, 2, n_samples)   # alcohol (0: no, 1: yes)
    X[:, 9] = np.random.randint(0, 2, n_samples)   # family_history (0: no, 1: yes)
    
    # Labels: 0: healthy, 1: diabetes, 2: hypertension, 3: heart disease, 4: respiratory infection
    y = np.zeros(n_samples)
    
    # More complex rules to create labels (this is just for demonstration)
    for i in range(n_samples):
        # Diabetes risk factors
        diabetes_score = 0
        if X[i, 5] > 140: diabetes_score += 3  # High glucose
        if X[i, 6] > 30: diabetes_score += 2   # High BMI
        if X[i, 9] == 1: diabetes_score += 1   # Family history
        if X[i, 0] > 45: diabetes_score += 1   # Age
        
        # Hypertension risk factors
        hypertension_score = 0
        if X[i, 2] > 140: hypertension_score += 3  # High blood pressure
        if X[i, 6] > 30: hypertension_score += 2   # High BMI
        if X[i, 7] == 1: hypertension_score += 1   # Smoking
        if X[i, 0] > 55: hypertension_score += 1   # Age
        
        # Heart disease risk factors
        heart_score = 0
        if X[i, 2] > 140: heart_score += 2  # High blood pressure
        if X[i, 5] > 140: heart_score += 2  # High glucose
        if X[i, 7] == 1: heart_score += 3   # Smoking
        if X[i, 8] == 1: heart_score += 1   # Alcohol
        if X[i, 9] == 1: heart_score += 2   # Family history
        if X[i, 0] > 50: heart_score += 1   # Age
        
        # Respiratory infection risk factors
        respiratory_score = 0
        if X[i, 4] > 37.5: respiratory_score += 2  # High temperature
        if X[i, 3] > 90: respiratory_score += 1    # High heart rate
        if X[i, 7] == 1: respiratory_score += 1    # Smoking
        
        # Assign label based on highest score
        scores = [diabetes_score, hypertension_score, heart_score, respiratory_score]
        max_score = max(scores)
        
        if max_score >= 3:
            y[i] = scores.index(max_score) + 1  # +1 because 0 is healthy
        # Otherwise healthy (0)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Train model
    model = RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42)
    model.fit(X_train_scaled, y_train)
    
    # Evaluate model
    y_pred = model.predict(X_test_scaled)
    accuracy = accuracy_score(y_test, y_pred)
    
    return model, scaler, accuracy

def predict_disease(model, scaler, age, gender, blood_pressure, heart_rate, temperature, glucose_level, bmi, smoking, alcohol, family_history):
    # Convert inputs to appropriate types
    gender_numeric = 1 if gender.lower() == "male" else 0
    smoking_numeric = 1 if smoking.lower() == "yes" else 0
    alcohol_numeric = 1 if alcohol.lower() == "yes" else 0
    family_history_numeric = 1 if family_history.lower() == "yes" else 0
    
    # Create feature array
    features = np.array([[age, gender_numeric, blood_pressure, heart_rate, temperature, 
                          glucose_level, bmi, smoking_numeric, alcohol_numeric, family_history_numeric]])
    
    # Scale features
    features_scaled = scaler.transform(features)
    
    # Predict probabilities
    probabilities = model.predict_proba(features_scaled)[0]
    
    # Get prediction (class with highest probability)
    prediction = np.argmax(probabilities)
    
    # Map prediction to disease name
    diseases = {
        0: "Healthy",
        1: "Diabetes",
        2: "Hypertension",
        3: "Heart Disease",
        4: "Respiratory Infection"
    }
    
    # Create result dictionary
    result = {
        "prediction": diseases.get(prediction, "Unknown"),
        "probabilities": {
            "Healthy": probabilities[0],
            "Diabetes": probabilities[1],
            "Hypertension": probabilities[2],
            "Heart Disease": probabilities[3],
            "Respiratory Infection": probabilities[4]
        },
        "risk_factors": []
    }
    
    # Identify risk factors
    if blood_pressure > 140:
        result["risk_factors"].append("High Blood Pressure")
    if glucose_level > 140:
        result["risk_factors"].append("High Glucose Level")
    if bmi > 30:
        result["risk_factors"].append("High BMI")
    if smoking_numeric == 1:
        result["risk_factors"].append("Smoking")
    if alcohol_numeric == 1:
        result["risk_factors"].append("Alcohol Consumption")
    if family_history_numeric == 1:
        result["risk_factors"].append("Family History")
    if age > 50:
        result["risk_factors"].append("Age Over 50")
    if temperature > 37.5:
        result["risk_factors"].append("Fever")
    if heart_rate > 90:
        result["risk_factors"].append("High Heart Rate")
    
    return result

# Risk assessment functions
def calculate_diabetes_risk(age, gender, bmi, glucose_level, family_history, blood_pressure):
    # Simplified diabetes risk calculation
    risk_score = 0
    
    # Age factor
    if age < 45:
        risk_score += 0
    elif age < 55:
        risk_score += 2
    else:
        risk_score += 3
    
    # Gender factor
    if gender.lower() == "male":
        risk_score += 1
    
    # BMI factor
    if bmi < 25:
        risk_score += 0
    elif bmi < 30:
        risk_score += 1
    else:
        risk_score += 3
    
    # Glucose level factor
    if glucose_level < 100:
        risk_score += 0
    elif glucose_level < 126:
        risk_score += 3
    else:
        risk_score += 5
    
    # Family history factor
    if family_history.lower() == "yes":
        risk_score += 3
    
    # Blood pressure factor
    if blood_pressure >= 140:
        risk_score += 2
    
    # Calculate risk percentage
    risk_percentage = min(95, risk_score * 10)
    
    # Determine risk category
    if risk_percentage < 20:
        risk_category = "Low"
    elif risk_percentage < 50:
        risk_category = "Moderate"
    else:
        risk_category = "High"
    
    return {
        "risk_score": risk_score,
        "risk_percentage": risk_percentage,
        "risk_category": risk_category
    }

def calculate_hypertension_risk(age, gender, bmi, blood_pressure, smoking, family_history):
    # Simplified hypertension risk calculation
    risk_score = 0
    
    # Age factor
    if age < 45:
        risk_score += 0
    elif age < 55:
        risk_score += 2
    else:
        risk_score += 3
    
    # Gender factor
    if gender.lower() == "male":
        risk_score += 1
    
    # BMI factor
    if bmi < 25:
        risk_score += 0
    elif bmi < 30:
        risk_score += 1
    else:
        risk_score += 3
    
    # Blood pressure factor
    if blood_pressure < 120:
        risk_score += 0
    elif blood_pressure < 140:
        risk_score += 2
    else:
        risk_score += 5
    
    # Smoking factor
    if smoking.lower() == "yes":
        risk_score += 3
    
    # Family history factor
    if family_history.lower() == "yes":
        risk_score += 2
    
    # Calculate risk percentage
    risk_percentage = min(95, risk_score * 10)
    
    # Determine risk category
    if risk_percentage < 20:
        risk_category = "Low"
    elif risk_percentage < 50:
        risk_category = "Moderate"
    else:
        risk_category = "High"
    
    return {
        "risk_score": risk_score,
        "risk_percentage": risk_percentage,
        "risk_category": risk_category
    }

def calculate_heart_disease_risk(age, gender, blood_pressure, cholesterol, smoking, diabetes, family_history):
    # Simplified heart disease risk calculation (based on Framingham Risk Score)
    risk_score = 0
    
    # Age factor
    if gender.lower() == "male":
        if age < 35:
            risk_score -= 1
        elif age < 40:
            risk_score += 0
        elif age < 45:
            risk_score += 1
        elif age < 50:
            risk_score += 2
        elif age < 55:
            risk_score += 3
        elif age < 60:
            risk_score += 4
        elif age < 65:
            risk_score += 5
        else:
            risk_score += 6
    else:  # female
        if age < 35:
            risk_score -= 9
        elif age < 40:
            risk_score -= 4
        elif age < 45:
            risk_score += 0
        elif age < 50:
            risk_score += 3
        elif age < 55:
            risk_score += 6
        elif age < 60:
            risk_score += 7
        elif age < 65:
            risk_score += 8
        else:
            risk_score += 8
    
    # Total cholesterol factor
    if cholesterol < 160:
        risk_score -= 3
    elif cholesterol < 200:
        risk_score += 0
    elif cholesterol < 240:
        risk_score += 1
    elif cholesterol < 280:
        risk_score += 2
    else:
        risk_score += 3
    
    # Blood pressure factor
    if blood_pressure < 120:
        risk_score += 0
    elif blood_pressure < 130:
        risk_score += 1
    elif blood_pressure < 140:
        risk_score += 2
    elif blood_pressure < 160:
        risk_score += 3
    else:
        risk_score += 4
    
    # Smoking factor
    if smoking.lower() == "yes":
        risk_score += 2
    
    # Diabetes factor
    if diabetes.lower() == "yes":
        risk_score += 2
    
    # Family history factor
    if family_history.lower() == "yes":
        risk_score += 1
    
    # Calculate risk percentage
    if gender.lower() == "male":
        risk_percentage = min(95, risk_score * 4)
    else:
        risk_percentage = min(95, risk_score * 3)
    
    # Determine risk category
    if risk_percentage < 10:
        risk_category = "Low"
    elif risk_percentage < 20:
        risk_category = "Moderate"
    else:
        risk_category = "High"
    
    return {
        "risk_score": risk_score,
        "risk_percentage": risk_percentage,
        "risk_category": risk_category
    }

def assess_chronic_disease_risk(age, gender, blood_pressure, heart_rate, temperature, glucose_level, bmi, smoking, alcohol, family_history, cholesterol=None):
    # Calculate risks for different chronic diseases
    diabetes_risk = calculate_diabetes_risk(age, gender, bmi, glucose_level, family_history, blood_pressure)
    hypertension_risk = calculate_hypertension_risk(age, gender, bmi, blood_pressure, smoking, family_history)
    
    # For heart disease risk, we need cholesterol level
    if cholesterol is None:
        # Use a default value if not provided
        cholesterol = 180
    
    heart_disease_risk = calculate_heart_disease_risk(age, gender, blood_pressure, cholesterol, smoking, 
                                                      "yes" if glucose_level > 126 else "no", family_history)
    
    # Generate overall risk profile
    risk_profile = {
        'diabetes': diabetes_risk,
        'hypertension': hypertension_risk,
        'heart_disease': heart_disease_risk,
        'overall_risk': max(diabetes_risk['risk_percentage'], hypertension_risk['risk_percentage'], heart_disease_risk['risk_percentage'])
    }
    
    # Determine overall risk category
    if risk_profile['overall_risk'] < 20:
        overall_category = "Low"
    elif risk_profile['overall_risk'] < 50:
        overall_category = "Moderate"
    else:
        overall_category = "High"
    
    risk_profile['overall_category'] = overall_category
    
    return risk_profile

# Symptom analysis functions
def preprocess_text(text):
    # Convert to lowercase
    text = text.lower()
    
    # Remove punctuation
    text = re.sub(r'[^\w\s]', '', text)
    
    # Tokenize
    tokens = word_tokenize(text)
    
    # Remove stopwords
    stop_words = set(stopwords.words('english'))
    tokens = [word for word in tokens if word not in stop_words]
    
    # Lemmatize
    lemmatizer = WordNetLemmatizer()
    tokens = [lemmatizer.lemmatize(word) for word in tokens]
    
    return tokens

def extract_medical_entities(tokens):
    # In a real application, this would use a medical NER model
    # For demo purposes, we'll use a simple keyword matching approach
    
    medical_keywords = {
        'symptoms': ['fever', 'cough', 'headache', 'nausea', 'vomiting', 'diarrhea', 'fatigue', 'pain', 'chest pain', 
                    'shortness of breath', 'dizziness', 'rash', 'swelling', 'weight loss', 'weight gain'],
        'body_parts': ['head', 'chest', 'abdomen', 'back', 'arm', 'leg', 'throat', 'ear', 'eye', 'nose'],
        'severity': ['mild', 'moderate', 'severe', 'intense', 'slight', 'extreme'],
        'duration': ['days', 'weeks', 'months', 'years', 'hours', 'minutes'],
        'frequency': ['constant', 'intermittent', 'occasional', 'frequent', 'rare']
    }
    
    entities = {
        'symptoms': [],
        'body_parts': [],
        'severity': None,
        'duration': None,
        'frequency': None
    }
    
    for token in tokens:
        for category, keywords in medical_keywords.items():
            if token in keywords:
                if category == 'symptoms':
                    entities['symptoms'].append(token)
                elif category == 'body_parts':
                    entities['body_parts'].append(token)
                elif category in ['severity', 'duration', 'frequency']:
                    entities[category] = token
    
    return entities

def classify_symptoms(entities):
    # In a real application, this would use a trained classifier
    # For demo purposes, we'll use simple rules
    
    symptom_categories = {
        'respiratory': [],
        'cardiovascular': [],
        'gastrointestinal': [],
        'neurological': [],
        'other': []
    }
    
    respiratory_symptoms = ['cough', 'shortness of breath', 'chest pain']
    cardiovascular_symptoms = ['chest pain', 'dizziness', 'swelling']
    gastrointestinal_symptoms = ['nausea', 'vomiting', 'diarrhea', 'abdominal pain']
    neurological_symptoms = ['headache', 'dizziness', 'fatigue']
    
    for symptom in entities['symptoms']:
        if symptom in respiratory_symptoms:
            symptom_categories['respiratory'].append(symptom)
        elif symptom in cardiovascular_symptoms:
            symptom_categories['cardiovascular'].append(symptom)
        elif symptom in gastrointestinal_symptoms:
            symptom_categories['gastrointestinal'].append(symptom)
        elif symptom in neurological_symptoms:
            symptom_categories['neurological'].append(symptom)
        else:
            symptom_categories['other'].append(symptom)
    
    return symptom_categories

def analyze_symptoms(symptom_text):
    # Preprocess text
    tokens = preprocess_text(symptom_text)
    
    # Extract medical entities
    entities = extract_medical_entities(tokens)
    
    # Classify symptoms
    symptom_categories = classify_symptoms(entities)
    
    # Generate structured symptom data
    structured_symptoms = {
        'symptoms': entities['symptoms'],
        'body_parts': entities['body_parts'],
        'severity': entities['severity'],
        'duration': entities['duration'],
        'frequency': entities['frequency'],
        'categories': symptom_categories
    }
    
    return structured_symptoms

# Medical image analysis functions
def preprocess_image(img):
    # Resize image
    img = img.resize((224, 224))
    
    # Convert to RGB if not already
    if img.mode != 'RGB':
        img = img.convert('RGB')
    
    # Convert to array
    img_array = np.array(img)
    
    # Normalize
    img_array = img_array / 255.0
    
    # Expand dimensions for model input
    img_array = np.expand_dims(img_array, axis=0)
    
    return img_array

def load_medical_imaging_model():
    # In a real application, you would load a pre-trained medical imaging model
    # For demo purposes, we'll use a pre-trained ResNet50 model
    
    model = models.resnet50(pretrained=True)
    model.eval()
    
    return model

def analyze_medical_image(img, model):
    # Preprocess image
    processed_img = preprocess_image(img)
    
    # Convert to tensor
    img_tensor = torch.from_numpy(processed_img).float().permute(0, 3, 1, 2)
    
    # Make prediction
    with torch.no_grad():
        outputs = model(img_tensor)
    
    # Get top predictions
    _, indices = torch.topk(outputs, 5)
    probabilities = torch.nn.functional.softmax(outputs, dim=1)[0]
    
    # Get class names (using ImageNet classes for demo)
    with open('imagenet_classes.txt') as f:
        classes = [line.strip() for line in f.readlines()]
    
    # Format results
    results = []
    for i in range(5):
        class_idx = indices[0][i].item()
        class_name = classes[class_idx]
        probability = probabilities[class_idx].item()
        results.append({
            'class': class_name,
            'probability': probability
        })
    
    return results

# IoT wearable data functions
def process_wearable_data(device_id, time_range):
    # In a real application, this would fetch data from an IoT platform
    # For demo purposes, we'll generate synthetic data
    
    # Generate time series data
    num_points = 24 * 60  # 24 hours of minute-by-minute data
    timestamps = pd.date_range(start=datetime.now() - timedelta(days=1), periods=num_points, freq='min')
    
    # Generate synthetic data
    heart_rate = np.random.normal(75, 10, num_points)
    steps = np.random.poisson(5, num_points)
    sleep_data = np.zeros(num_points)
    sleep_data[18*60:22*60] = 1  # Simulate sleep from 6 PM to 10 PM
    
    # Create DataFrame
    data = pd.DataFrame({
        'timestamp': timestamps,
        'heart_rate': heart_rate,
        'steps': steps,
        'sleep': sleep_data
    })
    
    return data

def extract_time_series_features(data):
    # Extract statistical features
    features = {
        'heart_rate_mean': data['heart_rate'].mean(),
        'heart_rate_std': data['heart_rate'].std(),
        'heart_rate_min': data['heart_rate'].min(),
        'heart_rate_max': data['heart_rate'].max(),
        'steps_total': data['steps'].sum(),
        'sleep_hours': data['sleep'].sum() / 60,  # Convert minutes to hours
        'active_hours': (data['steps'] > 0).sum() / 60  # Convert minutes to hours
    }
    
    return features

def detect_anomalies(features):
    # In a real application, this would use an anomaly detection algorithm
    # For demo purposes, we'll use simple thresholding
    
    anomalies = []
    
    # Heart rate anomalies
    if features['heart_rate_mean'] > 100:
        anomalies.append({
            'type': 'High Heart Rate',
            'value': features['heart_rate_mean'],
            'threshold': 100
        })
    elif features['heart_rate_mean'] < 60:
        anomalies.append({
            'type': 'Low Heart Rate',
            'value': features['heart_rate_mean'],
            'threshold': 60
        })
    
    # Activity anomalies
    if features['steps_total'] < 1000:
        anomalies.append({
            'type': 'Low Activity',
            'value': features['steps_total'],
            'threshold': 1000
        })
    
    # Sleep anomalies
    if features['sleep_hours'] < 6:
        anomalies.append({
            'type': 'Insufficient Sleep',
            'value': features['sleep_hours'],
            'threshold': 6
        })
    
    return anomalies

# Appointment management functions
def create_appointment(patient_id, doctor_id, date, time, reason):
    # Check if slot is available
    appointments_collection = get_collection("appointments")
    if appointments_collection is None:
        return False, "Database not connected"
    
    existing_appointment = appointments_collection.find_one({
        "doctor_id": doctor_id,
        "date": date,
        "time": time
    })
    
    if existing_appointment:
        return False, "Time slot not available"
    
    # Create appointment
    appointment = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "date": date,
        "time": time,
        "reason": reason,
        "status": "scheduled",
        "created_at": datetime.now()
    }
    
    # Add to database
    success, message = insert_document("appointments", appointment)
    return success, message

def get_appointments(user_id, role):
    appointments_collection = get_collection("appointments")
    if appointments_collection is None:
        return []
    
    if role == "patient":
        appointments = list(appointments_collection.find({"patient_id": user_id}))
    elif role == "doctor":
        appointments = list(appointments_collection.find({"doctor_id": user_id}))
    elif role == "admin":
        appointments = list(appointments_collection.find({}))
    else:
        appointments = []
    
    # Convert ObjectId to string for serialization
    for appt in appointments:
        appt["_id"] = str(appt["_id"])
    
    return appointments

def get_available_slots(doctor_id, date):
    # Define available time slots
    all_slots = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", 
                 "14:00", "14:30", "15:00", "15:30", "16:00", "16:30"]
    
    # Get booked slots
    appointments_collection = get_collection("appointments")
    if appointments_collection is None:
        return all_slots
    
    booked_appointments = appointments_collection.find({
        "doctor_id": doctor_id,
        "date": date
    })
    
    booked_slots = [appt["time"] for appt in booked_appointments]
    
    # Return available slots
    return [slot for slot in all_slots if slot not in booked_slots]

# Health record management
def add_health_record(patient_id, recorded_by, record_type, value, notes=""):
    record = {
        "patient_id": patient_id,
        "recorded_by": recorded_by,
        "record_type": record_type,
        "value": value,
        "notes": notes,
        "timestamp": datetime.now()
    }
    
    success, message = insert_document("health_records", record)
    return success, message

def get_health_records(patient_id):
    health_records_collection = get_collection("health_records")
    if health_records_collection is None:
        return []
    
    records = list(health_records_collection.find({"patient_id": patient_id}))
    
    # Convert ObjectId to string for serialization
    for record in records:
        record["_id"] = str(record["_id"])
    
    return records

# Prescription management
def create_prescription(doctor_id, patient_id, medication, dosage, frequency, duration, instructions):
    prescription = {
        "doctor_id": doctor_id,
        "patient_id": patient_id,
        "medication": medication,
        "dosage": dosage,
        "frequency": frequency,
        "duration": duration,
        "instructions": instructions,
        "created_at": datetime.now(),
        "status": "active"
    }
    
    success, message = insert_document("prescriptions", prescription)
    return success, message

def get_prescriptions(patient_id):
    prescriptions_collection = get_collection("prescriptions")
    if prescriptions_collection is None:
        return []
    
    prescriptions = list(prescriptions_collection.find({"patient_id": patient_id}))
    
    # Convert ObjectId to string for serialization
    for prescription in prescriptions:
        prescription["_id"] = str(prescription["_id"])
    
    return prescriptions

# Disease prediction and risk assessment management
def add_disease_prediction(patient_id, predicted_by, prediction, probabilities, risk_factors, notes=""):
    prediction_record = {
        "patient_id": patient_id,
        "predicted_by": predicted_by,
        "prediction": prediction,
        "probabilities": probabilities,
        "risk_factors": risk_factors,
        "notes": notes,
        "timestamp": datetime.now()
    }
    
    success, message = insert_document("disease_predictions", prediction_record)
    return success, message

def get_disease_predictions(patient_id):
    disease_predictions_collection = get_collection("disease_predictions")
    if disease_predictions_collection is None:
        return []
    
    predictions = list(disease_predictions_collection.find({"patient_id": patient_id}))
    
    # Convert ObjectId to string for serialization
    for prediction in predictions:
        prediction["_id"] = str(prediction["_id"])
    
    return predictions

def add_risk_assessment(patient_id, assessed_by, risk_profile, notes=""):
    assessment = {
        "patient_id": patient_id,
        "assessed_by": assessed_by,
        "risk_profile": risk_profile,
        "notes": notes,
        "timestamp": datetime.now()
    }
    
    success, message = insert_document("risk_assessments", assessment)
    return success, message

def get_risk_assessments(patient_id):
    risk_assessments_collection = get_collection("risk_assessments")
    if risk_assessments_collection is None:
        return []
    
    assessments = list(risk_assessments_collection.find({"patient_id": patient_id}))
    
    # Convert ObjectId to string for serialization
    for assessment in assessments:
        assessment["_id"] = str(assessment["_id"])
    
    return assessments

# Medical image management
def add_medical_image(patient_id, uploaded_by, image_type, image_data, notes=""):
    image_record = {
        "patient_id": patient_id,
        "uploaded_by": uploaded_by,
        "image_type": image_type,
        "image_data": image_data,
        "notes": notes,
        "timestamp": datetime.now()
    }
    
    success, message = insert_document("medical_images", image_record)
    return success, message

def get_medical_images(patient_id):
    medical_images_collection = get_collection("medical_images")
    if medical_images_collection is None:
        return []
    
    images = list(medical_images_collection.find({"patient_id": patient_id}))
    
    # Convert ObjectId to string for serialization
    for image in images:
        image["_id"] = str(image["_id"])
    
    return images

# Wearable data management
def add_wearable_data(patient_id, device_id, data_type, data_value, timestamp=None):
    if timestamp is None:
        timestamp = datetime.now()
    
    data_record = {
        "patient_id": patient_id,
        "device_id": device_id,
        "data_type": data_type,
        "data_value": data_value,
        "timestamp": timestamp
    }
    
    success, message = insert_document("wearable_data", data_record)
    return success, message

def get_wearable_data(patient_id, data_type=None, start_date=None, end_date=None):
    wearable_data_collection = get_collection("wearable_data")
    if wearable_data_collection is None:
        return []
    
    query = {"patient_id": patient_id}
    
    if data_type is not None:
        query["data_type"] = data_type
    
    if start_date is not None:
        query["timestamp"] = {"$gte": start_date}
    
    if end_date is not None:
        if "timestamp" in query:
            query["timestamp"]["$lte"] = end_date
        else:
            query["timestamp"] = {"$lte": end_date}
    
    data = list(wearable_data_collection.find(query))
    
    # Convert ObjectId to string for serialization
    for record in data:
        record["_id"] = str(record["_id"])
    
    return data

# User profile management
def update_patient_profile(patient_id, name, date_of_birth, gender, address, emergency_contact, blood_type, allergies, medical_history):
    patients_collection = get_collection("patients")
    if patients_collection is None:
        return False, "Database not connected"
    
    update_data = {
        "name": name,
        "date_of_birth": date_of_birth,
        "gender": gender,
        "address": address,
        "emergency_contact": emergency_contact,
        "blood_type": blood_type,
        "allergies": allergies,
        "medical_history": medical_history
    }
    
    success, message = update_document("patients", {"user_id": patient_id}, update_data)
    return success, message

def update_doctor_profile(doctor_id, name, specialization, license_number, years_of_experience, contact_info, department):
    doctors_collection = get_collection("doctors")
    if doctors_collection is None:
        return False, "Database not connected"
    
    update_data = {
        "name": name,
        "specialization": specialization,
        "license_number": license_number,
        "years_of_experience": years_of_experience,
        "contact_info": contact_info,
        "department": department
    }
    
    success, message = update_document("doctors", {"user_id": doctor_id}, update_data)
    return success, message

def update_nurse_profile(nurse_id, name, license_number, years_of_experience, contact_info, department):
    nurses_collection = get_collection("nurses")
    if nurses_collection is None:
        return False, "Database not connected"
    
    update_data = {
        "name": name,
        "license_number": license_number,
        "years_of_experience": years_of_experience,
        "contact_info": contact_info,
        "department": department
    }
    
    success, message = update_document("nurses", {"user_id": nurse_id}, update_data)
    return success, message

# Department management
def add_department(name, head, location):
    department = {
        "name": name,
        "head": head,
        "location": location
    }
    
    success, message = insert_document("departments", department)
    return success, message

def update_department(department_id, name, head, location):
    departments_collection = get_collection("departments")
    if departments_collection is None:
        return False, "Database not connected"
    
    update_data = {
        "name": name,
        "head": head,
        "location": location
    }
    
    success, message = update_document("departments", {"_id": ObjectId(department_id)}, update_data)
    return success, message

def delete_department(department_id):
    departments_collection = get_collection("departments")
    if departments_collection is None:
        return False, "Database not connected"
    
    success, message = delete_document("departments", {"_id": ObjectId(department_id)})
    return success, message

# Room management
def add_room(number, type, department, capacity):
    room = {
        "number": number,
        "type": type,
        "department": department,
        "capacity": capacity
    }
    
    success, message = insert_document("rooms", room)
    return success, message

def update_room(room_id, number, type, department, capacity):
    rooms_collection = get_collection("rooms")
    if rooms_collection is None:
        return False, "Database not connected"
    
    update_data = {
        "number": number,
        "type": type,
        "department": department,
        "capacity": capacity
    }
    
    success, message = update_document("rooms", {"_id": ObjectId(room_id)}, update_data)
    return success, message

def delete_room(room_id):
    rooms_collection = get_collection("rooms")
    if rooms_collection is None:
        return False, "Database not connected"
    
    success, message = delete_document("rooms", {"_id": ObjectId(room_id)})
    return success, message

# System configuration management
def get_system_config():
    config_collection = get_collection("system_config")
    if config_collection is None:
        return {
            "hospital_name": "General Hospital",
            "address": "123 Healthcare Ave, Medical City",
            "phone": "+1 (555) 123-4567",
            "email": "info@generalhospital.com",
            "working_hours": "Monday - Friday: 8:00 AM - 6:00 PM",
            "appointment_duration": 30,  # in minutes
            "max_appointments_per_day": 12,
            "auto_backup": True,
            "backup_frequency": "daily",
            "notification_enabled": True,
            "sms_notifications": True,
            "email_notifications": True
        }
    
    config = config_collection.find_one()
    if config:
        # Convert ObjectId to string for serialization
        config["_id"] = str(config["_id"])
        return config
    else:
        default_config = {
            "hospital_name": "General Hospital",
            "address": "123 Healthcare Ave, Medical City",
            "phone": "+1 (555) 123-4567",
            "email": "info@generalhospital.com",
            "working_hours": "Monday - Friday: 8:00 AM - 6:00 PM",
            "appointment_duration": 30,  # in minutes
            "max_appointments_per_day": 12,
            "auto_backup": True,
            "backup_frequency": "daily",
            "notification_enabled": True,
            "sms_notifications": True,
            "email_notifications": True
        }
        insert_document("system_config", default_config)
        return default_config

def update_system_config(config):
    config_collection = get_collection("system_config")
    if config_collection is None:
        return False, "Database not connected"
    
    # Get the existing config document
    existing_config = config_collection.find_one()
    if existing_config:
        success, message = update_document("system_config", {"_id": existing_config["_id"]}, config)
    else:
        success, message = insert_document("system_config", config)
    
    return success, message

# No-show prediction
def predict_no_show_risk(appointment_data):
    # In a real application, this would use a trained model
    # For demo purposes, we'll use a simple heuristic
    
    # Extract features
    patient_id = appointment_data["patient_id"]
    doctor_id = appointment_data["doctor_id"]
    date = appointment_data["date"]
    time = appointment_data["time"]
    
    # Get patient history
    appointments_collection = get_collection("appointments")
    if appointments_collection is None:
        return {
            "probability": 0.1,
            "risk_category": "Low",
            "factors": {
                "patient_history": 0.1,
                "day_of_week": 0.0,
                "time_of_day": 0.0
            }
        }
    
    patient_appointments = list(appointments_collection.find({"patient_id": patient_id}))
    
    # Calculate no-show rate for this patient
    no_show_count = sum(1 for appt in patient_appointments if appt["status"] == "no-show")
    total_count = len(patient_appointments)
    
    if total_count > 0:
        patient_no_show_rate = no_show_count / total_count
    else:
        patient_no_show_rate = 0.1  # Default rate
    
    # Get day of week
    appointment_date = datetime.strptime(date, "%Y-%m-%d")
    day_of_week = appointment_date.weekday()
    
    # Adjust risk based on day of week
    if day_of_week >= 5:  # Weekend
        day_risk = 0.3
    else:
        day_risk = 0.1
    
    # Adjust risk based on time of day
    if time >= "16:00":  # Late appointments
        time_risk = 0.2
    else:
        time_risk = 0.1
    
    # Calculate overall risk
    no_show_probability = min(0.9, patient_no_show_rate + day_risk + time_risk)
    
    # Generate risk category
    if no_show_probability < 0.3:
        risk_category = "Low"
    elif no_show_probability < 0.7:
        risk_category = "Medium"
    else:
        risk_category = "High"
    
    return {
        "probability": no_show_probability,
        "risk_category": risk_category,
        "factors": {
            "patient_history": patient_no_show_rate,
            "day_of_week": day_risk,
            "time_of_day": time_risk
        }
    }

# Main application
def main():
    # Set page config
    st.set_page_config(
        page_title="Healthcare Patient Management System",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # Initialize session state variables
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if "user" not in st.session_state:
        st.session_state.user = None
    if "current_page" not in st.session_state:
        st.session_state.current_page = "Home"
    
    # Add theme toggle
    theme = st.sidebar.selectbox("Theme", ["Light", "Dark"])
    if theme == "Dark":
        st.markdown("""
        <style>
        .stApp {
            background-color: #1E1E1E;
            color: white;
        }
        </style>
        """, unsafe_allow_html=True)
    
    # Sidebar navigation
    st.sidebar.title("Healthcare Management System")
    
    if st.session_state.logged_in:
        # User is logged in
        user = st.session_state.user
        
        # Display user info
        st.sidebar.write(f"Logged in as: {user['username']}")
        st.sidebar.write(f"Role: {user['role'].capitalize()}")
        
        # Navigation based on role
        if user["role"] == "admin":
            pages = ["Home", "Dashboard", "User Management", "Department Management", "Room Management", 
                     "Hospital Management", "System Configuration", "Appointments", "Analytics", "Disease Prediction"]
        elif user["role"] == "doctor":
            pages = ["Home", "Dashboard", "Appointments", "Patients", "Prescriptions", "Health Records", "Disease Prediction", "Medical Imaging"]
        elif user["role"] == "patient":
            pages = ["Home", "Dashboard", "Appointments", "Health Records", "Prescriptions", "Profile", "Disease Prediction", "Wearable Data"]
        elif user["role"] == "nurse":
            pages = ["Home", "Dashboard", "Appointments", "Patients", "Health Records", "Disease Prediction"]
        
        # Page selection
        selected_page = st.sidebar.selectbox("Navigate", pages)
        st.session_state.current_page = selected_page
        
        # Logout button
        if st.sidebar.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.user = None
            st.rerun()
    
    else:
        # User is not logged in
        auth_option = st.sidebar.radio("Select Option", ["Login", "Register"])
        st.session_state.current_page = auth_option
    
    # Page content based on current page
    if st.session_state.logged_in:
        user = st.session_state.user
        
        if st.session_state.current_page == "Home":
            st.title(f"Welcome to Healthcare Management System")
            st.write(f"Hello, {user['username']}! You are logged in as a {user['role']}.")
            
            # Display some basic information based on role
            if user["role"] == "patient":
                st.subheader("Quick Actions")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    if st.button("Book Appointment"):
                        st.session_state.current_page = "Appointments"
                        st.rerun()
                with col2:
                    if st.button("View Health Records"):
                        st.session_state.current_page = "Health Records"
                        st.rerun()
                with col3:
                    if st.button("Disease Prediction"):
                        st.session_state.current_page = "Disease Prediction"
                        st.rerun()
                with col4:
                    if st.button("Wearable Data"):
                        st.session_state.current_page = "Wearable Data"
                        st.rerun()
            
            elif user["role"] == "doctor":
                st.subheader("Today's Appointments")
                today = datetime.now().strftime("%Y-%m-%d")
                appointments = get_appointments(user["username"], "doctor")
                today_appointments = [appt for appt in appointments if appt["date"] == today]
                
                if today_appointments:
                    for appt in today_appointments:
                        st.write(f"- {appt['time']}: Patient ID: {appt['patient_id']}, Reason: {appt['reason']}")
                else:
                    st.write("No appointments scheduled for today.")
            
            elif user["role"] == "admin":
                st.subheader("System Overview")
                
                # Get system statistics
                users_collection = get_collection("users")
                patients_collection = get_collection("patients")
                doctors_collection = get_collection("doctors")
                nurses_collection = get_collection("nurses")
                appointments_collection = get_collection("appointments")
                departments_collection = get_collection("departments")
                rooms_collection = get_collection("rooms")
                
                # Calculate metrics
                total_users = users_collection.count_documents({}) if users_collection is not None else 0
                total_patients = patients_collection.count_documents({}) if patients_collection is not None else 0
                total_doctors = doctors_collection.count_documents({}) if doctors_collection is not None else 0
                total_nurses = nurses_collection.count_documents({}) if nurses_collection is not None else 0
                total_appointments = appointments_collection.count_documents({}) if appointments_collection is not None else 0
                total_departments = departments_collection.count_documents({}) if departments_collection is not None else 0
                total_rooms = rooms_collection.count_documents({}) if rooms_collection is not None else 0
                
                # Today's appointments
                today = datetime.now().strftime("%Y-%m-%d")
                today_appointments = appointments_collection.count_documents({"date": today}) if appointments_collection is not None else 0
                
                # Display metrics in a grid
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Users", total_users)
                with col2:
                    st.metric("Total Patients", total_patients)
                with col3:
                    st.metric("Total Staff", total_doctors + total_nurses)
                with col4:
                    st.metric("Total Appointments", total_appointments)
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Departments", total_departments)
                with col2:
                    st.metric("Rooms", total_rooms)
                with col3:
                    st.metric("Today's Appointments", today_appointments)
                with col4:
                    st.metric("System Status", "✅ Operational" if db is not None else "❌ Disconnected")
                
                # Hospital Information
                system_config = get_system_config()
                st.subheader("Hospital Information")
                st.write(f"**Hospital Name:** {system_config['hospital_name']}")
                st.write(f"**Address:** {system_config['address']}")
                st.write(f"**Phone:** {system_config['phone']}")
                st.write(f"**Email:** {system_config['email']}")
                st.write(f"**Working Hours:** {system_config['working_hours']}")
                
                # Recent Activities
                st.subheader("Recent Activities")
                
                # Recent appointments
                if appointments_collection is not None:
                    recent_appointments = list(appointments_collection.find().sort("created_at", -1).limit(5))
                    if recent_appointments:
                        st.write("**Recent Appointments:**")
                        for appt in recent_appointments:
                            st.write(f"- {appt['date']} at {appt['time']}: {appt['patient_id']} with Dr. {appt['doctor_id']}")
                
                # Recent user registrations
                if users_collection is not None:
                    recent_users = list(users_collection.find().sort("created_at", -1).limit(5))
                    if recent_users:
                        st.write("**New User Registrations:**")
                        for user in recent_users:
                            st.write(f"- {user['username']} ({user['role']}) registered on {user['created_at'].strftime('%Y-%m-%d')}")
                
                # Quick Actions
                st.subheader("Quick Actions")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    if st.button("User Management"):
                        st.session_state.current_page = "User Management"
                        st.rerun()
                with col2:
                    if st.button("Department Management"):
                        st.session_state.current_page = "Department Management"
                        st.rerun()
                with col3:
                    if st.button("Room Management"):
                        st.session_state.current_page = "Room Management"
                        st.rerun()
                with col4:
                    if st.button("System Configuration"):
                        st.session_state.current_page = "System Configuration"
                        st.rerun()
        
        elif st.session_state.current_page == "Dashboard":
            st.title("Dashboard")
            
            if user["role"] == "patient":
                # Patient dashboard
                st.subheader("Your Health Overview")
                
                # Get patient profile
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patient_profile = patients_collection.find_one({"user_id": user["username"]})
                    
                    if patient_profile:
                        st.write(f"Name: {patient_profile['name']}")
                        st.write(f"Date of Birth: {patient_profile['date_of_birth']}")
                        st.write(f"Blood Type: {patient_profile['blood_type']}")
                        st.write(f"Allergies: {patient_profile['allergies']}")
                
                # Recent health records
                st.subheader("Recent Health Records")
                health_records = get_health_records(user["username"])
                
                if health_records:
                    # Convert to DataFrame for display
                    records_df = pd.DataFrame(health_records)
                    records_df = records_df.sort_values(by="timestamp", ascending=False).head(5)
                    st.dataframe(records_df[["record_type", "value", "timestamp"]])
                else:
                    st.write("No health records found.")
                
                # Upcoming appointments
                st.subheader("Upcoming Appointments")
                appointments = get_appointments(user["username"], "patient")
                today = datetime.now().strftime("%Y-%m-%d")
                upcoming_appointments = [appt for appt in appointments if appt["date"] >= today and appt["status"] == "scheduled"]
                
                if upcoming_appointments:
                    for appt in upcoming_appointments:
                        st.write(f"- {appt['date']} at {appt['time']}: Dr. {appt['doctor_id']}, Reason: {appt['reason']}")
                else:
                    st.write("No upcoming appointments.")
                
                # Recent disease predictions
                st.subheader("Recent Disease Predictions")
                predictions = get_disease_predictions(user["username"])
                
                if predictions:
                    # Convert to DataFrame for display
                    predictions_df = pd.DataFrame(predictions)
                    predictions_df = predictions_df.sort_values(by="timestamp", ascending=False).head(3)
                    st.dataframe(predictions_df[["prediction", "timestamp"]])
                else:
                    st.write("No disease predictions found.")
                
                # Risk assessment summary
                st.subheader("Risk Assessment Summary")
                risk_assessments = get_risk_assessments(user["username"])
                
                if risk_assessments:
                    latest_assessment = risk_assessments[-1]
                    risk_profile = latest_assessment["risk_profile"]
                    
                    st.write(f"Overall Risk: {risk_profile['overall_category']} ({risk_profile['overall_risk']:.1f}%)")
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Diabetes Risk", f"{risk_profile['diabetes']['risk_category']} ({risk_profile['diabetes']['risk_percentage']:.1f}%)")
                    with col2:
                        st.metric("Hypertension Risk", f"{risk_profile['hypertension']['risk_category']} ({risk_profile['hypertension']['risk_percentage']:.1f}%)")
                    with col3:
                        st.metric("Heart Disease Risk", f"{risk_profile['heart_disease']['risk_category']} ({risk_profile['heart_disease']['risk_percentage']:.1f}%)")
                else:
                    st.write("No risk assessments found.")
            
            elif user["role"] == "doctor":
                # Doctor dashboard
                st.subheader("Your Dashboard")
                
                # Get doctor profile
                doctors_collection = get_collection("doctors")
                if doctors_collection is not None:
                    doctor_profile = doctors_collection.find_one({"user_id": user["username"]})
                    
                    if doctor_profile:
                        st.write(f"Name: Dr. {doctor_profile['name']}")
                        st.write(f"Specialization: {doctor_profile['specialization']}")
                        st.write(f"Department: {doctor_profile['department']}")
                
                # Today's appointments
                st.subheader("Today's Appointments")
                today = datetime.now().strftime("%Y-%m-%d")
                appointments = get_appointments(user["username"], "doctor")
                today_appointments = [appt for appt in appointments if appt["date"] == today]
                
                if today_appointments:
                    # Convert to DataFrame for display
                    appts_df = pd.DataFrame(today_appointments)
                    st.dataframe(appts_df[["patient_id", "time", "reason", "status"]])
                else:
                    st.write("No appointments scheduled for today.")
                
                # Recent health records you've recorded
                st.subheader("Recent Health Records You've Recorded")
                health_records_collection = get_collection("health_records")
                if health_records_collection is not None:
                    health_records = list(health_records_collection.find({"recorded_by": user["username"]}))
                    
                    if health_records:
                        # Convert to DataFrame for display
                        records_df = pd.DataFrame(health_records)
                        records_df = records_df.sort_values(by="timestamp", ascending=False).head(5)
                        st.dataframe(records_df[["patient_id", "record_type", "value", "timestamp"]])
                    else:
                        st.write("No health records found.")
                else:
                    st.write("No health records found.")
                
                # Recent disease predictions you've made
                st.subheader("Recent Disease Predictions You've Made")
                disease_predictions_collection = get_collection("disease_predictions")
                if disease_predictions_collection is not None:
                    predictions = list(disease_predictions_collection.find({"predicted_by": user["username"]}))
                    
                    if predictions:
                        # Convert to DataFrame for display
                        predictions_df = pd.DataFrame(predictions)
                        predictions_df = predictions_df.sort_values(by="timestamp", ascending=False).head(5)
                        st.dataframe(predictions_df[["patient_id", "prediction", "timestamp"]])
                    else:
                        st.write("No disease predictions found.")
                else:
                    st.write("No disease predictions found.")
            
            elif user["role"] == "admin":
                # Admin dashboard
                st.subheader("System Analytics")
                
                # User statistics
                col1, col2 = st.columns(2)
                with col1:
                    st.subheader("User Distribution by Role")
                    users_collection = get_collection("users")
                    if users_collection is not None:
                        roles = {}
                        for user in users_collection.find({}, {"role": 1}):
                            role = user["role"]
                            roles[role] = roles.get(role, 0) + 1
                        
                        fig = px.pie(values=list(roles.values()), names=list(roles.keys()))
                        st.plotly_chart(fig, use_container_width=True)
                
                with col2:
                    st.subheader("Appointments by Status")
                    appointments_collection = get_collection("appointments")
                    if appointments_collection is not None:
                        statuses = {}
                        for appt in appointments_collection.find({}, {"status": 1}):
                            status = appt["status"]
                            statuses[status] = statuses.get(status, 0) + 1
                        
                        fig = px.bar(x=list(statuses.keys()), y=list(statuses.values()))
                        st.plotly_chart(fig, use_container_width=True)
                
                # Department statistics
                st.subheader("Department Statistics")
                departments_collection = get_collection("departments")
                if departments_collection is not None:
                    departments = list(departments_collection.find())
                    
                    if departments:
                        # Count users by department
                        dept_users = {}
                        for dept in departments:
                            dept_users[dept["name"]] = 0
                        
                        doctors_collection = get_collection("doctors")
                        if doctors_collection is not None:
                            for doctor in doctors_collection.find({}, {"department": 1}):
                                if doctor["department"] in dept_users:
                                    dept_users[doctor["department"]] += 1
                        
                        nurses_collection = get_collection("nurses")
                        if nurses_collection is not None:
                            for nurse in nurses_collection.find({}, {"department": 1}):
                                if nurse["department"] in dept_users:
                                    dept_users[nurse["department"]] += 1
                        
                        fig = px.bar(x=list(dept_users.keys()), y=list(dept_users.values()), title="Staff by Department")
                        st.plotly_chart(fig, use_container_width=True)
                
                # Room statistics
                st.subheader("Room Statistics")
                rooms_collection = get_collection("rooms")
                if rooms_collection is not None:
                    rooms = list(rooms_collection.find())
                    
                    if rooms:
                        # Count rooms by type
                        room_types = {}
                        for room in rooms:
                            room_type = room["type"]
                            room_types[room_type] = room_types.get(room_type, 0) + 1
                        
                        fig = px.pie(values=list(room_types.values()), names=list(room_types.keys()), title="Rooms by Type")
                        st.plotly_chart(fig, use_container_width=True)
                
                # Disease prediction statistics
                st.subheader("Disease Prediction Statistics")
                disease_predictions_collection = get_collection("disease_predictions")
                if disease_predictions_collection is not None:
                    predictions = list(disease_predictions_collection.find())
                    
                    if predictions:
                        # Count predictions by type
                        prediction_counts = {}
                        for p in predictions:
                            pred = p["prediction"]
                            prediction_counts[pred] = prediction_counts.get(pred, 0) + 1
                        
                        fig = px.bar(x=list(prediction_counts.keys()), y=list(prediction_counts.values()), title="Disease Predictions by Type")
                        st.plotly_chart(fig, use_container_width=True)
                else:
                    st.write("No disease prediction data available.")
                
                # Risk assessment statistics
                st.subheader("Risk Assessment Statistics")
                risk_assessments_collection = get_collection("risk_assessments")
                if risk_assessments_collection is not None:
                    assessments = list(risk_assessments_collection.find())
                    
                    if assessments:
                        # Count risk categories
                        risk_categories = {"Low": 0, "Moderate": 0, "High": 0}
                        for assessment in assessments:
                            category = assessment["risk_profile"]["overall_category"]
                            risk_categories[category] += 1
                        
                        fig = px.pie(values=list(risk_categories.values()), names=list(risk_categories.keys()), title="Overall Risk Distribution")
                        st.plotly_chart(fig, use_container_width=True)
                else:
                    st.write("No risk assessment data available.")
        
        elif st.session_state.current_page == "User Management":
            st.title("User Management")
            
            if user["role"] == "admin":
                # User management tabs
                tab1, tab2, tab3, tab4 = st.tabs(["All Users", "Patients", "Doctors", "Nurses"])
                
                with tab1:
                    st.subheader("All Users")
                    users_collection = get_collection("users")
                    if users_collection is not None:
                        users = list(users_collection.find())
                        
                        # Convert ObjectId to string for serialization
                        for user in users:
                            user["_id"] = str(user["_id"])
                            # Don't display password hashes
                            if "password" in user:
                                del user["password"]
                        
                        users_df = pd.DataFrame(users)
                        st.dataframe(users_df)
                    else:
                        st.write("No users found.")
                
                with tab2:
                    st.subheader("Patients")
                    patients_collection = get_collection("patients")
                    if patients_collection is not None:
                        patients = list(patients_collection.find())
                        
                        # Convert ObjectId to string for serialization
                        for patient in patients:
                            patient["_id"] = str(patient["_id"])
                        
                        patients_df = pd.DataFrame(patients)
                        st.dataframe(patients_df)
                    else:
                        st.write("No patients found.")
                    
                    # Add new patient
                    st.subheader("Add New Patient")
                    with st.form("add_patient_form"):
                        username = st.text_input("Username")
                        password = st.text_input("Password", type="password")
                        confirm_password = st.text_input("Confirm Password", type="password")
                        name = st.text_input("Full Name")
                        date_of_birth = st.date_input("Date of Birth")
                        gender = st.selectbox("Gender", ["Male", "Female", "Other"])
                        address = st.text_area("Address")
                        emergency_contact = st.text_input("Emergency Contact")
                        blood_type = st.selectbox("Blood Type", ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"])
                        allergies = st.text_area("Allergies")
                        medical_history = st.text_area("Medical History")
                        email = st.text_input("Email")
                        phone = st.text_input("Phone")
                        
                        submit_button = st.form_submit_button("Add Patient")
                        
                        if submit_button:
                            if username and password and confirm_password and name:
                                if password == confirm_password:
                                    success, message = register_user(
                                        username=username,
                                        password=password,
                                        role="patient",
                                        email=email,
                                        phone=phone
                                    )
                                    
                                    if success:
                                        # Update patient profile
                                        update_patient_profile(
                                            patient_id=username,
                                            name=name,
                                            date_of_birth=date_of_birth.strftime("%Y-%m-%d"),
                                            gender=gender,
                                            address=address,
                                            emergency_contact=emergency_contact,
                                            blood_type=blood_type,
                                            allergies=allergies,
                                            medical_history=medical_history
                                        )
                                        
                                        st.success(message)
                                        st.rerun()
                                    else:
                                        st.error(message)
                                else:
                                    st.error("Passwords do not match")
                            else:
                                st.error("Please fill in all required fields")
                
                with tab3:
                    st.subheader("Doctors")
                    doctors_collection = get_collection("doctors")
                    if doctors_collection is not None:
                        doctors = list(doctors_collection.find())
                        
                        # Convert ObjectId to string for serialization
                        for doctor in doctors:
                            doctor["_id"] = str(doctor["_id"])
                        
                        doctors_df = pd.DataFrame(doctors)
                        st.dataframe(doctors_df)
                    else:
                        st.write("No doctors found.")
                    
                    # Add new doctor
                    st.subheader("Add New Doctor")
                    with st.form("add_doctor_form"):
                        username = st.text_input("Username")
                        password = st.text_input("Password", type="password")
                        confirm_password = st.text_input("Confirm Password", type="password")
                        name = st.text_input("Full Name")
                        specialization = st.text_input("Specialization")
                        license_number = st.text_input("License Number")
                        years_of_experience = st.number_input("Years of Experience", min_value=0, max_value=50)
                        contact_info = st.text_input("Contact Info")
                        departments_collection = get_collection("departments")
                        if departments_collection is not None:
                            departments_list = [dept["name"] for dept in departments_collection.find()]
                            department = st.selectbox("Department", departments_list)
                        else:
                            department = st.text_input("Department")
                        email = st.text_input("Email")
                        phone = st.text_input("Phone")
                        
                        submit_button = st.form_submit_button("Add Doctor")
                        
                        if submit_button:
                            if username and password and confirm_password and name and specialization and license_number:
                                if password == confirm_password:
                                    success, message = register_user(
                                        username=username,
                                        password=password,
                                        role="doctor",
                                        email=email,
                                        phone=phone
                                    )
                                    
                                    if success:
                                        # Update doctor profile
                                        update_doctor_profile(
                                            doctor_id=username,
                                            name=name,
                                            specialization=specialization,
                                            license_number=license_number,
                                            years_of_experience=years_of_experience,
                                            contact_info=contact_info,
                                            department=department
                                        )
                                        
                                        st.success(message)
                                        st.rerun()
                                    else:
                                        st.error(message)
                                else:
                                    st.error("Passwords do not match")
                            else:
                                st.error("Please fill in all required fields")
                
                with tab4:
                    st.subheader("Nurses")
                    nurses_collection = get_collection("nurses")
                    if nurses_collection is not None:
                        nurses = list(nurses_collection.find())
                        
                        # Convert ObjectId to string for serialization
                        for nurse in nurses:
                            nurse["_id"] = str(nurse["_id"])
                        
                        nurses_df = pd.DataFrame(nurses)
                        st.dataframe(nurses_df)
                    else:
                        st.write("No nurses found.")
                    
                    # Add new nurse
                    st.subheader("Add New Nurse")
                    with st.form("add_nurse_form"):
                        username = st.text_input("Username")
                        password = st.text_input("Password", type="password")
                        confirm_password = st.text_input("Confirm Password", type="password")
                        name = st.text_input("Full Name")
                        license_number = st.text_input("License Number")
                        years_of_experience = st.number_input("Years of Experience", min_value=0, max_value=50)
                        contact_info = st.text_input("Contact Info")
                        departments_collection = get_collection("departments")
                        if departments_collection is not None:
                            departments_list = [dept["name"] for dept in departments_collection.find()]
                            department = st.selectbox("Department", departments_list)
                        else:
                            department = st.text_input("Department")
                        email = st.text_input("Email")
                        phone = st.text_input("Phone")
                        
                        submit_button = st.form_submit_button("Add Nurse")
                        
                        if submit_button:
                            if username and password and confirm_password and name and license_number:
                                if password == confirm_password:
                                    success, message = register_user(
                                        username=username,
                                        password=password,
                                        role="nurse",
                                        email=email,
                                        phone=phone
                                    )
                                    
                                    if success:
                                        # Update nurse profile
                                        update_nurse_profile(
                                            nurse_id=username,
                                            name=name,
                                            license_number=license_number,
                                            years_of_experience=years_of_experience,
                                            contact_info=contact_info,
                                            department=department
                                        )
                                        
                                        st.success(message)
                                        st.rerun()
                                    else:
                                        st.error(message)
                                else:
                                    st.error("Passwords do not match")
                            else:
                                st.error("Please fill in all required fields")
        
        elif st.session_state.current_page == "Department Management":
            st.title("Department Management")
            
            if user["role"] == "admin":
                # View departments
                st.subheader("Departments")
                departments_collection = get_collection("departments")
                if departments_collection is not None:
                    departments = list(departments_collection.find())
                    
                    # Convert ObjectId to string for serialization
                    for dept in departments:
                        dept["_id"] = str(dept["_id"])
                    
                    departments_df = pd.DataFrame(departments)
                    st.dataframe(departments_df)
                else:
                    st.write("No departments found.")
                
                # Add new department
                st.subheader("Add New Department")
                with st.form("add_department_form"):
                    name = st.text_input("Department Name")
                    head = st.text_input("Department Head")
                    location = st.text_input("Location")
                    
                    submit_button = st.form_submit_button("Add Department")
                    
                    if submit_button:
                        if name and head and location:
                            success, message = add_department(name, head, location)
                            
                            if success:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)
                        else:
                            st.error("Please fill in all fields")
                
                # Update department
                st.subheader("Update Department")
                departments_collection = get_collection("departments")
                if departments_collection is not None:
                    departments = list(departments_collection.find())
                    
                    if departments:
                        department_options = [f"{dept['_id']} - {dept['name']}" for dept in departments]
                        selected_department = st.selectbox("Select Department to Update", department_options)
                        
                        if selected_department:
                            department_id = selected_department.split(" - ")[0]
                            department = None
                            
                            for dept in departments:
                                if str(dept["_id"]) == department_id:
                                    department = dept
                                    break
                            
                            if department:
                                with st.form("update_department_form"):
                                    name = st.text_input("Department Name", value=department["name"])
                                    head = st.text_input("Department Head", value=department["head"])
                                    location = st.text_input("Location", value=department["location"])
                                    
                                    submit_button = st.form_submit_button("Update Department")
                                    
                                    if submit_button:
                                        success, message = update_department(department_id, name, head, location)
                                        
                                        if success:
                                            st.success(message)
                                            st.rerun()
                                        else:
                                            st.error(message)
                
                # Delete department
                st.subheader("Delete Department")
                departments_collection = get_collection("departments")
                if departments_collection is not None:
                    departments = list(departments_collection.find())
                    
                    if departments:
                        department_options = [f"{dept['_id']} - {dept['name']}" for dept in departments]
                        selected_department = st.selectbox("Select Department to Delete", department_options, key="delete_department")
                        
                        if selected_department and st.button("Delete Department"):
                            department_id = selected_department.split(" - ")[0]
                            success, message = delete_department(department_id)
                            
                            if success:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)
        
        elif st.session_state.current_page == "Room Management":
            st.title("Room Management")
            
            if user["role"] == "admin":
                # View rooms
                st.subheader("Rooms")
                rooms_collection = get_collection("rooms")
                if rooms_collection is not None:
                    rooms = list(rooms_collection.find())
                    
                    # Convert ObjectId to string for serialization
                    for room in rooms:
                        room["_id"] = str(room["_id"])
                    
                    rooms_df = pd.DataFrame(rooms)
                    st.dataframe(rooms_df)
                else:
                    st.write("No rooms found.")
                
                # Add new room
                st.subheader("Add New Room")
                with st.form("add_room_form"):
                    number = st.text_input("Room Number")
                    type = st.selectbox("Room Type", ["Examination", "Surgery", "Emergency", "ICU", "General Ward"])
                    departments_collection = get_collection("departments")
                    if departments_collection is not None:
                        departments_list = [dept["name"] for dept in departments_collection.find()]
                        department = st.selectbox("Department", departments_list)
                    else:
                        department = st.text_input("Department")
                    capacity = st.number_input("Capacity", min_value=1, max_value=10)
                    
                    submit_button = st.form_submit_button("Add Room")
                    
                    if submit_button:
                        if number and type and department and capacity:
                            success, message = add_room(number, type, department, capacity)
                            
                            if success:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)
                        else:
                            st.error("Please fill in all fields")
                
                # Update room
                st.subheader("Update Room")
                rooms_collection = get_collection("rooms")
                if rooms_collection is not None:
                    rooms = list(rooms_collection.find())
                    
                    if rooms:
                        room_options = [f"{room['_id']} - {room['number']}" for room in rooms]
                        selected_room = st.selectbox("Select Room to Update", room_options)
                        
                        if selected_room:
                            room_id = selected_room.split(" - ")[0]
                            room = None
                            
                            for r in rooms:
                                if str(r["_id"]) == room_id:
                                    room = r
                                    break
                            
                            if room:
                                with st.form("update_room_form"):
                                    number = st.text_input("Room Number", value=room["number"])
                                    type = st.selectbox("Room Type", ["Examination", "Surgery", "Emergency", "ICU", "General Ward"], 
                                                       index=["Examination", "Surgery", "Emergency", "ICU", "General Ward"].index(room["type"]))
                                    departments_collection = get_collection("departments")
                                    if departments_collection is not None:
                                        departments_list = [dept["name"] for dept in departments_collection.find()]
                                        department = st.selectbox("Department", departments_list, 
                                                                 index=departments_list.index(room["department"]) if room["department"] in departments_list else 0)
                                    else:
                                        department = st.text_input("Department", value=room["department"])
                                    capacity = st.number_input("Capacity", min_value=1, max_value=10, value=room["capacity"])
                                    
                                    submit_button = st.form_submit_button("Update Room")
                                    
                                    if submit_button:
                                        success, message = update_room(room_id, number, type, department, capacity)
                                        
                                        if success:
                                            st.success(message)
                                            st.rerun()
                                        else:
                                            st.error(message)
                
                # Delete room
                st.subheader("Delete Room")
                rooms_collection = get_collection("rooms")
                if rooms_collection is not None:
                    rooms = list(rooms_collection.find())
                    
                    if rooms:
                        room_options = [f"{room['_id']} - {room['number']}" for room in rooms]
                        selected_room = st.selectbox("Select Room to Delete", room_options, key="delete_room")
                        
                        if selected_room and st.button("Delete Room"):
                            room_id = selected_room.split(" - ")[0]
                            success, message = delete_room(room_id)
                            
                            if success:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)
        
        elif st.session_state.current_page == "Hospital Management":
            st.title("Hospital Management")
            
            # Hospital Overview
            st.subheader("Hospital Overview")
            system_config = get_system_config()
            
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Hospital Name:** {system_config['hospital_name']}")
                st.write(f"**Address:** {system_config['address']}")
                st.write(f"**Phone:** {system_config['phone']}")
                st.write(f"**Email:** {system_config['email']}")
            with col2:
                st.write(f"**Working Hours:** {system_config['working_hours']}")
                st.write(f"**Appointment Duration:** {system_config['appointment_duration']} minutes")
                st.write(f"**Max Appointments per Day:** {system_config['max_appointments_per_day']}")
                st.write(f"**System Status:** {'✅ Operational' if db is not None else '❌ Disconnected'}")
            
            # Department Statistics
            st.subheader("Department Statistics")
            departments_collection = get_collection("departments")
            if departments_collection is not None:
                departments = list(departments_collection.find())
                
                if departments:
                    # Create a DataFrame for departments
                    dept_df = pd.DataFrame(departments)
                    
                    # Count staff by department
                    doctors_collection = get_collection("doctors")
                    nurses_collection = get_collection("nurses")
                    
                    dept_staff = {}
                    for dept in departments:
                        dept_name = dept["name"]
                        dept_staff[dept_name] = {"Doctors": 0, "Nurses": 0}
                        
                        if doctors_collection is not None:
                            doctors = doctors_collection.find({"department": dept_name})
                            dept_staff[dept_name]["Doctors"] = len(list(doctors))
                        
                        if nurses_collection is not None:
                            nurses = nurses_collection.find({"department": dept_name})
                            dept_staff[dept_name]["Nurses"] = len(list(nurses))
                    
                    # Create a DataFrame for staff counts
                    staff_df = pd.DataFrame.from_dict(dept_staff, orient='index').reset_index()
                    staff_df.columns = ["Department", "Doctors", "Nurses"]
                    staff_df["Total Staff"] = staff_df["Doctors"] + staff_df["Nurses"]
                    
                    # Display department table
                    st.dataframe(staff_df)
                    
                    # Visualize department staff distribution
                    fig = px.bar(staff_df, x="Department", y=["Doctors", "Nurses"], 
                                title="Staff Distribution by Department")
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.write("No departments found.")
            else:
                st.write("No departments found.")
            
            # Room Statistics
            st.subheader("Room Statistics")
            rooms_collection = get_collection("rooms")
            if rooms_collection is not None:
                rooms = list(rooms_collection.find())
                
                if rooms:
                    # Create a DataFrame for rooms
                    rooms_df = pd.DataFrame(rooms)
                    
                    # Count rooms by type and department
                    room_type_counts = rooms_df.groupby("type").size().reset_index(name="count")
                    room_dept_counts = rooms_df.groupby("department").size().reset_index(name="count")
                    
                    # Display room type distribution
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write("**Rooms by Type:**")
                        st.dataframe(room_type_counts)
                        
                        fig_type = px.pie(room_type_counts, values="count", names="type", title="Room Distribution by Type")
                        st.plotly_chart(fig_type, use_container_width=True)
                    
                    with col2:
                        st.write("**Rooms by Department:**")
                        st.dataframe(room_dept_counts)
                        
                        fig_dept = px.pie(room_dept_counts, values="count", names="department", title="Room Distribution by Department")
                        st.plotly_chart(fig_dept, use_container_width=True)
                else:
                    st.write("No rooms found.")
            else:
                st.write("No rooms found.")
            
            # Department Utilization
            st.subheader("Department Utilization")
            appointments_collection = get_collection("appointments")
            if appointments_collection is not None and departments_collection is not None:
                departments = list(departments_collection.find())
                
                if departments:
                    # Get appointments in the last 30 days
                    end_date = datetime.now()
                    start_date = end_date - timedelta(days=30)
                    
                    # Count appointments by department
                    dept_appts = {}
                    for dept in departments:
                        dept_name = dept["name"]
                        
                        # Get doctors in this department
                        doctors_collection = get_collection("doctors")
                        if doctors_collection is not None:
                            doctors = list(doctors_collection.find({"department": dept_name}))
                            doctor_ids = [doctor["user_id"] for doctor in doctors]
                            
                            # Count appointments for these doctors
                            appts = appointments_collection.count_documents({
                                "doctor_id": {"$in": doctor_ids},
                                "date": {"$gte": start_date.strftime("%Y-%m-%d"), "$lte": end_date.strftime("%Y-%m-%d")}
                            })
                            
                            dept_appts[dept_name] = appts
                    
                    # Create a DataFrame for department appointments
                    appts_df = pd.DataFrame(list(dept_appts.items()), columns=["Department", "Appointments"])
                    
                    # Display department utilization
                    st.dataframe(appts_df)
                    
                    # Visualize department utilization
                    fig = px.bar(appts_df, x="Department", y="Appointments", 
                                title="Department Utilization (Last 30 Days)")
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.write("No departments found.")
            else:
                st.write("No appointment or department data found.")
            
            # Room Utilization
            st.subheader("Room Utilization")
            if appointments_collection is not None and rooms_collection is not None:
                rooms = list(rooms_collection.find())
                
                if rooms:
                    # Get appointments in the last 30 days
                    end_date = datetime.now()
                    start_date = end_date - timedelta(days=30)
                    
                    # Count appointments by room (this would require room assignment in appointments)
                    # For demo purposes, we'll simulate room utilization
                    room_utilization = {}
                    for room in rooms:
                        room_number = room["number"]
                        # Simulate utilization based on room type and department
                        if room["type"] == "Examination":
                            room_utilization[room_number] = np.random.randint(10, 50)
                        elif room["type"] == "Surgery":
                            room_utilization[room_number] = np.random.randint(5, 20)
                        elif room["type"] == "Emergency":
                            room_utilization[room_number] = np.random.randint(20, 80)
                        else:
                            room_utilization[room_number] = np.random.randint(5, 30)
                    
                    # Create a DataFrame for room utilization
                    util_df = pd.DataFrame(list(room_utilization.items()), columns=["Room", "Utilization (%)"])
                    
                    # Display room utilization
                    st.dataframe(util_df)
                    
                    # Visualize room utilization
                    fig = px.bar(util_df, x="Room", y="Utilization (%)", 
                                title="Room Utilization (Last 30 Days)")
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.write("No rooms found.")
            else:
                st.write("No appointment or room data found.")
        
        elif st.session_state.current_page == "System Configuration":
            st.title("System Configuration")
            
            if user["role"] == "admin":
                # Current configuration
                system_config = get_system_config()
                
                st.subheader("Current Configuration")
                st.write(f"**Hospital Name:** {system_config['hospital_name']}")
                st.write(f"**Address:** {system_config['address']}")
                st.write(f"**Phone:** {system_config['phone']}")
                st.write(f"**Email:** {system_config['email']}")
                st.write(f"**Working Hours:** {system_config['working_hours']}")
                st.write(f"**Appointment Duration:** {system_config['appointment_duration']} minutes")
                st.write(f"**Max Appointments per Day:** {system_config['max_appointments_per_day']}")
                st.write(f"**Auto Backup:** {'Enabled' if system_config['auto_backup'] else 'Disabled'}")
                st.write(f"**Backup Frequency:** {system_config['backup_frequency']}")
                st.write(f"**Notifications Enabled:** {'Yes' if system_config['notification_enabled'] else 'No'}")
                st.write(f"**SMS Notifications:** {'Enabled' if system_config['sms_notifications'] else 'Disabled'}")
                st.write(f"**Email Notifications:** {'Enabled' if system_config['email_notifications'] else 'Disabled'}")
                
                # Update configuration
                st.subheader("Update Configuration")
                with st.form("update_config_form"):
                    hospital_name = st.text_input("Hospital Name", value=system_config['hospital_name'])
                    address = st.text_area("Address", value=system_config['address'])
                    phone = st.text_input("Phone", value=system_config['phone'])
                    email = st.text_input("Email", value=system_config['email'])
                    working_hours = st.text_input("Working Hours", value=system_config['working_hours'])
                    appointment_duration = st.number_input("Appointment Duration (minutes)", min_value=15, max_value=120, 
                                                          value=system_config['appointment_duration'])
                    max_appointments_per_day = st.number_input("Max Appointments per Day", min_value=1, max_value=50, 
                                                               value=system_config['max_appointments_per_day'])
                    auto_backup = st.checkbox("Auto Backup", value=system_config['auto_backup'])
                    backup_frequency = st.selectbox("Backup Frequency", ["daily", "weekly", "monthly"], 
                                                   index=["daily", "weekly", "monthly"].index(system_config['backup_frequency']))
                    notification_enabled = st.checkbox("Enable Notifications", value=system_config['notification_enabled'])
                    sms_notifications = st.checkbox("SMS Notifications", value=system_config['sms_notifications'])
                    email_notifications = st.checkbox("Email Notifications", value=system_config['email_notifications'])
                    
                    submit_button = st.form_submit_button("Update Configuration")
                    
                    if submit_button:
                        new_config = {
                            "hospital_name": hospital_name,
                            "address": address,
                            "phone": phone,
                            "email": email,
                            "working_hours": working_hours,
                            "appointment_duration": appointment_duration,
                            "max_appointments_per_day": max_appointments_per_day,
                            "auto_backup": auto_backup,
                            "backup_frequency": backup_frequency,
                            "notification_enabled": notification_enabled,
                            "sms_notifications": sms_notifications,
                            "email_notifications": email_notifications
                        }
                        
                        success, message = update_system_config(new_config)
                        
                        if success:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)
        
        elif st.session_state.current_page == "Appointments":
            st.title("Appointments")
            
            if user["role"] == "patient":
                # Patient appointment booking
                st.subheader("Book New Appointment")
                
                # Get list of doctors
                doctors_collection = get_collection("doctors")
                if doctors_collection is not None:
                    doctors = list(doctors_collection.find())
                    
                    if doctors:
                        doctor_options = [f"{doctor['user_id']} - Dr. {doctor['name']} ({doctor['specialization']})" for doctor in doctors]
                        selected_doctor = st.selectbox("Select Doctor", doctor_options)
                        doctor_id = selected_doctor.split(" - ")[0]
                        
                        # Date selection
                        appointment_date = st.date_input("Select Date", min_value=datetime.now().date())
                        appointment_date_str = appointment_date.strftime("%Y-%m-%d")
                        
                        # Get available slots
                        available_slots = get_available_slots(doctor_id, appointment_date_str)
                        
                        if available_slots:
                            selected_slot = st.selectbox("Select Time Slot", available_slots)
                            
                            # Reason for appointment
                            reason = st.text_area("Reason for Appointment")
                            
                            # Book appointment button
                            if st.button("Book Appointment"):
                                if reason:
                                    success, message = create_appointment(
                                        patient_id=user["username"],
                                        doctor_id=doctor_id,
                                        date=appointment_date_str,
                                        time=selected_slot,
                                        reason=reason
                                    )
                                    
                                    if success:
                                        st.success(message)
                                    else:
                                        st.error(message)
                                else:
                                    st.error("Please provide a reason for the appointment")
                        else:
                            st.warning("No available slots for the selected date")
                    else:
                        st.warning("No doctors available for booking")
                else:
                    st.warning("No doctors available for booking")
                
                # View existing appointments
                st.subheader("Your Appointments")
                appointments = get_appointments(user["username"], "patient")
                
                if appointments:
                    # Convert to DataFrame for display
                    appts_df = pd.DataFrame(appointments)
                    appts_df = appts_df.sort_values(by="date", ascending=False)
                    st.dataframe(appts_df[["_id", "doctor_id", "date", "time", "reason", "status"]])
                else:
                    st.write("No appointments found.")
            
            elif user["role"] == "doctor":
                # Doctor appointment management
                st.subheader("Your Appointments")
                appointments = get_appointments(user["username"], "doctor")
                
                if appointments:
                    # Convert to DataFrame for display
                    appts_df = pd.DataFrame(appointments)
                    appts_df = appts_df.sort_values(by="date", ascending=False)
                    st.dataframe(appts_df[["_id", "patient_id", "date", "time", "reason", "status"]])
                    
                    # Update appointment status
                    st.subheader("Update Appointment Status")
                    appointment_ids = [str(appt["_id"]) for appt in appointments]
                    selected_appointment_id = st.selectbox("Select Appointment", appointment_ids)
                    
                    selected_appointment = None
                    for appt in appointments:
                        if str(appt["_id"]) == selected_appointment_id:
                            selected_appointment = appt
                            break
                    
                    if selected_appointment:
                        st.write(f"Patient: {selected_appointment['patient_id']}")
                        st.write(f"Date: {selected_appointment['date']}")
                        st.write(f"Time: {selected_appointment['time']}")
                        st.write(f"Reason: {selected_appointment['reason']}")
                        
                        new_status = st.selectbox(
                            "New Status",
                            ["scheduled", "completed", "cancelled", "no-show"],
                            index=["scheduled", "completed", "cancelled", "no-show"].index(selected_appointment["status"])
                        )
                        
                        if st.button("Update Status"):
                            appointments_collection = get_collection("appointments")
                            if appointments_collection is not None:
                                success, message = update_document(
                                    "appointments",
                                    {"_id": ObjectId(selected_appointment_id)},
                                    {"status": new_status}
                                )
                                
                                if success:
                                    st.success("Appointment status updated successfully")
                                    st.rerun()
                                else:
                                    st.error(message)
                        
                        # No-show prediction
                        if selected_appointment["status"] == "scheduled":
                            st.subheader("No-show Risk Prediction")
                            no_show_risk = predict_no_show_risk(selected_appointment)
                            
                            st.write(f"Predicted No-show Risk: {no_show_risk['risk_category']} ({no_show_risk['probability']:.2%})")
                            
                            # Show contributing factors
                            st.write("Contributing Factors:")
                            for factor, value in no_show_risk["factors"].items():
                                st.write(f"- {factor.replace('_', ' ').title()}: {value:.2%}")
                else:
                    st.write("No appointments found.")
            
            elif user["role"] == "admin":
                # Admin appointment management
                st.subheader("All Appointments")
                appointments = get_appointments(user["username"], "admin")
                
                if appointments:
                    # Convert to DataFrame for display
                    appts_df = pd.DataFrame(appointments)
                    appts_df = appts_df.sort_values(by="date", ascending=False)
                    st.dataframe(appts_df[["_id", "patient_id", "doctor_id", "date", "time", "reason", "status"]])
                else:
                    st.write("No appointments found.")
        
        elif st.session_state.current_page == "Patients":
            st.title("Patients")
            
            if user["role"] == "doctor" or user["role"] == "nurse":
                # View patients
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patients = list(patients_collection.find())
                    
                    # Convert ObjectId to string for serialization
                    for patient in patients:
                        patient["_id"] = str(patient["_id"])
                    
                    patients_df = pd.DataFrame(patients)
                    st.dataframe(patients_df)
                    
                    # Select patient to view details
                    patient_ids = [patient["user_id"] for patient in patients]
                    selected_patient_id = st.selectbox("Select Patient to View Details", patient_ids)
                    
                    selected_patient = None
                    for patient in patients:
                        if patient["user_id"] == selected_patient_id:
                            selected_patient = patient
                            break
                    
                    if selected_patient:
                        st.subheader(f"Patient Details: {selected_patient['name']}")
                        st.write(f"User ID: {selected_patient['user_id']}")
                        st.write(f"Date of Birth: {selected_patient['date_of_birth']}")
                        st.write(f"Gender: {selected_patient['gender']}")
                        st.write(f"Address: {selected_patient['address']}")
                        st.write(f"Emergency Contact: {selected_patient['emergency_contact']}")
                        st.write(f"Blood Type: {selected_patient['blood_type']}")
                        st.write(f"Allergies: {selected_patient['allergies']}")
                        st.write(f"Medical History: {selected_patient['medical_history']}")
                        
                        # View health records
                        st.subheader("Health Records")
                        health_records = get_health_records(selected_patient_id)
                        
                        if health_records:
                            # Convert to DataFrame for display
                            records_df = pd.DataFrame(health_records)
                            records_df = records_df.sort_values(by="timestamp", ascending=False)
                            st.dataframe(records_df[["_id", "record_type", "value", "notes", "timestamp"]])
                        else:
                            st.write("No health records found.")
                        
                        # Add health record (for doctors and nurses)
                        st.subheader("Add Health Record")
                        record_type = st.selectbox("Record Type", ["Blood Pressure", "Heart Rate", "Temperature", "Weight", "Height", "Blood Sugar", "Other"])
                        value = st.text_input("Value")
                        notes = st.text_area("Notes")
                        
                        if st.button("Add Record"):
                            if value:
                                success, message = add_health_record(
                                    patient_id=selected_patient_id,
                                    recorded_by=user["username"],
                                    record_type=record_type,
                                    value=value,
                                    notes=notes
                                )
                                
                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)
                            else:
                                st.error("Please enter a value for the health record")
                else:
                    st.write("No patients found.")
        
        elif st.session_state.current_page == "Health Records":
            st.title("Health Records")
            
            if user["role"] == "patient":
                # View own health records
                health_records = get_health_records(user["username"])
                
                if health_records:
                    # Convert to DataFrame for display
                    records_df = pd.DataFrame(health_records)
                    records_df = records_df.sort_values(by="timestamp", ascending=False)
                    st.dataframe(records_df[["_id", "record_type", "value", "notes", "timestamp"]])
                    
                    # Visualize health data
                    st.subheader("Health Data Visualization")
                    
                    # Get unique record types
                    record_types = list(set(record["record_type"] for record in health_records))
                    selected_record_type = st.selectbox("Select Record Type to Visualize", record_types)
                    
                    # Filter records by selected type
                    filtered_records = [record for record in health_records if record["record_type"] == selected_record_type]
                    
                    if filtered_records:
                        # Convert to DataFrame
                        viz_df = pd.DataFrame(filtered_records)
                        
                        # Try to convert value to numeric for plotting
                        try:
                            viz_df["numeric_value"] = pd.to_numeric(viz_df["value"])
                            
                            # Create plot
                            fig = px.line(
                                viz_df, 
                                x="timestamp", 
                                y="numeric_value",
                                title=f"{selected_record_type} Over Time"
                            )
                            st.plotly_chart(fig, use_container_width=True)
                        except:
                            st.warning("Cannot visualize this type of data")
                else:
                    st.write("No health records found.")
            
            elif user["role"] == "doctor":
                # Add health record for a patient
                st.subheader("Add Health Record")
                
                # Select patient
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patients = list(patients_collection.find())
                    
                    if patients:
                        patient_options = [f"{patient['user_id']} - {patient['name']}" for patient in patients]
                        selected_patient = st.selectbox("Select Patient", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                        
                        record_type = st.selectbox("Record Type", ["Blood Pressure", "Heart Rate", "Temperature", "Weight", "Height", "Blood Sugar", "Other"])
                        value = st.text_input("Value")
                        notes = st.text_area("Notes")
                        
                        if st.button("Add Record"):
                            if value:
                                success, message = add_health_record(
                                    patient_id=patient_id,
                                    recorded_by=user["username"],
                                    record_type=record_type,
                                    value=value,
                                    notes=notes
                                )
                                
                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)
                            else:
                                st.error("Please enter a value for the health record")
                    else:
                        st.warning("No patients found")
                else:
                    st.warning("No patients found")
        
        elif st.session_state.current_page == "Prescriptions":
            st.title("Prescriptions")
            
            if user["role"] == "doctor":
                # Create new prescription
                st.subheader("Create New Prescription")
                
                # Select patient
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patients = list(patients_collection.find())
                    
                    if patients:
                        patient_options = [f"{patient['user_id']} - {patient['name']}" for patient in patients]
                        selected_patient = st.selectbox("Select Patient", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                        
                        medication = st.text_input("Medication Name")
                        dosage = st.text_input("Dosage")
                        frequency = st.text_input("Frequency (e.g., 'Twice daily')")
                        duration = st.text_input("Duration (e.g., '7 days')")
                        instructions = st.text_area("Instructions")
                        
                        if st.button("Create Prescription"):
                            if medication and dosage and frequency and duration:
                                success, message = create_prescription(
                                    doctor_id=user["username"],
                                    patient_id=patient_id,
                                    medication=medication,
                                    dosage=dosage,
                                    frequency=frequency,
                                    duration=duration,
                                    instructions=instructions
                                )
                                
                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)
                            else:
                                st.error("Please fill in all required fields")
                    else:
                        st.warning("No patients found")
                else:
                    st.warning("No patients found")
                
                # View prescriptions you've created
                st.subheader("Your Prescriptions")
                prescriptions_collection = get_collection("prescriptions")
                if prescriptions_collection is not None:
                    prescriptions = list(prescriptions_collection.find({"doctor_id": user["username"]}))
                    
                    # Convert ObjectId to string for serialization
                    for prescription in prescriptions:
                        prescription["_id"] = str(prescription["_id"])
                    
                    prescriptions_df = pd.DataFrame(prescriptions)
                    prescriptions_df = prescriptions_df.sort_values(by="created_at", ascending=False)
                    st.dataframe(prescriptions_df[["_id", "patient_id", "medication", "dosage", "frequency", "duration", "status", "created_at"]])
                else:
                    st.write("No prescriptions found.")
            
            elif user["role"] == "patient":
                # View your prescriptions
                prescriptions = get_prescriptions(user["username"])
                
                if prescriptions:
                    # Convert to DataFrame for display
                    prescriptions_df = pd.DataFrame(prescriptions)
                    prescriptions_df = prescriptions_df.sort_values(by="created_at", ascending=False)
                    st.dataframe(prescriptions_df[["_id", "doctor_id", "medication", "dosage", "frequency", "duration", "status", "created_at"]])
                    
                    # View prescription details
                    st.subheader("Prescription Details")
                    prescription_ids = [str(p["_id"]) for p in prescriptions]
                    selected_prescription_id = st.selectbox("Select Prescription", prescription_ids)
                    
                    selected_prescription = None
                    for p in prescriptions:
                        if str(p["_id"]) == selected_prescription_id:
                            selected_prescription = p
                            break
                    
                    if selected_prescription:
                        st.write(f"Doctor: {selected_prescription['doctor_id']}")
                        st.write(f"Medication: {selected_prescription['medication']}")
                        st.write(f"Dosage: {selected_prescription['dosage']}")
                        st.write(f"Frequency: {selected_prescription['frequency']}")
                        st.write(f"Duration: {selected_prescription['duration']}")
                        st.write(f"Instructions: {selected_prescription['instructions']}")
                        st.write(f"Status: {selected_prescription['status']}")
                        st.write(f"Created: {selected_prescription['created_at']}")
                        
                        # Print-friendly format
                        if st.button("Generate Print-Friendly Format"):
                            st.markdown("---")
                            st.markdown("### PRESCRIPTION")
                            st.markdown(f"**Doctor:** {selected_prescription['doctor_id']}")
                            st.markdown(f"**Patient:** {user['username']}")
                            st.markdown(f"**Date:** {selected_prescription['created_at'].strftime('%Y-%m-%d')}")
                            st.markdown("---")
                            st.markdown(f"**Medication:** {selected_prescription['medication']}")
                            st.markdown(f"**Dosage:** {selected_prescription['dosage']}")
                            st.markdown(f"**Frequency:** {selected_prescription['frequency']}")
                            st.markdown(f"**Duration:** {selected_prescription['duration']}")
                            st.markdown("---")
                            st.markdown(f"**Instructions:** {selected_prescription['instructions']}")
                else:
                    st.write("No prescriptions found.")
        
        elif st.session_state.current_page == "Profile":
            st.title("Your Profile")
            
            if user["role"] == "patient":
                # Get patient profile
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patient_profile = patients_collection.find_one({"user_id": user["username"]})
                    
                    if patient_profile:
                        # Display current profile
                        st.subheader("Current Profile")
                        st.write(f"Username: {user['username']}")
                        st.write(f"Email: {user['email']}")
                        st.write(f"Phone: {user['phone']}")
                        st.write(f"Name: {patient_profile['name']}")
                        st.write(f"Date of Birth: {patient_profile['date_of_birth']}")
                        st.write(f"Gender: {patient_profile['gender']}")
                        st.write(f"Address: {patient_profile['address']}")
                        st.write(f"Emergency Contact: {patient_profile['emergency_contact']}")
                        st.write(f"Blood Type: {patient_profile['blood_type']}")
                        st.write(f"Allergies: {patient_profile['allergies']}")
                        st.write(f"Medical History: {patient_profile['medical_history']}")
                        
                        # Edit profile
                        st.subheader("Edit Profile")
                        with st.form("edit_profile_form"):
                            name = st.text_input("Full Name", value=patient_profile['name'])
                            date_of_birth = st.date_input("Date of Birth", value=datetime.strptime(patient_profile['date_of_birth'], "%Y-%m-%d") if patient_profile['date_of_birth'] else datetime.now())
                            gender = st.selectbox("Gender", ["Male", "Female", "Other"], index=["Male", "Female", "Other"].index(patient_profile['gender']) if patient_profile['gender'] in ["Male", "Female", "Other"] else 0)
                            address = st.text_area("Address", value=patient_profile['address'])
                            emergency_contact = st.text_input("Emergency Contact", value=patient_profile['emergency_contact'])
                            blood_type = st.selectbox("Blood Type", ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"], index=["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].index(patient_profile['blood_type']) if patient_profile['blood_type'] in ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"] else 0)
                            allergies = st.text_area("Allergies", value=patient_profile['allergies'])
                            medical_history = st.text_area("Medical History", value=patient_profile['medical_history'])
                            
                            submit_button = st.form_submit_button("Update Profile")
                            
                            if submit_button:
                                success, message = update_patient_profile(
                                    patient_id=user["username"],
                                    name=name,
                                    date_of_birth=date_of_birth.strftime("%Y-%m-%d"),
                                    gender=gender,
                                    address=address,
                                    emergency_contact=emergency_contact,
                                    blood_type=blood_type,
                                    allergies=allergies,
                                    medical_history=medical_history
                                )
                                
                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)
                    else:
                        st.error("Patient profile not found")
                else:
                    st.error("Patients collection not found")
            
            elif user["role"] == "doctor":
                # Get doctor profile
                doctors_collection = get_collection("doctors")
                if doctors_collection is not None:
                    doctor_profile = doctors_collection.find_one({"user_id": user["username"]})
                    
                    if doctor_profile:
                        # Display current profile
                        st.subheader("Current Profile")
                        st.write(f"Username: {user['username']}")
                        st.write(f"Email: {user['email']}")
                        st.write(f"Phone: {user['phone']}")
                        st.write(f"Name: Dr. {doctor_profile['name']}")
                        st.write(f"Specialization: {doctor_profile['specialization']}")
                        st.write(f"License Number: {doctor_profile['license_number']}")
                        st.write(f"Years of Experience: {doctor_profile['years_of_experience']}")
                        st.write(f"Contact Info: {doctor_profile['contact_info']}")
                        st.write(f"Department: {doctor_profile['department']}")
                        
                        # Edit profile
                        st.subheader("Edit Profile")
                        with st.form("edit_profile_form"):
                            name = st.text_input("Full Name", value=doctor_profile['name'])
                            specialization = st.text_input("Specialization", value=doctor_profile['specialization'])
                            license_number = st.text_input("License Number", value=doctor_profile['license_number'])
                            years_of_experience = st.number_input("Years of Experience", min_value=0, max_value=50, value=doctor_profile['years_of_experience'])
                            contact_info = st.text_input("Contact Info", value=doctor_profile['contact_info'])
                            departments_collection = get_collection("departments")
                            if departments_collection is not None:
                                departments_list = [dept["name"] for dept in departments_collection.find()]
                                department = st.selectbox("Department", departments_list, 
                                                         index=departments_list.index(doctor_profile['department']) if doctor_profile['department'] in departments_list else 0)
                            else:
                                department = st.text_input("Department", value=doctor_profile['department'])
                            
                            submit_button = st.form_submit_button("Update Profile")
                            
                            if submit_button:
                                success, message = update_doctor_profile(
                                    doctor_id=user["username"],
                                    name=name,
                                    specialization=specialization,
                                    license_number=license_number,
                                    years_of_experience=years_of_experience,
                                    contact_info=contact_info,
                                    department=department
                                )
                                
                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)
                    else:
                        st.error("Doctor profile not found")
                else:
                    st.error("Doctors collection not found")
            
            elif user["role"] == "nurse":
                # Get nurse profile
                nurses_collection = get_collection("nurses")
                if nurses_collection is not None:
                    nurse_profile = nurses_collection.find_one({"user_id": user["username"]})
                    
                    if nurse_profile:
                        # Display current profile
                        st.subheader("Current Profile")
                        st.write(f"Username: {user['username']}")
                        st.write(f"Email: {user['email']}")
                        st.write(f"Phone: {user['phone']}")
                        st.write(f"Name: {nurse_profile['name']}")
                        st.write(f"License Number: {nurse_profile['license_number']}")
                        st.write(f"Years of Experience: {nurse_profile['years_of_experience']}")
                        st.write(f"Contact Info: {nurse_profile['contact_info']}")
                        st.write(f"Department: {nurse_profile['department']}")
                        
                        # Edit profile
                        st.subheader("Edit Profile")
                        with st.form("edit_profile_form"):
                            name = st.text_input("Full Name", value=nurse_profile['name'])
                            license_number = st.text_input("License Number", value=nurse_profile['license_number'])
                            years_of_experience = st.number_input("Years of Experience", min_value=0, max_value=50, value=nurse_profile['years_of_experience'])
                            contact_info = st.text_input("Contact Info", value=nurse_profile['contact_info'])
                            departments_collection = get_collection("departments")
                            if departments_collection is not None:
                                departments_list = [dept["name"] for dept in departments_collection.find()]
                                department = st.selectbox("Department", departments_list, 
                                                         index=departments_list.index(nurse_profile['department']) if nurse_profile['department'] in departments_list else 0)
                            else:
                                department = st.text_input("Department", value=nurse_profile['department'])
                            
                            submit_button = st.form_submit_button("Update Profile")
                            
                            if submit_button:
                                success, message = update_nurse_profile(
                                    nurse_id=user["username"],
                                    name=name,
                                    license_number=license_number,
                                    years_of_experience=years_of_experience,
                                    contact_info=contact_info,
                                    department=department
                                )
                                
                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)
                    else:
                        st.error("Nurse profile not found")
                else:
                    st.error("Nurses collection not found")
        
        elif st.session_state.current_page == "Analytics":
            st.title("Analytics")
            
            if user["role"] == "admin":
                # Appointment analytics
                st.subheader("Appointment Analytics")
                
                # Convert appointments to DataFrame
                appointments_collection = get_collection("appointments")
                if appointments_collection is not None:
                    appointments = list(appointments_collection.find())
                    
                    if appointments:
                        # Appointments by status
                        status_counts = {}
                        for appt in appointments:
                            status = appt["status"]
                            status_counts[status] = status_counts.get(status, 0) + 1
                        
                        fig_status = px.pie(values=list(status_counts.values()), names=list(status_counts.index), title="Appointments by Status")
                        st.plotly_chart(fig_status, use_container_width=True)
                        
                        # Appointments by doctor
                        doctor_counts = {}
                        for appt in appointments:
                            doctor = appt["doctor_id"]
                            doctor_counts[doctor] = doctor_counts.get(doctor, 0) + 1
                        
                        fig_doctor = px.bar(x=list(doctor_counts.keys()), y=list(doctor_counts.values()), title="Appointments by Doctor")
                        st.plotly_chart(fig_doctor, use_container_width=True)
                        
                        # Appointments over time
                        appointments_df = pd.DataFrame(appointments)
                        appointments_df["date"] = pd.to_datetime(appointments_df["date"])
                        appointments_df["month"] = appointments_df["date"].dt.to_period("M")
                        monthly_counts = appointments_df.groupby("month").size().reset_index(name="count")
                        monthly_counts["month"] = monthly_counts["month"].astype(str)
                        
                        fig_time = px.line(monthly_counts, x="month", y="count", title="Appointments Over Time")
                        st.plotly_chart(fig_time, use_container_width=True)
                        
                        # No-show prediction
                        st.subheader("No-show Prediction")
                        
                        # Simple prediction based on historical data
                        no_show_rate = sum(1 for appt in appointments if appt["status"] == "no-show") / len(appointments)
                        st.metric("Historical No-show Rate", f"{no_show_rate:.2%}")
                        
                        # Factors affecting no-shows
                        st.write("Factors that may affect no-shows:")
                        
                        # Day of week
                        appointments_df["day_of_week"] = appointments_df["date"].dt.day_name()
                        day_no_show = appointments_df.groupby("day_of_week")["status"].apply(lambda x: (x == "no-show").mean()).reset_index()
                        day_no_show.columns = ["Day of Week", "No-show Rate"]
                        
                        fig_day = px.bar(day_no_show, x="Day of Week", y="No-show Rate", title="No-show Rate by Day of Week")
                        st.plotly_chart(fig_day, use_container_width=True)
                    else:
                        st.write("No appointment data available")
                else:
                    st.write("No appointments found")
                
                # Health records analytics
                st.subheader("Health Records Analytics")
                
                # Convert health records to DataFrame
                health_records_collection = get_collection("health_records")
                if health_records_collection is not None:
                    health_records = list(health_records_collection.find())
                    
                    if health_records:
                        # Records by type
                        type_counts = {}
                        for record in health_records:
                            record_type = record["record_type"]
                            type_counts[record_type] = type_counts.get(record_type, 0) + 1
                        
                        fig_type = px.bar(x=list(type_counts.keys()), y=list(type_counts.values()), title="Health Records by Type")
                        st.plotly_chart(fig_type, use_container_width=True)
                    else:
                        st.write("No health record data available")
                else:
                    st.write("No health records found")
                
                # Disease prediction analytics
                st.subheader("Disease Prediction Analytics")
                
                # Convert disease predictions to DataFrame
                disease_predictions_collection = get_collection("disease_predictions")
                if disease_predictions_collection is not None:
                    predictions = list(disease_predictions_collection.find())
                    
                    if predictions:
                        # Predictions by type
                        prediction_counts = {}
                        for p in predictions:
                            pred = p["prediction"]
                            prediction_counts[pred] = prediction_counts.get(pred, 0) + 1
                        
                        fig_pred = px.bar(x=list(prediction_counts.keys()), y=list(prediction_counts.values()), title="Disease Predictions by Type")
                        st.plotly_chart(fig_pred, use_container_width=True)
                        
                        # Predictions over time
                        predictions_df = pd.DataFrame(predictions)
                        predictions_df["timestamp"] = pd.to_datetime(predictions_df["timestamp"])
                        predictions_df["month"] = predictions_df["timestamp"].dt.to_period("M")
                        monthly_predictions = predictions_df.groupby("month").size().reset_index(name="count")
                        monthly_predictions["month"] = monthly_predictions["month"].astype(str)
                        
                        fig_pred_time = px.line(monthly_predictions, x="month", y="count", title="Disease Predictions Over Time")
                        st.plotly_chart(fig_pred_time, use_container_width=True)
                    else:
                        st.write("No disease prediction data available")
                else:
                    st.write("No disease predictions found")
                
                # Risk assessment analytics
                st.subheader("Risk Assessment Analytics")
                
                # Convert risk assessments to DataFrame
                risk_assessments_collection = get_collection("risk_assessments")
                if risk_assessments_collection is not None:
                    assessments = list(risk_assessments_collection.find())
                    
                    if assessments:
                        # Extract risk categories
                        risk_categories = []
                        for assessment in assessments:
                            risk_categories.append(assessment["risk_profile"]["overall_category"])
                        
                        risk_category_counts = pd.Series(risk_categories).value_counts()
                        fig_risk = px.pie(values=risk_category_counts.values, names=risk_category_counts.index, title="Overall Risk Distribution")
                        st.plotly_chart(fig_risk, use_container_width=True)
                        
                        # Risk assessments over time
                        assessments_df = pd.DataFrame(assessments)
                        assessments_df["timestamp"] = pd.to_datetime(assessments_df["timestamp"])
                        assessments_df["month"] = assessments_df["timestamp"].dt.to_period("M")
                        monthly_risk = assessments_df.groupby("month").size().reset_index(name="count")
                        monthly_risk["month"] = monthly_risk["month"].astype(str)
                        
                        fig_risk_time = px.line(monthly_risk, x="month", y="count", title="Risk Assessments Over Time")
                        st.plotly_chart(fig_risk_time, use_container_width=True)
                    else:
                        st.write("No risk assessment data available")
                else:
                    st.write("No risk assessments found")
        
        elif st.session_state.current_page == "Disease Prediction":
            st.title("Disease Prediction & Risk Assessment")
            
            if user["role"] == "doctor":
                # Disease prediction for patients
                st.subheader("Disease Prediction")
                
                # Select patient
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patients = list(patients_collection.find())
                    
                    if patients:
                        patient_options = [f"{patient['user_id']} - {patient['name']}" for patient in patients]
                        selected_patient = st.selectbox("Select Patient", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                        
                        # Get patient profile
                        patient_profile = None
                        for patient in patients:
                            if patient["user_id"] == patient_id:
                                patient_profile = patient
                                break
                        
                        if patient_profile:
                            # Get patient age from date of birth
                            try:
                                birth_date = datetime.strptime(patient_profile["date_of_birth"], "%Y-%m-%d")
                                today = datetime.now()
                                age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                            except:
                                age = st.number_input("Age", min_value=0, max_value=120, value=30)
                            
                            # Input form
                            st.subheader("Patient Data")
                            col1, col2 = st.columns(2)
                            with col1:
                                gender = st.selectbox("Gender", ["Male", "Female"])
                                blood_pressure = st.number_input("Blood Pressure (Systolic)", min_value=70, max_value=200, value=120)
                                heart_rate = st.number_input("Heart Rate (bpm)", min_value=40, max_value=120, value=70)
                                temperature = st.number_input("Temperature (°C)", min_value=35.0, max_value=42.0, value=37.0, step=0.1)
                            
                            with col2:
                                glucose_level = st.number_input("Glucose Level (mg/dL)", min_value=50, max_value=300, value=90)
                                bmi = st.number_input("BMI", min_value=10.0, max_value=50.0, value=25.0, step=0.1)
                                smoking = st.selectbox("Smoking", ["No", "Yes"])
                                alcohol = st.selectbox("Alcohol", ["No", "Yes"])
                                family_history = st.selectbox("Family History of Chronic Disease", ["No", "Yes"])
                            
                            # Predict button
                            if st.button("Predict Disease"):
                                # Get model
                                model, scaler, accuracy = get_disease_prediction_model()
                                
                                # Make prediction
                                result = predict_disease(
                                    model=model,
                                    scaler=scaler,
                                    age=age,
                                    gender=gender,
                                    blood_pressure=blood_pressure,
                                    heart_rate=heart_rate,
                                    temperature=temperature,
                                    glucose_level=glucose_level,
                                    bmi=bmi,
                                    smoking=smoking,
                                    alcohol=alcohol,
                                    family_history=family_history
                                )
                                
                                # Display prediction
                                st.subheader("Prediction Result")
                                st.write(f"**Predicted Condition:** {result['prediction']}")
                                
                                # Display probabilities
                                st.subheader("Prediction Probabilities")
                                prob_df = pd.DataFrame(list(result['probabilities'].items()), columns=["Condition", "Probability"])
                                prob_df["Probability"] = prob_df["Probability"].apply(lambda x: f"{x:.2%}")
                                st.dataframe(prob_df)
                                
                                # Visualize probabilities
                                fig = px.bar(prob_df, x="Condition", y="Probability", title="Disease Prediction Probabilities")
                                st.plotly_chart(fig, use_container_width=True)
                                
                                # Display risk factors
                                st.subheader("Risk Factors")
                                if result['risk_factors']:
                                    for factor in result['risk_factors']:
                                        st.write(f"- {factor}")
                                else:
                                    st.write("No significant risk factors identified.")
                                
                                # Add prediction to health records
                                add_disease_prediction(
                                    patient_id=patient_id,
                                    predicted_by=user["username"],
                                    prediction=result['prediction'],
                                    probabilities=result['probabilities'],
                                    risk_factors=result['risk_factors'],
                                    notes=f"Based on age: {age}, gender: {gender}, BP: {blood_pressure}, HR: {heart_rate}, Temp: {temperature}, Glucose: {glucose_level}, BMI: {bmi}, Smoking: {smoking}, Alcohol: {alcohol}, Family History: {family_history}"
                                )
                
                # Risk assessment
                st.subheader("Chronic Disease Risk Assessment")
                
                if patients_collection is not None:
                    # Select patient (if not already selected)
                    if "selected_patient" not in locals():
                        selected_patient = st.selectbox("Select Patient for Risk Assessment", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                    
                    # Get patient profile
                    patient_profile = None
                    for patient in patients:
                        if patient["user_id"] == patient_id:
                            patient_profile = patient
                            break
                    
                    if patient_profile:
                        # Get patient age from date of birth
                        try:
                            birth_date = datetime.strptime(patient_profile["date_of_birth"], "%Y-%m-%d")
                            today = datetime.now()
                            age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                        except:
                            age = st.number_input("Age", min_value=0, max_value=120, value=30, key="risk_age")
                        
                        # Input form
                        col1, col2 = st.columns(2)
                        with col1:
                            gender = st.selectbox("Gender", ["Male", "Female"], key="risk_gender")
                            blood_pressure = st.number_input("Blood Pressure (Systolic)", min_value=70, max_value=200, value=120, key="risk_bp")
                            glucose_level = st.number_input("Glucose Level (mg/dL)", min_value=50, max_value=300, value=90, key="risk_glucose")
                            bmi = st.number_input("BMI", min_value=10.0, max_value=50.0, value=25.0, step=0.1, key="risk_bmi")
                        
                        with col2:
                            smoking = st.selectbox("Smoking", ["No", "Yes"], key="risk_smoking")
                            alcohol = st.selectbox("Alcohol", ["No", "Yes"], key="risk_alcohol")
                            family_history = st.selectbox("Family History of Chronic Disease", ["No", "Yes"], key="risk_family")
                            cholesterol = st.number_input("Cholesterol (mg/dL)", min_value=100, max_value=300, value=180, key="risk_cholesterol")
                        
                        # Assess button
                        if st.button("Assess Risk"):
                            # Calculate risk profile
                            risk_profile = assess_chronic_disease_risk(
                                age=age,
                                gender=gender,
                                blood_pressure=blood_pressure,
                                heart_rate=70,  # Default value
                                temperature=37.0,  # Default value
                                glucose_level=glucose_level,
                                bmi=bmi,
                                smoking=smoking,
                                alcohol=alcohol,
                                family_history=family_history,
                                cholesterol=cholesterol
                            )
                            
                            # Display risk assessment
                            st.subheader("Risk Assessment Results")
                            st.write(f"**Overall Risk:** {risk_profile['overall_category']} ({risk_profile['overall_risk']:.1f}%)")
                            
                            # Display individual risks
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Diabetes Risk", f"{risk_profile['diabetes']['risk_category']} ({risk_profile['diabetes']['risk_percentage']:.1f}%)")
                            with col2:
                                st.metric("Hypertension Risk", f"{risk_profile['hypertension']['risk_category']} ({risk_profile['hypertension']['risk_percentage']:.1f}%)")
                            with col3:
                                st.metric("Heart Disease Risk", f"{risk_profile['heart_disease']['risk_category']} ({risk_profile['heart_disease']['risk_percentage']:.1f}%)")
                            
                            # Visualize risk profile
                            risk_df = pd.DataFrame([
                                {"Disease": "Diabetes", "Risk": risk_profile['diabetes']['risk_percentage']},
                                {"Disease": "Hypertension", "Risk": risk_profile['hypertension']['risk_percentage']},
                                {"Disease": "Heart Disease", "Risk": risk_profile['heart_disease']['risk_percentage']}
                            ])
                            
                            fig = px.bar(risk_df, x="Disease", y="Risk", title="Chronic Disease Risk Assessment")
                            st.plotly_chart(fig, use_container_width=True)
                            
                            # Add risk assessment to records
                            add_risk_assessment(
                                patient_id=patient_id,
                                assessed_by=user["username"],
                                risk_profile=risk_profile,
                                notes=f"Based on age: {age}, gender: {gender}, BP: {blood_pressure}, Glucose: {glucose_level}, BMI: {bmi}, Smoking: {smoking}, Alcohol: {alcohol}, Family History: {family_history}, Cholesterol: {cholesterol}"
                            )
                
                # Symptom analysis
                st.subheader("Symptom Analysis")
                
                if patients_collection is not None:
                    # Select patient (if not already selected)
                    if "selected_patient" not in locals():
                        selected_patient = st.selectbox("Select Patient for Symptom Analysis", patient_options, key="symptom_patient")
                        patient_id = selected_patient.split(" - ")[0]
                    
                    # Symptom input
                    symptom_text = st.text_area("Enter Patient Symptoms", key="symptom_text")
                    
                    # Analyze button
                    if st.button("Analyze Symptoms"):
                        if symptom_text:
                            # Analyze symptoms
                            structured_symptoms = analyze_symptoms(symptom_text)
                            
                            # Display results
                            st.subheader("Symptom Analysis Results")
                            st.write(f"**Identified Symptoms:** {', '.join(structured_symptoms['symptoms'])}")
                            st.write(f"**Affected Body Parts:** {', '.join(structured_symptoms['body_parts'])}")
                            st.write(f"**Severity:** {structured_symptoms['severity'] or 'Not specified'}")
                            st.write(f"**Duration:** {structured_symptoms['duration'] or 'Not specified'}")
                            st.write(f"**Frequency:** {structured_symptoms['frequency'] or 'Not specified'}")
                            
                            # Display symptom categories
                            st.subheader("Symptom Categories")
                            for category, symptoms in structured_symptoms['categories'].items():
                                if symptoms:
                                    st.write(f"**{category.title()}:** {', '.join(symptoms)}")
                            
                            # Add to health records
                            add_health_record(
                                patient_id=patient_id,
                                recorded_by=user["username"],
                                record_type="Symptom Analysis",
                                value=str(structured_symptoms),
                                notes=f"Based on patient description: {symptom_text}"
                            )
                        else:
                            st.error("Please enter symptoms to analyze")
            
            elif user["role"] == "patient":
                # Disease prediction for self
                st.subheader("Disease Self-Assessment")
                st.write("Please note: This is not a medical diagnosis. Always consult with a healthcare professional.")
                
                # Get patient profile
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patient_profile = patients_collection.find_one({"user_id": user["username"]})
                    
                    if patient_profile:
                        # Get patient age from date of birth
                        try:
                            birth_date = datetime.strptime(patient_profile["date_of_birth"], "%Y-%m-%d")
                            today = datetime.now()
                            age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                        except:
                            age = st.number_input("Age", min_value=0, max_value=120, value=30)
                        
                        # Input form
                        st.subheader("Your Health Data")
                        col1, col2 = st.columns(2)
                        with col1:
                            gender = st.selectbox("Gender", ["Male", "Female"])
                            blood_pressure = st.number_input("Blood Pressure (Systolic)", min_value=70, max_value=200, value=120)
                            heart_rate = st.number_input("Heart Rate (bpm)", min_value=40, max_value=120, value=70)
                            temperature = st.number_input("Temperature (°C)", min_value=35.0, max_value=42.0, value=37.0, step=0.1)
                        
                        with col2:
                            glucose_level = st.number_input("Glucose Level (mg/dL)", min_value=50, max_value=300, value=90)
                            bmi = st.number_input("BMI", min_value=10.0, max_value=50.0, value=25.0, step=0.1)
                            smoking = st.selectbox("Smoking", ["No", "Yes"])
                            alcohol = st.selectbox("Alcohol", ["No", "Yes"])
                            family_history = st.selectbox("Family History of Chronic Disease", ["No", "Yes"])
                        
                        # Predict button
                        if st.button("Predict Disease"):
                            # Get model
                            model, scaler, accuracy = get_disease_prediction_model()
                            
                            # Make prediction
                            result = predict_disease(
                                model=model,
                                scaler=scaler,
                                age=age,
                                gender=gender,
                                blood_pressure=blood_pressure,
                                heart_rate=heart_rate,
                                temperature=temperature,
                                glucose_level=glucose_level,
                                bmi=bmi,
                                smoking=smoking,
                                alcohol=alcohol,
                                family_history=family_history
                            )
                            
                            # Display prediction
                            st.subheader("Prediction Result")
                            st.write(f"**Predicted Condition:** {result['prediction']}")
                            
                            # Display probabilities
                            st.subheader("Prediction Probabilities")
                            prob_df = pd.DataFrame(list(result['probabilities'].items()), columns=["Condition", "Probability"])
                            prob_df["Probability"] = prob_df["Probability"].apply(lambda x: f"{x:.2%}")
                            st.dataframe(prob_df)
                            
                            # Visualize probabilities
                            fig = px.bar(prob_df, x="Condition", y="Probability", title="Disease Prediction Probabilities")
                            st.plotly_chart(fig, use_container_width=True)
                            
                            # Display risk factors
                            st.subheader("Risk Factors")
                            if result['risk_factors']:
                                for factor in result['risk_factors']:
                                    st.write(f"- {factor}")
                            else:
                                st.write("No significant risk factors identified.")
                            
                            # Add prediction to health records
                            add_disease_prediction(
                                patient_id=user["username"],
                                predicted_by=user["username"],
                                prediction=result['prediction'],
                                probabilities=result['probabilities'],
                                risk_factors=result['risk_factors'],
                                notes=f"Self-assessment based on age: {age}, gender: {gender}, BP: {blood_pressure}, HR: {heart_rate}, Temp: {temperature}, Glucose: {glucose_level}, BMI: {bmi}, Smoking: {smoking}, Alcohol: {alcohol}, Family History: {family_history}"
                            )
                
                # Risk assessment
                st.subheader("Chronic Disease Risk Assessment")
                
                if patients_collection is not None:
                    patient_profile = patients_collection.find_one({"user_id": user["username"]})
                    
                    if patient_profile:
                        # Get patient age from date of birth
                        try:
                            birth_date = datetime.strptime(patient_profile["date_of_birth"], "%Y-%m-%d")
                            today = datetime.now()
                            age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                        except:
                            age = st.number_input("Age", min_value=0, max_value=120, value=30, key="risk_age_patient")
                        
                        # Input form
                        col1, col2 = st.columns(2)
                        with col1:
                            gender = st.selectbox("Gender", ["Male", "Female"], key="risk_gender_patient")
                            blood_pressure = st.number_input("Blood Pressure (Systolic)", min_value=70, max_value=200, value=120, key="risk_bp_patient")
                            glucose_level = st.number_input("Glucose Level (mg/dL)", min_value=50, max_value=300, value=90, key="risk_glucose_patient")
                            bmi = st.number_input("BMI", min_value=10.0, max_value=50.0, value=25.0, step=0.1, key="risk_bmi_patient")
                        
                        with col2:
                            smoking = st.selectbox("Smoking", ["No", "Yes"], key="risk_smoking_patient")
                            alcohol = st.selectbox("Alcohol", ["No", "Yes"], key="risk_alcohol_patient")
                            family_history = st.selectbox("Family History of Chronic Disease", ["No", "Yes"], key="risk_family_patient")
                            cholesterol = st.number_input("Cholesterol (mg/dL)", min_value=100, max_value=300, value=180, key="risk_cholesterol_patient")
                        
                        # Assess button
                        if st.button("Assess Risk"):
                            # Calculate risk profile
                            risk_profile = assess_chronic_disease_risk(
                                age=age,
                                gender=gender,
                                blood_pressure=blood_pressure,
                                heart_rate=70,  # Default value
                                temperature=37.0,  # Default value
                                glucose_level=glucose_level,
                                bmi=bmi,
                                smoking=smoking,
                                alcohol=alcohol,
                                family_history=family_history,
                                cholesterol=cholesterol
                            )
                            
                            # Display risk assessment
                            st.subheader("Risk Assessment Results")
                            st.write(f"**Overall Risk:** {risk_profile['overall_category']} ({risk_profile['overall_risk']:.1f}%)")
                            
                            # Display individual risks
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Diabetes Risk", f"{risk_profile['diabetes']['risk_category']} ({risk_profile['diabetes']['risk_percentage']:.1f}%)")
                            with col2:
                                st.metric("Hypertension Risk", f"{risk_profile['hypertension']['risk_category']} ({risk_profile['hypertension']['risk_percentage']:.1f}%)")
                            with col3:
                                st.metric("Heart Disease Risk", f"{risk_profile['heart_disease']['risk_category']} ({risk_profile['heart_disease']['risk_percentage']:.1f}%)")
                            
                            # Visualize risk profile
                            risk_df = pd.DataFrame([
                                {"Disease": "Diabetes", "Risk": risk_profile['diabetes']['risk_percentage']},
                                {"Disease": "Hypertension", "Risk": risk_profile['hypertension']['risk_percentage']},
                                {"Disease": "Heart Disease", "Risk": risk_profile['heart_disease']['risk_percentage']}
                            ])
                            
                            fig = px.bar(risk_df, x="Disease", y="Risk", title="Chronic Disease Risk Assessment")
                            st.plotly_chart(fig, use_container_width=True)
                            
                            # Add risk assessment to records
                            add_risk_assessment(
                                patient_id=user["username"],
                                assessed_by=user["username"],
                                risk_profile=risk_profile,
                                notes=f"Self-assessment based on age: {age}, gender: {gender}, BP: {blood_pressure}, Glucose: {glucose_level}, BMI: {bmi}, Smoking: {smoking}, Alcohol: {alcohol}, Family History: {family_history}, Cholesterol: {cholesterol}"
                            )
                
                # Symptom analysis
                st.subheader("Symptom Analysis")
                
                # Symptom input
                symptom_text = st.text_area("Describe Your Symptoms", key="symptom_text_patient")
                
                # Analyze button
                if st.button("Analyze Symptoms"):
                    if symptom_text:
                        # Analyze symptoms
                        structured_symptoms = analyze_symptoms(symptom_text)
                        
                        # Display results
                        st.subheader("Symptom Analysis Results")
                        st.write(f"**Identified Symptoms:** {', '.join(structured_symptoms['symptoms'])}")
                        st.write(f"**Affected Body Parts:** {', '.join(structured_symptoms['body_parts'])}")
                        st.write(f"**Severity:** {structured_symptoms['severity'] or 'Not specified'}")
                        st.write(f"**Duration:** {structured_symptoms['duration'] or 'Not specified'}")
                        st.write(f"**Frequency:** {structured_symptoms['frequency'] or 'Not specified'}")
                        
                        # Display symptom categories
                        st.subheader("Symptom Categories")
                        for category, symptoms in structured_symptoms['categories'].items():
                            if symptoms:
                                st.write(f"**{category.title()}:** {', '.join(symptoms)}")
                        
                        # Add to health records
                        add_health_record(
                            patient_id=user["username"],
                            recorded_by=user["username"],
                            record_type="Symptom Analysis",
                            value=str(structured_symptoms),
                            notes=f"Self-reported symptoms: {symptom_text}"
                        )
                    else:
                        st.error("Please enter symptoms to analyze")
            
            elif user["role"] == "nurse":
                # Disease prediction for patients
                st.subheader("Disease Prediction")
                
                # Select patient
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patients = list(patients_collection.find())
                    
                    if patients:
                        patient_options = [f"{patient['user_id']} - {patient['name']}" for patient in patients]
                        selected_patient = st.selectbox("Select Patient", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                        
                        # Get patient profile
                        patient_profile = None
                        for patient in patients:
                            if patient["user_id"] == patient_id:
                                patient_profile = patient
                                break
                        
                        if patient_profile:
                            # Get patient age from date of birth
                            try:
                                birth_date = datetime.strptime(patient_profile["date_of_birth"], "%Y-%m-%d")
                                today = datetime.now()
                                age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                            except:
                                age = st.number_input("Age", min_value=0, max_value=120, value=30)
                            
                            # Input form
                            st.subheader("Patient Data")
                            col1, col2 = st.columns(2)
                            with col1:
                                gender = st.selectbox("Gender", ["Male", "Female"])
                                blood_pressure = st.number_input("Blood Pressure (Systolic)", min_value=70, max_value=200, value=120)
                                heart_rate = st.number_input("Heart Rate (bpm)", min_value=40, max_value=120, value=70)
                                temperature = st.number_input("Temperature (°C)", min_value=35.0, max_value=42.0, value=37.0, step=0.1)
                            
                            with col2:
                                glucose_level = st.number_input("Glucose Level (mg/dL)", min_value=50, max_value=300, value=90)
                                bmi = st.number_input("BMI", min_value=10.0, max_value=50.0, value=25.0, step=0.1)
                                smoking = st.selectbox("Smoking", ["No", "Yes"])
                                alcohol = st.selectbox("Alcohol", ["No", "Yes"])
                                family_history = st.selectbox("Family History of Chronic Disease", ["No", "Yes"])
                            
                            # Predict button
                            if st.button("Predict Disease"):
                                # Get model
                                model, scaler, accuracy = get_disease_prediction_model()
                                
                                # Make prediction
                                result = predict_disease(
                                    model=model,
                                    scaler=scaler,
                                    age=age,
                                    gender=gender,
                                    blood_pressure=blood_pressure,
                                    heart_rate=heart_rate,
                                    temperature=temperature,
                                    glucose_level=glucose_level,
                                    bmi=bmi,
                                    smoking=smoking,
                                    alcohol=alcohol,
                                    family_history=family_history
                                )
                                
                                # Display prediction
                                st.subheader("Prediction Result")
                                st.write(f"**Predicted Condition:** {result['prediction']}")
                                
                                # Display probabilities
                                st.subheader("Prediction Probabilities")
                                prob_df = pd.DataFrame(list(result['probabilities'].items()), columns=["Condition", "Probability"])
                                prob_df["Probability"] = prob_df["Probability"].apply(lambda x: f"{x:.2%}")
                                st.dataframe(prob_df)
                                
                                # Visualize probabilities
                                fig = px.bar(prob_df, x="Condition", y="Probability", title="Disease Prediction Probabilities")
                                st.plotly_chart(fig, use_container_width=True)
                                
                                # Display risk factors
                                st.subheader("Risk Factors")
                                if result['risk_factors']:
                                    for factor in result['risk_factors']:
                                        st.write(f"- {factor}")
                                else:
                                    st.write("No significant risk factors identified.")
                                
                                # Add prediction to health records
                                add_disease_prediction(
                                    patient_id=patient_id,
                                    predicted_by=user["username"],
                                    prediction=result['prediction'],
                                    probabilities=result['probabilities'],
                                    risk_factors=result['risk_factors'],
                                    notes=f"Based on age: {age}, gender: {gender}, BP: {blood_pressure}, HR: {heart_rate}, Temp: {temperature}, Glucose: {glucose_level}, BMI: {bmi}, Smoking: {smoking}, Alcohol: {alcohol}, Family History: {family_history}"
                                )
                
                # Risk assessment
                st.subheader("Chronic Disease Risk Assessment")
                
                if patients_collection is not None:
                    # Select patient (if not already selected)
                    if "selected_patient" not in locals():
                        selected_patient = st.selectbox("Select Patient for Risk Assessment", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                    
                    # Get patient profile
                    patient_profile = None
                    for patient in patients:
                        if patient["user_id"] == patient_id:
                            patient_profile = patient
                            break
                    
                    if patient_profile:
                        # Get patient age from date of birth
                        try:
                            birth_date = datetime.strptime(patient_profile["date_of_birth"], "%Y-%m-%d")
                            today = datetime.now()
                            age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                        except:
                            age = st.number_input("Age", min_value=0, max_value=120, value=30, key="risk_age_nurse")
                        
                        # Input form
                        col1, col2 = st.columns(2)
                        with col1:
                            gender = st.selectbox("Gender", ["Male", "Female"], key="risk_gender_nurse")
                            blood_pressure = st.number_input("Blood Pressure (Systolic)", min_value=70, max_value=200, value=120, key="risk_bp_nurse")
                            glucose_level = st.number_input("Glucose Level (mg/dL)", min_value=50, max_value=300, value=90, key="risk_glucose_nurse")
                            bmi = st.number_input("BMI", min_value=10.0, max_value=50.0, value=25.0, step=0.1, key="risk_bmi_nurse")
                        
                        with col2:
                            smoking = st.selectbox("Smoking", ["No", "Yes"], key="risk_smoking_nurse")
                            alcohol = st.selectbox("Alcohol", ["No", "Yes"], key="risk_alcohol_nurse")
                            family_history = st.selectbox("Family History of Chronic Disease", ["No", "Yes"], key="risk_family_nurse")
                            cholesterol = st.number_input("Cholesterol (mg/dL)", min_value=100, max_value=300, value=180, key="risk_cholesterol_nurse")
                        
                        # Assess button
                        if st.button("Assess Risk"):
                            # Calculate risk profile
                            risk_profile = assess_chronic_disease_risk(
                                age=age,
                                gender=gender,
                                blood_pressure=blood_pressure,
                                heart_rate=70,  # Default value
                                temperature=37.0,  # Default value
                                glucose_level=glucose_level,
                                bmi=bmi,
                                smoking=smoking,
                                alcohol=alcohol,
                                family_history=family_history,
                                cholesterol=cholesterol
                            )
                            
                            # Display risk assessment
                            st.subheader("Risk Assessment Results")
                            st.write(f"**Overall Risk:** {risk_profile['overall_category']} ({risk_profile['overall_risk']:.1f}%)")
                            
                            # Display individual risks
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Diabetes Risk", f"{risk_profile['diabetes']['risk_category']} ({risk_profile['diabetes']['risk_percentage']:.1f}%)")
                            with col2:
                                st.metric("Hypertension Risk", f"{risk_profile['hypertension']['risk_category']} ({risk_profile['hypertension']['risk_percentage']:.1f}%)")
                            with col3:
                                st.metric("Heart Disease Risk", f"{risk_profile['heart_disease']['risk_category']} ({risk_profile['heart_disease']['risk_percentage']:.1f}%)")
                            
                            # Visualize risk profile
                            risk_df = pd.DataFrame([
                                {"Disease": "Diabetes", "Risk": risk_profile['diabetes']['risk_percentage']},
                                {"Disease": "Hypertension", "Risk": risk_profile['hypertension']['risk_percentage']},
                                {"Disease": "Heart Disease", "Risk": risk_profile['heart_disease']['risk_percentage']}
                            ])
                            
                            fig = px.bar(risk_df, x="Disease", y="Risk", title="Chronic Disease Risk Assessment")
                            st.plotly_chart(fig, use_container_width=True)
                            
                            # Add risk assessment to records
                            add_risk_assessment(
                                patient_id=patient_id,
                                assessed_by=user["username"],
                                risk_profile=risk_profile,
                                notes=f"Based on age: {age}, gender: {gender}, BP: {blood_pressure}, Glucose: {glucose_level}, BMI: {bmi}, Smoking: {smoking}, Alcohol: {alcohol}, Family History: {family_history}, Cholesterol: {cholesterol}"
                            )
                
                # Symptom analysis
                st.subheader("Symptom Analysis")
                
                if patients_collection is not None:
                    # Select patient (if not already selected)
                    if "selected_patient" not in locals():
                        selected_patient = st.selectbox("Select Patient for Symptom Analysis", patient_options, key="symptom_patient_nurse")
                        patient_id = selected_patient.split(" - ")[0]
                    
                    # Symptom input
                    symptom_text = st.text_area("Enter Patient Symptoms", key="symptom_text_nurse")
                    
                    # Analyze button
                    if st.button("Analyze Symptoms"):
                        if symptom_text:
                            # Analyze symptoms
                            structured_symptoms = analyze_symptoms(symptom_text)
                            
                            # Display results
                            st.subheader("Symptom Analysis Results")
                            st.write(f"**Identified Symptoms:** {', '.join(structured_symptoms['symptoms'])}")
                            st.write(f"**Affected Body Parts:** {', '.join(structured_symptoms['body_parts'])}")
                            st.write(f"**Severity:** {structured_symptoms['severity'] or 'Not specified'}")
                            st.write(f"**Duration:** {structured_symptoms['duration'] or 'Not specified'}")
                            st.write(f"**Frequency:** {structured_symptoms['frequency'] or 'Not specified'}")
                            
                            # Display symptom categories
                            st.subheader("Symptom Categories")
                            for category, symptoms in structured_symptoms['categories'].items():
                                if symptoms:
                                    st.write(f"**{category.title()}:** {', '.join(symptoms)}")
                            
                            # Add to health records
                            add_health_record(
                                patient_id=patient_id,
                                recorded_by=user["username"],
                                record_type="Symptom Analysis",
                                value=str(structured_symptoms),
                                notes=f"Based on patient description: {symptom_text}"
                            )
                        else:
                            st.error("Please enter symptoms to analyze")
            
            elif user["role"] == "admin":
                # Disease prediction statistics
                st.subheader("Disease Prediction Statistics")
                
                # Convert disease predictions to DataFrame
                disease_predictions_collection = get_collection("disease_predictions")
                if disease_predictions_collection is not None:
                    predictions = list(disease_predictions_collection.find())
                    
                    if predictions:
                        # Predictions by type
                        prediction_counts = {}
                        for p in predictions:
                            pred = p["prediction"]
                            prediction_counts[pred] = prediction_counts.get(pred, 0) + 1
                        
                        fig_pred = px.bar(x=list(prediction_counts.keys()), y=list(prediction_counts.values()), title="Disease Predictions by Type")
                        st.plotly_chart(fig_pred, use_container_width=True)
                        
                        # Predictions over time
                        predictions_df = pd.DataFrame(predictions)
                        predictions_df["timestamp"] = pd.to_datetime(predictions_df["timestamp"])
                        predictions_df["month"] = predictions_df["timestamp"].dt.to_period("M")
                        monthly_predictions = predictions_df.groupby("month").size().reset_index(name="count")
                        monthly_predictions["month"] = monthly_predictions["month"].astype(str)
                        
                        fig_pred_time = px.line(monthly_predictions, x="month", y="count", title="Disease Predictions Over Time")
                        st.plotly_chart(fig_pred_time, use_container_width=True)
                    else:
                        st.write("No disease prediction data available")
                else:
                    st.write("No disease predictions found")
                
                # Risk assessment statistics
                st.subheader("Risk Assessment Statistics")
                
                # Convert risk assessments to DataFrame
                risk_assessments_collection = get_collection("risk_assessments")
                if risk_assessments_collection is not None:
                    assessments = list(risk_assessments_collection.find())
                    
                    if assessments:
                        # Extract risk categories
                        risk_categories = []
                        for assessment in assessments:
                            risk_categories.append(assessment["risk_profile"]["overall_category"])
                        
                        risk_category_counts = pd.Series(risk_categories).value_counts()
                        fig_risk = px.pie(values=risk_category_counts.values, names=risk_category_counts.index, title="Overall Risk Distribution")
                        st.plotly_chart(fig_risk, use_container_width=True)
                        
                        # Risk assessments over time
                        assessments_df = pd.DataFrame(assessments)
                        assessments_df["timestamp"] = pd.to_datetime(assessments_df["timestamp"])
                        assessments_df["month"] = assessments_df["timestamp"].dt.to_period("M")
                        monthly_risk = assessments_df.groupby("month").size().reset_index(name="count")
                        monthly_risk["month"] = monthly_risk["month"].astype(str)
                        
                        fig_risk_time = px.line(monthly_risk, x="month", y="count", title="Risk Assessments Over Time")
                        st.plotly_chart(fig_risk_time, use_container_width=True)
                    else:
                        st.write("No risk assessment data available")
                else:
                    st.write("No risk assessments found")
        
        elif st.session_state.current_page == "Medical Imaging":
            st.title("Medical Imaging Analysis")
            
            if user["role"] == "doctor":
                # Upload medical image
                st.subheader("Upload Medical Image")
                
                # Select patient
                patients_collection = get_collection("patients")
                if patients_collection is not None:
                    patients = list(patients_collection.find())
                    
                    if patients:
                        patient_options = [f"{patient['user_id']} - {patient['name']}" for patient in patients]
                        selected_patient = st.selectbox("Select Patient", patient_options)
                        patient_id = selected_patient.split(" - ")[0]
                        
                        # Image type
                        image_type = st.selectbox("Image Type", ["X-Ray", "MRI", "CT Scan", "Ultrasound", "Other"])
                        
                        # Upload image
                        uploaded_file = st.file_uploader("Upload Medical Image", type=["jpg", "jpeg", "png", "dicom"])
                        
                        if uploaded_file is not None:
                            # Display image
                            image = Image.open(uploaded_file)
                            st.image(image, caption="Uploaded Medical Image", use_column_width=True)
                            
                            # Analyze button
                            if st.button("Analyze Image"):
                                # Load model
                                model = load_medical_imaging_model()
                                
                                # Analyze image
                                results = analyze_medical_image(image, model)
                                
                                # Display results
                                st.subheader("Analysis Results")
                                for i, result in enumerate(results):
                                    st.write(f"{i+1}. {result['class']}: {result['probability']:.2%}")
                                
                                # Add to medical images
                                add_medical_image(
                                    patient_id=patient_id,
                                    uploaded_by=user["username"],
                                    image_type=image_type,
                                    image_data=uploaded_file.getvalue(),
                                    notes=f"AI analysis results: {results}"
                                )
                
                # View medical images
                st.subheader("Medical Images")
                
                if patients_collection is not None:
                    # Select patient
                    selected_patient = st.selectbox("Select Patient to View Images", patient_options, key="view_images")
                    patient_id = selected_patient.split(" - ")[0]
                    
                    # Get medical images
                    images = get_medical_images(patient_id)
                    
                    if images:
                        for img in images:
                            st.subheader(f"Image ID: {img['_id']}")
                            st.write(f"Type: {img['image_type']}")
                            st.write(f"Uploaded by: {img['uploaded_by']}")
                            st.write(f"Timestamp: {img['timestamp']}")
                            st.write(f"Notes: {img['notes']}")
                            
                            # Display image
                            image = Image.open(BytesIO(img['image_data']))
                            st.image(image, caption=f"Medical Image - {img['image_type']}", use_column_width=True)
                    else:
                        st.write("No medical images found for this patient.")
            
            elif user["role"] == "patient":
                # View medical images
                st.subheader("Your Medical Images")
                
                # Get medical images
                images = get_medical_images(user["username"])
                
                if images:
                    for img in images:
                        st.subheader(f"Image ID: {img['_id']}")
                        st.write(f"Type: {img['image_type']}")
                        st.write(f"Uploaded by: {img['uploaded_by']}")
                        st.write(f"Timestamp: {img['timestamp']}")
                        st.write(f"Notes: {img['notes']}")
                        
                        # Display image
                        image = Image.open(BytesIO(img['image_data']))
                        st.image(image, caption=f"Medical Image - {img['image_type']}", use_column_width=True)
                else:
                    st.write("No medical images found.")
        
        elif st.session_state.current_page == "Wearable Data":
            st.title("Wearable Data Analysis")
            
            if user["role"] == "patient":
                # View wearable data
                st.subheader("Your Wearable Device Data")
                
                # Get wearable data
                data = get_wearable_data(user["username"])
                
                if data:
                    # Convert to DataFrame for display
                    data_df = pd.DataFrame(data)
                    data_df = data_df.sort_values(by="timestamp", ascending=False)
                    st.dataframe(data_df)
                    
                    # Visualize data
                    st.subheader("Data Visualization")
                    
                    # Get unique data types
                    data_types = list(set(record["data_type"] for record in data))
                    selected_data_type = st.selectbox("Select Data Type to Visualize", data_types)
                    
                    # Filter data by selected type
                    filtered_data = [record for record in data if record["data_type"] == selected_data_type]
                    
                    if filtered_data:
                        # Convert to DataFrame
                        viz_df = pd.DataFrame(filtered_data)
                        
                        # Try to convert value to numeric for plotting
                        try:
                            viz_df["numeric_value"] = pd.to_numeric(viz_df["data_value"])
                            
                            # Create plot
                            fig = px.line(
                                viz_df, 
                                x="timestamp", 
                                y="numeric_value",
                                title=f"{selected_data_type} Over Time"
                            )
                            st.plotly_chart(fig, use_container_width=True)
                        except:
                            st.warning("Cannot visualize this type of data")
                else:
                    st.write("No wearable data found.")
                
                # Simulate wearable data
                st.subheader("Simulate Wearable Data")
                
                device_id = st.text_input("Device ID", value="device_001")
                data_type = st.selectbox("Data Type", ["Heart Rate", "Steps", "Sleep", "Blood Oxygen", "Calories"])
                data_value = st.number_input("Data Value", value=75.0)
                
                if st.button("Add Data"):
                    add_wearable_data(
                        patient_id=user["username"],
                        device_id=device_id,
                        data_type=data_type,
                        data_value=data_value
                    )
                    st.success("Wearable data added successfully")
                    st.rerun()
                
                # Process wearable data
                st.subheader("Analyze Wearable Data")
                
                if st.button("Analyze Recent Data"):
                    # Get recent data (last 24 hours)
                    end_date = datetime.now()
                    start_date = end_date - timedelta(days=1)
                    
                    recent_data = get_wearable_data(user["username"], start_date=start_date, end_date=end_date)
                    
                    if recent_data:
                        # Process data
                        processed_data = process_wearable_data(device_id, (start_date, end_date))
                        
                        # Extract features
                        features = extract_time_series_features(processed_data)
                        
                        # Display features
                        st.subheader("Extracted Features")
                        for feature, value in features.items():
                            st.write(f"{feature.replace('_', ' ').title()}: {value}")
                        
                        # Detect anomalies
                        anomalies = detect_anomalies(features)
                        
                        # Display anomalies
                        st.subheader("Detected Anomalies")
                        if anomalies:
                            for anomaly in anomalies:
                                st.write(f"- {anomaly['type']}: {anomaly['value']} (Threshold: {anomaly['threshold']})")
                        else:
                            st.write("No anomalies detected.")
                        
                        # Visualize data
                        st.subheader("Data Visualization")
                        
                        # Heart rate over time
                        fig_hr = px.line(
                            processed_data, 
                            x="timestamp", 
                            y="heart_rate",
                            title="Heart Rate Over Time"
                        )
                        st.plotly_chart(fig_hr, use_container_width=True)
                        
                        # Steps over time
                        fig_steps = px.line(
                            processed_data, 
                            x="timestamp", 
                            y="steps",
                            title="Steps Over Time"
                        )
                        st.plotly_chart(fig_steps, use_container_width=True)
                        
                        # Sleep data
                        fig_sleep = px.line(
                            processed_data, 
                            x="timestamp", 
                            y="sleep",
                            title="Sleep Data Over Time"
                        )
                        st.plotly_chart(fig_sleep, use_container_width=True)
                    else:
                        st.write("No wearable data found for the selected time period.")
    
    else:
        # User is not logged in
        if st.session_state.current_page == "Login":
            st.title("Login")
            
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submit_button = st.form_submit_button("Login")
                
                if submit_button:
                    if username and password:
                        success, result = login_user(username, password)
                        
                        if success:
                            st.session_state.logged_in = True
                            st.session_state.user = result
                            st.success("Login successful!")
                            st.rerun()
                        else:
                            st.error(result)
                    else:
                        st.error("Please enter both username and password")
        
        elif st.session_state.current_page == "Register":
            st.title("Register")
            
            with st.form("register_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                confirm_password = st.text_input("Confirm Password", type="password")
                role = st.selectbox("Role", ["patient", "doctor", "nurse"])
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                
                submit_button = st.form_submit_button("Register")
                
                if submit_button:
                    if username and password and confirm_password:
                        if password == confirm_password:
                            success, message = register_user(
                                username=username,
                                password=password,
                                role=role,
                                email=email,
                                phone=phone
                            )
                            
                            if success:
                                st.success(message)
                                st.info("Please login with your new account")
                            else:
                                st.error(message)
                        else:
                            st.error("Passwords do not match")
                    else:
                        st.error("Please fill in all required fields")

if __name__ == "__main__":
    main()