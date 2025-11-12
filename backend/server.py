from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import time
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta, timedelta, date
import json
import tempfile
from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType
import jwt
from passlib.context import CryptContext
import email
from difflib import SequenceMatcher
import re
from email import policy
from email.parser import BytesParser
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from fastapi.responses import StreamingResponse
import io
from PyPDF2 import PdfMerger, PdfReader
import base64

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'test_database')]

# Security
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Backend URL for generating links
BACKEND_URL = os.environ.get('BACKEND_URL', 'http://localhost:8001')

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()


# ==================== DUPLICATE DETECTION FUNCTIONS ====================

def calculate_similarity(str1, str2):
    """Calculate similarity between two strings (0.0 to 1.0)"""
    if not str1 or not str2:
        return 0.0
    
    # Normalize strings
    s1 = re.sub(r'[^a-zA-ZäöüÄÖÜß0-9\s]', '', str1.lower().strip())
    s2 = re.sub(r'[^a-zA-ZäöüÄÖÜß0-9\s]', '', str2.lower().strip())
    
    return SequenceMatcher(None, s1, s2).ratio()

def is_similar_customer(name1, name2, threshold=0.85):
    """Check if two customer names are similar, but handle GmbH/AG differences"""
    if not name1 or not name2:
        return False
    
    # Extract base name without legal forms
    def extract_base_name(name):
        # Remove common legal forms
        legal_forms = ['gmbh', 'ag', 'sa', 'ltd', 'inc', 'kg', 'co', '&', 'und']
        base = name.lower()
        for form in legal_forms:
            base = re.sub(rf'\b{form}\b', '', base)
        return base.strip()
    
    base1 = extract_base_name(name1)
    base2 = extract_base_name(name2)
    
    # If base names are very similar (>90%), check legal forms
    base_similarity = calculate_similarity(base1, base2)
    
    if base_similarity > 0.9:
        # Check if legal forms are different (GmbH vs AG = different entities)
        legal_form_1 = set(re.findall(r'\b(gmbh|ag|sa|ltd|inc|kg)\b', name1.lower()))
        legal_form_2 = set(re.findall(r'\b(gmbh|ag|sa|ltd|inc|kg)\b', name2.lower()))
        
        if legal_form_1 and legal_form_2 and legal_form_1 != legal_form_2:
            return False  # Different legal forms = different entities
    
    # Use threshold for overall similarity
    overall_similarity = calculate_similarity(name1, name2)
    return overall_similarity >= threshold

def is_similar_supplier(name1, name2, threshold=0.8):
    """Check if two supplier names are similar"""
    if not name1 or not name2:
        return False
    
    return calculate_similarity(name1, name2) >= threshold

def find_existing_customer(new_customer_name, existing_customers, threshold=0.85):
    """Find existing customer by similarity"""
    for customer in existing_customers:
        if is_similar_customer(new_customer_name, customer.get('name', ''), threshold):
            return customer
    return None

def find_existing_supplier(new_supplier_name, existing_suppliers, threshold=0.8):
    """Find existing supplier by similarity"""
    for supplier in existing_suppliers:
        if is_similar_supplier(new_supplier_name, supplier.get('name', ''), threshold):
            return supplier
    return None

def find_existing_material_by_article(article_number, supplier_name, existing_materials):
    """Find existing material by article number and supplier"""
    if not article_number:
        return None
    
    for material in existing_materials:
        if (material.get('article_number', '').strip().lower() == article_number.strip().lower() and
            material.get('supplier_name', '').strip().lower() == supplier_name.strip().lower()):
            return material
    return None


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define Models
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    hashed_password: str
    tenant_id: Optional[str] = None  # None for Owner, else Tenant ID
    role: str = "handwerker"  # handwerker, buero, admin, owner
    is_owner: bool = False  # True only for platform owner
    full_name: Optional[str] = None
    email: Optional[str] = None
    is_active: bool = True
    permissions: Optional[dict] = None  # Custom permissions override
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: Optional[str] = None  # User ID who created this user

class UserLogin(BaseModel):
    username: str
    password: str

class UserRegister(BaseModel):
    username: str
    password: str

class PasswordChange(BaseModel):
    old_password: str
    new_password: str

class PasswordReset(BaseModel):
    new_password: str

class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "handwerker"
    full_name: Optional[str] = None
    email: Optional[str] = None

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None

class Token(BaseModel):
    access_token: str
    token_type: str

class OrderReport(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    date: Optional[str] = None  # Date of work
    time: Optional[str] = None  # Time of work
    work_performed: Optional[str] = None  # Description of work
    hours_spent: Optional[float] = None  # Hours worked
    hourly_rate: Optional[float] = 115.00  # Hourly rate in CHF (default 115.00)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class OrderMaterial(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    material: str
    quantity: Optional[float] = None
    unit: Optional[str] = None
    price: Optional[float] = None  # Price per item in CHF
    article_number: Optional[str] = None  # Format: "02 - 325692" (supplier_id - article_id)

class Order(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str  # Multi-tenancy - which company/firm this belongs to
    internal_reference: str
    date_received: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    client: Optional[str] = None
    customer_id: Optional[str] = None  # Reference to Customer in database
    property_name: Optional[str] = None
    location: Optional[str] = None
    object_info: Optional[str] = None
    contact_person: Optional[str] = None
    job_description: Optional[str] = None
    billing_address: Optional[str] = None
    total_amount: Optional[str] = None
    order_number: Optional[str] = None
    remarks: Optional[str] = None
    internal_notes: Optional[str] = None  # Internal notes (not for customer, not in PDF)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    filename: Optional[str] = None
    original_file_data: Optional[str] = None
    archived: bool = False
    archived_at: Optional[datetime] = None
    status: str = "offen"  # offen, terminiert, in_bearbeitung, erledigt, verrechnet
    reports: List[OrderReport] = []
    materials: List[OrderMaterial] = []
    supplier_id: Optional[str] = None  # Reference to Supplier (for material lists)

class OrderCreate(BaseModel):
    internal_reference: str
    date_received: datetime
    client: Optional[str] = None
    property_name: Optional[str] = None
    location: Optional[str] = None
    object_info: Optional[str] = None
    contact_person: Optional[str] = None
    job_description: Optional[str] = None
    billing_address: Optional[str] = None
    total_amount: Optional[str] = None
    order_number: Optional[str] = None
    remarks: Optional[str] = None
    internal_notes: Optional[str] = None
    filename: Optional[str] = None

class Supplier(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str  # Multi-tenancy
    name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Customer(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str  # Multi-tenancy
    name: str
    contact_info: Optional[str] = None  # Can store phone, email, address, etc.
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class MaterialPoolItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    material_name: str
    article_number: str  # Format: "XX - XXXXXX" (supplier_id - article_id)
    price: float  # CHF
    unit: Optional[str] = None
    supplier_id: Optional[str] = None  # Reference to Supplier
    supplier_name: Optional[str] = None  # Denormalized for quick access
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    tenant_id: Optional[str] = None  # Multi-tenancy support

class Tenant(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str  # Company/Firm name
    company_name: Optional[str] = None  # Official company name (can differ from display name)
    address: Optional[str] = None  # Company address
    contact_email: Optional[str] = None  # Primary contact email
    contact_phone: Optional[str] = None  # Primary contact phone
    is_active: bool = True  # Can be deactivated by owner
    subscription_plan: str = "trial"  # trial, basic, professional, enterprise
    subscription_status: str = "active"  # active, suspended, cancelled, expired
    subscription_expires: Optional[datetime] = None
    billing_info: Optional[dict] = None  # Billing details (JSON)
    owner_notes: Optional[str] = None  # Notes from platform owner
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: Optional[str] = None  # Owner user ID who created this tenant

class TenantCreate(BaseModel):
    name: str
    company_name: Optional[str] = None
    address: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    subscription_plan: str = "trial"
    subscription_expires: Optional[datetime] = None
    billing_info: Optional[dict] = None
    owner_notes: Optional[str] = None

class TenantUpdate(BaseModel):
    name: Optional[str] = None
    company_name: Optional[str] = None
    address: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    subscription_plan: Optional[str] = None
    subscription_status: Optional[str] = None
    subscription_expires: Optional[datetime] = None
    billing_info: Optional[dict] = None
    is_active: Optional[bool] = None
    owner_notes: Optional[str] = None

class TenantSettings(BaseModel):
    default_hourly_rate: Optional[float] = 115.00
    currency: Optional[str] = "CHF"
    logo_url: Optional[str] = None
    primary_color: Optional[str] = "#0ea5e9"
    invoice_footer: Optional[str] = None
    auto_archive_days: Optional[int] = 90

class AuditLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: Optional[str] = None  # None for platform-wide actions
    user_id: str
    username: str  # Denormalized for quick display
    action: str  # e.g., "user_created", "user_updated", "order_created", "login"
    resource_type: str  # e.g., "user", "order", "tenant"
    resource_id: Optional[str] = None
    details: Optional[dict] = None  # Additional context
    ip_address: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Comment(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    order_id: str
    tenant_id: str
    user_id: str
    username: str  # Denormalized for quick display
    text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_deleted: bool = False


# Helper functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

# Helper function for CHF formatting with thousands separator
def format_chf(amount):
    """Format amount as CHF X'XXX.XX"""
    if amount is None or amount == '':
        return ''
    try:
        # Convert to float and format with Swiss thousands separator
        num = float(amount)
        # Format with 2 decimals
        formatted = f"{num:,.2f}"
        # Replace comma with apostrophe for Swiss format
        formatted = formatted.replace(',', "'")
        return f"CHF {formatted}"
    except:
        return str(amount)


# Role-based permissions
ROLE_PERMISSIONS = {
    "handwerker": {
        "view_active": True,
        "view_billing": False,
        "view_invoiced": False,
        "view_archived": False,
        "edit_rapport": True,
        "edit_fields": True,
        "edit_materials": True,
        "view_customers": False,
        "view_suppliers": False,
        "view_products": False,
        "manage_users": False,
        "manage_tenants": False,
    },
    "buero": {
        "view_active": True,
        "view_billing": True,
        "view_invoiced": True,
        "view_archived": True,
        "edit_rapport": True,
        "edit_fields": True,
        "edit_materials": True,
        "edit_status": True,
        "create_orders": True,
        "view_customers": True,
        "view_suppliers": True,
        "view_products": True,
        "manage_users": False,
        "manage_tenants": False,
    },
    "admin": {
        "view_active": True,
        "view_billing": True,
        "view_invoiced": True,
        "view_archived": True,
        "edit_rapport": True,
        "edit_fields": True,
        "edit_materials": True,
        "edit_status": True,
        "create_orders": True,
        "archive_orders": True,
        "view_customers": True,
        "edit_customers": True,
        "view_suppliers": True,
        "edit_suppliers": True,
        "view_products": True,
        "edit_products": True,
        "manage_users": True,
        "manage_tenants": False,
    },
    "owner": {
        # Owner has all permissions
        "view_active": True,
        "view_billing": True,
        "view_invoiced": True,
        "view_archived": True,
        "edit_rapport": True,
        "edit_fields": True,
        "edit_materials": True,
        "edit_status": True,
        "create_orders": True,
        "archive_orders": True,
        "view_customers": True,
        "edit_customers": True,
        "view_suppliers": True,
        "edit_suppliers": True,
        "view_products": True,
        "edit_products": True,
        "manage_users": True,
        "manage_tenants": True,
        "view_all_tenants": True,
    }
}

def get_user_permissions(user: User) -> dict:
    """Get effective permissions for a user"""
    if user.is_owner:
        return ROLE_PERMISSIONS["owner"]
    
    # Start with role-based permissions
    permissions = ROLE_PERMISSIONS.get(user.role, ROLE_PERMISSIONS["handwerker"]).copy()
    
    # Override with custom permissions if set
    if user.permissions:
        permissions.update(user.permissions)
    
    return permissions

def check_permission(user: User, permission: str) -> bool:
    """Check if user has specific permission"""
    permissions = get_user_permissions(user)
    return permissions.get(permission, False)

async def get_current_user_with_tenant(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Get current user and validate tenant access"""
    user = await get_current_user(credentials)
    


def get_tenant_filter(user: User) -> dict:
    """Get MongoDB filter for tenant isolation"""
    if user.is_owner:
        # Owner sees everything
        return {}
    elif user.tenant_id:
        # Regular user sees only their tenant
        return {"tenant_id": user.tenant_id}
    else:
        # No tenant = see nothing
        return {"tenant_id": "___INVALID___"}

async def get_current_user_with_tenant(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Get current user and validate tenant access"""
    user = await get_current_user(credentials)
    
    # Owner can access everything
    if user.is_owner:
        return user
    
    # Regular users must have tenant_id
    if not user.tenant_id:
        raise HTTPException(status_code=403, detail="User not assigned to any tenant")
    
    # Check if tenant is active
    tenant = await db.tenants.find_one({"id": user.tenant_id}, {"_id": 0})
    if not tenant or not tenant.get("is_active"):
        raise HTTPException(status_code=403, detail="Tenant is not active")
    
    return user


def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        
        user = await db.users.find_one({"username": username}, {"_id": 0})
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return User(**user)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")


async def get_user_from_token(token_str: str) -> User:
    """Validate token and return user"""
    try:
        payload = jwt.decode(token_str, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user = await db.users.find_one({"username": username}, {"_id": 0})
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return User(**user)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except Exception as e:
        logging.error(f"Token validation error: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")

async def get_next_reference_number():
    """Generate next sequential reference number (5 digits)"""
    # Find the highest reference number
    orders = await db.orders.find({}, {"internal_reference": 1}).to_list(10000)
    
    if not orders:
        return "00001"
    
    # Extract numbers and find max
    numbers = []
    for order in orders:
        ref = order.get('internal_reference', '00000')
        try:
            numbers.append(int(ref))
        except ValueError:
            continue
    
    if not numbers:
        return "00001"
    
    next_num = max(numbers) + 1
    return f"{next_num:05d}"

def parse_msg_file(file_path):
    """Parse .msg file and extract email data"""
    import extract_msg
    
    # Open and process MSG file properly to avoid OLE file closure issues
    msg = extract_msg.Message(file_path)
    
    try:
        email_from = msg.sender or 'Unknown'
        email_subject = msg.subject or 'No Subject'
        email_date = msg.date or ''
        email_body = msg.body or ''
        
        pdf_attachments = []
        
        # Extract PDF attachments
        for attachment in msg.attachments:
            att_name = attachment.longFilename or attachment.shortFilename or 'attachment'
            if att_name.lower().endswith('.pdf'):
                pdf_attachments.append((att_name, attachment.data))
        
        result = {
            'from': email_from,
            'subject': email_subject,
            'date': str(email_date),
            'body': email_body,
            'pdf_attachments': pdf_attachments
        }
    finally:
        # Properly close the MSG file
        msg.close()
    
    return result
def parse_eml_file(file_path: str):
    """Parse .eml file and extract email content and attachments"""
    with open(file_path, 'rb') as f:
        msg = BytesParser(policy=policy.default).parse(f)
    
    # Extract email metadata
    email_from = msg.get('From', 'Unknown')
    email_subject = msg.get('Subject', 'No Subject')
    email_date = msg.get('Date', '')
    
    # Extract email body
    email_body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == 'text/plain':
                email_body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                break
            elif part.get_content_type() == 'text/html' and not email_body:
                email_body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
    else:
        email_body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
    
    # Extract PDF attachments
    pdf_attachments = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_disposition() == 'attachment':
                filename = part.get_filename()
                if filename and filename.lower().endswith('.pdf'):
                    pdf_data = part.get_payload(decode=True)
                    pdf_attachments.append((filename, pdf_data))
    
    return {
        'from': email_from,
        'subject': email_subject,
        'date': email_date,
        'body': email_body,
        'pdf_attachments': pdf_attachments
    }

# Authentication routes
@api_router.post("/register", response_model=Token)
async def register(user_data: UserRegister):
    """Register a new user (initial setup)"""
    # Check if user already exists
    existing_user = await db.users.find_one({"username": user_data.username})
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    # Create new user
    user = User(
        username=user_data.username,
        hashed_password=get_password_hash(user_data.password)
    )
    
    doc = user.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.users.insert_one(doc)
    
    # Create access token
    access_token = create_access_token(data={"sub": user.username})
    return Token(access_token=access_token, token_type="bearer")

@api_router.post("/login", response_model=Token)
async def login(user_data: UserLogin):
    """Login and get access token"""
    user = await db.users.find_one({"username": user_data.username}, {"_id": 0})
    
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    # Check if user is active
    if not user.get('is_active', True):
        raise HTTPException(status_code=403, detail="User account is deactivated")
    
    if not verify_password(user_data.password, user['hashed_password']):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    # Include role, tenant_id, and is_owner in token
    token_data = {
        "sub": user['username'],
        "role": user.get('role', 'handwerker'),
        "tenant_id": user.get('tenant_id'),
        "is_owner": user.get('is_owner', False)
    }
    
    access_token = create_access_token(data=token_data)
    
    # Audit log for login
    try:
        user_obj = User(**user)
        await create_audit_log(
            user=user_obj,
            action="user_login",
            resource_type="user",
            resource_id=user['id']
        )
    except Exception as e:
        logging.error(f"Error creating login audit log: {e}")
    
    return Token(access_token=access_token, token_type="bearer")

@api_router.post("/change-password")
async def change_password(password_data: PasswordChange, current_user: User = Depends(get_current_user)):
    """Change user password"""
    # Verify old password
    if not verify_password(password_data.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect old password")
    
    # Update password
    new_hashed_password = get_password_hash(password_data.new_password)
    await db.users.update_one(
        {"username": current_user.username},
        {"$set": {"hashed_password": new_hashed_password}}
    )
    
    return {"message": "Password changed successfully"}

@api_router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user info"""
    return {"username": current_user.username}

# Order routes (protected)
@api_router.get("/")
async def root():
    return {"message": "Order Extraction System API"}

@api_router.post("/extract-order", response_model=Order)
async def extract_order(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    """Extract order information from uploaded PDF, EML or MSG file"""
    try:
        # Validate file type
        file_lower = file.filename.lower()
        if not (file_lower.endswith('.pdf') or file_lower.endswith('.eml') or file_lower.endswith('.msg')):
            raise HTTPException(status_code=400, detail="Only PDF, EML and MSG files are supported")
        
        # Read file content
        content = await file.read()
        
        # Encode original file as base64 for storage
        original_file_base64 = base64.b64encode(content).decode('utf-8')
        
        # Save uploaded file temporarily
        if file_lower.endswith('.pdf'):
            suffix = '.pdf'
        elif file_lower.endswith('.msg'):
            suffix = '.msg'
        else:
            suffix = '.eml'
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(content)
            temp_file_path = temp_file.name
        
        try:
            api_key = os.environ.get('EMERGENT_LLM_KEY')
            if not api_key:
                raise HTTPException(status_code=500, detail="API key not configured")
            
            chat = LlmChat(
                api_key=api_key,
                session_id=f"order-extraction-{uuid.uuid4()}",
                system_message="You are an assistant that extracts structured information from job order documents and emails. Extract all relevant details and return them in JSON format."
            ).with_model("gemini", "gemini-2.0-flash")
            
            extraction_prompt = """Please extract the following information from this document/email and return it in JSON format:

{
  "client": "CRITICAL: The company or person who ORIGINALLY SENT/ORDERED this work. This is the PAYING CUSTOMER who will be invoiced. Look carefully at: 1) Email sender ('From' field), 2) Who is placing/ordering the work, 3) Company letterhead, 4) Signature at bottom of email. Examples: 'Apleona Schweiz AG' (property management), 'Müller Immobilien GmbH', 'Herr Weber' (private property owner). DO NOT confuse with: service providers, contractors, tenants at property, or maintenance staff mentioned in the document.",
  "property_name": "property name or address (Liegenschaft)",
  "location": "location or city",
  "object_info": "building/unit information",
  "contact_person": "IMPORTANT: Contact person at the property/object location INCLUDING their contact details (phone, email if available). Format: Name, Phone, Email. This should be the person who is on-site at the property (e.g., tenant, resident, caretaker). Example: 'Max Müller, 079 123 45 67, max@example.com' or 'Frau Schmidt, 078 987 65 43'. Do NOT use the ordering company's contact person.",
  "job_description": "description of the work to be done",
  "billing_address": "billing address", 
  "total_amount": "cost limit or maximum budget (Kostendach) - ONLY if explicitly mentioned in the document. If no cost limit/budget is stated, return null",
  "order_number": "IMPORTANT: The official external order/reference number that should be used for customer invoicing. This is typically labeled as 'Auftragsnummer', 'Referenznummer', 'Order Number', 'Ref-Nr', or similar. If multiple numbers exist in the document, choose the one that appears to be the main order/reference number (not internal codes, phone numbers, or building numbers). If NO clear order/reference number exists, return null - do NOT make up a number or use irrelevant numbers.",
  "remarks": "any additional important information, instructions or notes from the email/document (Bemerkungen)"
}

CRITICAL INSTRUCTIONS for 'client' (Auftraggeber):
1. The client is WHO WILL PAY THE BILL - the ordering customer
2. Look at email signature, letterhead, "From" field, sender information  
3. Common patterns: "Apleona", "Immobilienverwaltung", "Verwaltung", "GmbH", "AG", private names
4. The client is typically the property management company, real estate company, or private property owner
5. IGNORE: handwerker firms, contractors, service providers, maintenance companies, tenants
6. ASK YOURSELF: "Who ordered this work and will receive the invoice?"

CRITICAL for contact_person field:
- This must be the company or person who SENT the order/email (the ordering party)
- Look at: email sender, who is requesting the work, who placed the order
- Examples: "Apleona Schweiz AG", "XY Immobilienverwaltung", "Herr Privatbesitzer"
- Do NOT use: service providers, contractors, or third-party companies mentioned in the document
- This is the party you will invoice for this work

CRITICAL for contact_person field:
- This should be the person AT THE PROPERTY/OBJECT (on-site contact) WITH their contact details
- Include: Name, Phone number, Email address (if available)
- Format examples: 
  * "Max Müller, 079 123 45 67, max.mueller@email.com"
  * "Frau Schmidt, 078 987 65 43"
  * "Hans Meier, +41 79 111 22 33"
- Examples: tenant, resident, apartment owner, caretaker at the location
- Do NOT use: the person from the ordering company (Auftraggeber), property management contact who sent the order
- Look for context like: "Mieter", "Bewohner", "Kontakt vor Ort", "Ansprechpartner Objekt"
- If no on-site contact person is mentioned, return null

CRITICAL for order_number field:
- Only extract if there is a clear, official order or reference number
- Look for labels like: "Auftragsnummer", "Referenznummer", "Order No", "Ref-Nr", "Reference", "Order ID"
- If the document contains multiple numbers, prioritize the one that appears in the header or is explicitly labeled as the order/reference number
- Do NOT use: phone numbers, building numbers, apartment numbers, internal codes, or random numbers
- If uncertain or no clear number exists: return null

CRITICAL for total_amount field (Kostendach):
- Only extract if there is an explicitly mentioned cost limit, budget, or maximum amount
- Look for labels like: "Kostendach", "Budget", "Maximalbetrag", "Kostenlimit", "bis CHF", "max. CHF"
- If NO cost limit is mentioned, return null
- Do NOT use: invoice amounts, hourly rates, or estimated costs unless explicitly stated as a limit

If any other field is not found in the document, use null for that field. Return ONLY the JSON object, no additional text."""
            
            # Handle .eml files
            if file_lower.endswith('.eml'):
                email_data = parse_eml_file(temp_file_path)
                
                # If there are PDF attachments, process them
                if email_data['pdf_attachments']:
                    # Save first PDF attachment
                    pdf_filename, pdf_data = email_data['pdf_attachments'][0]
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as pdf_file:
                        pdf_file.write(pdf_data)
                        pdf_temp_path = pdf_file.name
                    
                    try:
                        pdf_file_obj = FileContentWithMimeType(
                            file_path=pdf_temp_path,
                            mime_type="application/pdf"
                        )
                        
                        # Create enhanced prompt with email context
                        enhanced_prompt = f"""Email received:
From: {email_data['from']}
Subject: {email_data['subject']}
Date: {email_data['date']}

Email Body:
{email_data['body'][:1000]}

---

{extraction_prompt}"""
                        
                        user_message = UserMessage(
                            text=enhanced_prompt,
                            file_contents=[pdf_file_obj]
                        )
                        
                        response = await chat.send_message(user_message)
                    finally:
                        if os.path.exists(pdf_temp_path):
                            os.unlink(pdf_temp_path)
                else:
                    # No PDF attachment, just analyze email body
                    enhanced_prompt = f"""Email received:
From: {email_data['from']}
Subject: {email_data['subject']}
Date: {email_data['date']}

Email Body:
{email_data['body']}

---

{extraction_prompt}"""
                    
                    user_message = UserMessage(text=enhanced_prompt)
                    response = await chat.send_message(user_message)
            elif file_lower.endswith('.msg'):
                # Handle .msg files
                email_data = parse_msg_file(temp_file_path)
                
                # If there are PDF attachments, process them
                if email_data['pdf_attachments']:
                    # Save first PDF attachment
                    pdf_filename, pdf_data = email_data['pdf_attachments'][0]
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as pdf_file:
                        pdf_file.write(pdf_data)
                        pdf_temp_path = pdf_file.name
                    
                    try:
                        pdf_file_obj = FileContentWithMimeType(
                            file_path=pdf_temp_path,
                            mime_type="application/pdf"
                        )
                        
                        # Create enhanced prompt with email context
                        enhanced_prompt = f"""Email received:
From: {email_data['from']}
Subject: {email_data['subject']}
Date: {email_data['date']}

Email Body:
{email_data['body'][:1000]}

---

{extraction_prompt}"""
                        
                        user_message = UserMessage(
                            text=enhanced_prompt,
                            file_contents=[pdf_file_obj]
                        )
                        
                        response = await chat.send_message(user_message)
                    finally:
                        if os.path.exists(pdf_temp_path):
                            os.unlink(pdf_temp_path)
                else:
                    # No PDF attachment, just analyze email body
                    enhanced_prompt = f"""Email received:
From: {email_data['from']}
Subject: {email_data['subject']}
Date: {email_data['date']}

Email Body:
{email_data['body']}

---

{extraction_prompt}"""
                    
                    user_message = UserMessage(text=enhanced_prompt)
                    response = await chat.send_message(user_message)
            else:
                # Handle PDF files
                pdf_file = FileContentWithMimeType(
                    file_path=temp_file_path,
                    mime_type="application/pdf"
                )
                
                user_message = UserMessage(
                    text=extraction_prompt,
                    file_contents=[pdf_file]
                )
                
                response = await chat.send_message(user_message)
            
            # Parse the response
            response_text = response.strip()
            if response_text.startswith('```'):
                response_text = response_text.split('```')[1]
                if response_text.startswith('json'):
                    response_text = response_text[4:]
                response_text = response_text.strip()
            
            extracted_data = json.loads(response_text)
            
            # Generate internal reference number
            internal_ref = await get_next_reference_number()
            
            # Create order object
            order_data = OrderCreate(
                internal_reference=internal_ref,
                date_received=datetime.now(timezone.utc),
                client=extracted_data.get('client'),
                property_name=extracted_data.get('property_name'),
                location=extracted_data.get('location'),
                object_info=extracted_data.get('object_info'),
                contact_person=extracted_data.get('contact_person'),
                job_description=extracted_data.get('job_description'),
                billing_address=extracted_data.get('billing_address'),
                total_amount=extracted_data.get('total_amount'),
                order_number=extracted_data.get('order_number'),
                remarks=extracted_data.get('remarks'),
                filename=file.filename
            )
            
            order_obj = Order(
                **order_data.model_dump(), 
                original_file_data=original_file_base64,
                tenant_id=current_user.tenant_id  # Add tenant_id
            )
            
            # Intelligent Learning System: Save/update customer (Auftraggeber) with duplicate detection
            customer_id = None
            client_name = extracted_data.get('client')
            if client_name and client_name.lower() != 'null':
                # Get existing customers for similarity check
                existing_customers = await db.customers.find(
                    {"tenant_id": current_user.tenant_id}, 
                    {"_id": 0}
                ).to_list(1000)
                
                # Check for similar existing customer
                similar_customer = find_existing_customer(client_name, existing_customers, threshold=0.85)
                
                if similar_customer:
                    customer_id = similar_customer['id']
                    logging.info(f"Found similar customer: '{client_name}' matched with existing '{similar_customer['name']}' (ID: {customer_id})")
                else:
                    # Create new customer with tenant_id
                    new_customer = Customer(
                        name=client_name,
                        tenant_id=current_user.tenant_id
                    )
                    customer_dict = new_customer.model_dump()
                    customer_dict['created_at'] = customer_dict['created_at'].isoformat()
                    customer_dict['updated_at'] = customer_dict['updated_at'].isoformat()
                    await db.customers.insert_one(customer_dict)
                    customer_id = new_customer.id
                    logging.info(f"Created new customer: {client_name} with ID {customer_id}")
            
            # Add customer_id to order
            order_dict = order_obj.model_dump()
            order_dict['customer_id'] = customer_id
            
            # Convert to dict and serialize datetime to ISO string for MongoDB
            doc = order_dict
            doc['created_at'] = doc['created_at'].isoformat()
            doc['date_received'] = doc['date_received'].isoformat()
            
            # Save to MongoDB
            await db.orders.insert_one(doc)
            
            # Add default "Klein- und Reinigungsmaterial" to the order
            default_material = OrderMaterial(
                article_number="BF99999",
                material="Klein- und Reinigungsmaterial",
                quantity=1,
                unit="Stück",
                price=20.00
            )
            material_dict = default_material.model_dump()
            
            # Add to order's materials array
            await db.orders.update_one(
                {"id": order_obj.id},
                {"$push": {"materials": material_dict}}
            )
            
            return order_obj
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
    
    except HTTPException:
        raise
    except json.JSONDecodeError as e:
        logging.error(f"Failed to parse JSON response: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to parse extracted data: {str(e)}")
    except Exception as e:
        logging.error(f"Error extracting order: {e}")
        raise HTTPException(status_code=500, detail=f"Error extracting order: {str(e)}")


@api_router.post("/orders/manual", response_model=Order)
async def create_manual_order(order_create: OrderCreate, current_user: User = Depends(get_current_user)):
    """Create an order manually"""
    try:
        # Generate internal reference if not provided
        internal_ref = await get_next_reference_number()
        
        # Intelligent Learning System: Save/update customer with duplicate detection
        customer_id = None
        if order_create.client:
            # Get existing customers for similarity check
            existing_customers = await db.customers.find(
                {"tenant_id": current_user.tenant_id}, 
                {"_id": 0}
            ).to_list(1000)
            
            # Check for similar existing customer
            similar_customer = find_existing_customer(order_create.client, existing_customers, threshold=0.85)
            
            if similar_customer:
                customer_id = similar_customer['id']
                logging.info(f"Found similar customer: '{order_create.client}' matched with existing '{similar_customer['name']}' (ID: {customer_id})")
            else:
                # Create new customer with tenant_id
                new_customer = Customer(
                    name=order_create.client,
                    tenant_id=current_user.tenant_id
                )
                customer_dict = new_customer.model_dump()
                customer_dict['created_at'] = customer_dict['created_at'].isoformat()
                customer_dict['updated_at'] = customer_dict['updated_at'].isoformat()
                await db.customers.insert_one(customer_dict)
                customer_id = new_customer.id
                logging.info(f"Created new customer: {order_create.client} with ID {customer_id}")
        
        # Create order object
        order_data = order_create.model_dump()
        order_data['internal_reference'] = internal_ref
        order_data['customer_id'] = customer_id
        order_data['tenant_id'] = current_user.tenant_id
        
        order_obj = Order(**order_data)
        
        # Convert to dict and serialize datetime to ISO string for MongoDB
        doc = order_obj.model_dump()
        doc['created_at'] = doc['created_at'].isoformat()
        doc['date_received'] = doc['date_received'].isoformat()
        
        # Save to MongoDB
        await db.orders.insert_one(doc)
        
        # Add default "Klein- und Reinigungsmaterial" to the order
        default_material = OrderMaterial(
            article_number="BF99999",
            material="Klein- und Reinigungsmaterial",
            quantity=1,
            unit="Stück",
            price=20.00
        )
        material_dict = default_material.model_dump()
        
        # Add to order's materials array
        await db.orders.update_one(
            {"id": order_obj.id},
            {"$push": {"materials": material_dict}}
        )
        
        return order_obj
    except Exception as e:
        logging.error(f"Error creating manual order: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating manual order: {str(e)}")


@api_router.get("/orders", response_model=List[Order])
async def get_orders(current_user: User = Depends(get_current_user), archived: bool = False):
    """Get all extracted orders (active or archived)"""
    try:
        # Filter based on archived status AND tenant_id
        query = {"archived": archived}
        
        # Non-owner users only see their tenant's orders
        if not current_user.is_owner and current_user.tenant_id:
            query["tenant_id"] = current_user.tenant_id
        
        # Handwerker role: only see "active" status orders (offen, terminiert, in_bearbeitung)
        if current_user.role == "handwerker":
            query["status"] = {"$in": ["offen", "terminiert", "in_bearbeitung"]}
        
        orders = await db.orders.find(query, {"_id": 0}).sort("date_received", -1).to_list(1000)
        
        for order in orders:
            if isinstance(order.get('created_at'), str):
                order['created_at'] = datetime.fromisoformat(order['created_at'])
            if isinstance(order.get('date_received'), str):
                order['date_received'] = datetime.fromisoformat(order['date_received'])
            if isinstance(order.get('archived_at'), str):
                order['archived_at'] = datetime.fromisoformat(order['archived_at'])
            
            # Sort materials: Fix-Material (BF99999) always at the bottom
            if 'materials' in order and order['materials']:
                materials = order['materials']
                # Sort: non-BF99999 first, then BF99999 last
                sorted_materials = sorted(materials, key=lambda m: (m.get('article_number') == 'BF99999', m.get('created_at', '')))
                order['materials'] = sorted_materials
        
        return orders
    except Exception as e:
        logging.error(f"Error fetching orders: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching orders: {str(e)}")

@api_router.delete("/orders/{order_id}")
async def delete_order(order_id: str, current_user: User = Depends(get_current_user)):
    """Archive an order by ID (soft delete)"""
    try:
        # Update order to set archived flag
        result = await db.orders.update_one(
            {"id": order_id},
            {"$set": {
                "archived": True,
                "archived_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        return {"message": "Order archived successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error archiving order: {e}")
        raise HTTPException(status_code=500, detail=f"Error archiving order: {str(e)}")

@api_router.post("/orders/{order_id}/restore")
async def restore_order(order_id: str, current_user: User = Depends(get_current_user)):
    """Restore an archived order and recalculate status based on existing data"""
    try:
        # First, get the order to check its current data
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Determine the correct status based on existing rapport data
        reports = order.get('reports', [])
        new_status = 'offen'  # Default status
        
        if reports:
            # Check if any report has date and time set
            has_date_time = any(r.get('date') and r.get('time') for r in reports)
            # Check if any report has work performed
            has_work = any(r.get('work_performed') for r in reports)
            
            if has_work:
                # If there's work performed, check if the date is today or past
                today = date.today()
                for report in reports:
                    report_date = report.get('date')
                    if report_date:
                        try:
                            # Parse date string (format: YYYY-MM-DD)
                            report_date_obj = datetime.strptime(report_date, '%Y-%m-%d').date()
                            if report_date_obj <= today:
                                new_status = 'in_bearbeitung'
                                break
                        except:
                            pass
                
                # If no past/today date found but work exists, still set to in_bearbeitung
                if new_status == 'offen' and has_work:
                    new_status = 'in_bearbeitung'
            elif has_date_time:
                # If date and time are set but no work yet, set to terminiert
                new_status = 'terminiert'
        
        # Restore the order with the new status
        result = await db.orders.update_one(
            {"id": order_id},
            {"$set": {
                "archived": False,
                "archived_at": None,
                "status": new_status
            }}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        logging.info(f"Order {order_id} restored with status: {new_status}")
        return {"message": "Order restored successfully", "new_status": new_status}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error restoring order: {e}")
        raise HTTPException(status_code=500, detail=f"Error restoring order: {str(e)}")

@api_router.patch("/orders/{order_id}/field")
async def update_order_field(
    order_id: str,
    field_name: str,
    field_value: str,
    current_user: User = Depends(get_current_user)
):
    """Update a single field of an order"""
    try:
        # Allowed fields to update
        allowed_fields = [
            "client", "property_name", "location", "object_info",
            "contact_person", "job_description", "billing_address",
            "total_amount", "order_number", "remarks", "internal_notes"
        ]
        
        if field_name not in allowed_fields:
            raise HTTPException(status_code=400, detail=f"Field '{field_name}' cannot be updated")
        
        # Update the field
        result = await db.orders.update_one(
            {"id": order_id},
            {"$set": {field_name: field_value}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # If client field is updated, also update/create customer
        if field_name == "client" and field_value:
            existing_customer = await db.customers.find_one(
                {"name": {"$regex": f"^{field_value}$", "$options": "i"}},
                {"_id": 0}
            )
            if not existing_customer:
                # Create new customer with tenant_id
                new_customer = Customer(
                    name=field_value,
                    tenant_id=current_user.tenant_id
                )
                customer_dict = new_customer.model_dump()
                customer_dict['created_at'] = customer_dict['created_at'].isoformat()
                customer_dict['updated_at'] = customer_dict['updated_at'].isoformat()
                await db.customers.insert_one(customer_dict)
                
                # Update order with customer_id
                await db.orders.update_one(
                    {"id": order_id},
                    {"$set": {"customer_id": new_customer.id}}
                )
                logging.info(f"Created new customer: {field_value}")
            else:
                # Update order with existing customer_id
                await db.orders.update_one(
                    {"id": order_id},
                    {"$set": {"customer_id": existing_customer['id']}}
                )
        
        return {"message": "Field updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating order field: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating field: {str(e)}")

@api_router.delete("/orders/{order_id}/permanent")
async def permanently_delete_order(order_id: str, current_user: User = Depends(get_current_user)):
    """Permanently delete an order"""
    try:
        result = await db.orders.delete_one({"id": order_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        return {"message": "Order permanently deleted"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting order permanently: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting order permanently: {str(e)}")

@api_router.get("/orders/{order_id}/pdf")
async def generate_order_pdf(
    order_id: str, 
    token: Optional[str] = None,
    download: Optional[bool] = False,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))
):
    """Generate a PDF for a specific order"""
    try:
        # Authenticate user - either from token query param or Authorization header
        current_user = None
        if token:
            # Use token from query parameter
            current_user = await get_user_from_token(token)
        elif credentials:
            # Use Authorization header
            current_user = await get_current_user(credentials)
        else:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        # Fetch order from database
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Convert ISO strings back to datetime objects
        if isinstance(order.get('created_at'), str):
            order['created_at'] = datetime.fromisoformat(order['created_at'])
        if isinstance(order.get('date_received'), str):
            order['date_received'] = datetime.fromisoformat(order['date_received'])
        
        # Create PDF in memory
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=15*mm, leftMargin=15*mm, 
                               topMargin=15*mm, bottomMargin=15*mm)
        
        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#0c4a6e'),
            spaceAfter=12,
            alignment=1,  # Center
        )
        section_style = ParagraphStyle(
            'SectionHeading',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#475569'),
            spaceAfter=6,
            spaceBefore=8,
        )
        cell_style = ParagraphStyle(
            'CellText',
            parent=styles['Normal'],
            fontSize=9,
            leading=11,
        )
        label_style = ParagraphStyle(
            'LabelText',
            parent=styles['Normal'],
            fontSize=9,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#475569'),
            leading=11,
        )
        
        # Build PDF content
        content = []
        
        # Title
        content.append(Paragraph("Auftragsdetails", title_style))
        content.append(Spacer(1, 3*mm))
        
        # Get internal notes early for use in order info table
        internal_notes = order.get('internal_notes', '')
        
        # Order information table - more compact with word wrap
        # Add internal notes field (simple text style)
        notes_text = str(internal_notes) if internal_notes else ''
        notes_style = ParagraphStyle(
            'NotesStyle',
            parent=cell_style,
            fontSize=7,
            textColor=colors.HexColor('#64748b'),
            leading=9,
        )
        
        order_data = [
            [Paragraph('Interne Ref.:', label_style), Paragraph(str(order.get('internal_reference', 'N/A')), cell_style), 
             Paragraph('Empfangsdatum:', label_style), Paragraph(order.get('date_received', datetime.now()).strftime('%d.%m.%Y'), cell_style)],
            [Paragraph('Externe Auftrags-Nr.:', label_style), Paragraph(str(order.get('order_number', 'N/A') or 'N/A'), cell_style),
             Paragraph('Kostendach:', label_style), Paragraph(str(order.get('total_amount', 'N/A') or 'N/A'), cell_style)],
            [Paragraph('Auftraggeber:', label_style), Paragraph(str(order.get('client', 'N/A') or 'N/A'), cell_style),
             Paragraph('Ort:', label_style), Paragraph(str(order.get('location', 'N/A') or 'N/A'), cell_style)],
            [Paragraph('Liegenschaft:', label_style), Paragraph(str(order.get('property_name', 'N/A') or 'N/A'), cell_style),
             Paragraph('Objekt:', label_style), Paragraph(str(order.get('object_info', 'N/A') or 'N/A'), cell_style)],
            [Paragraph('Kontakt:', label_style), Paragraph(str(order.get('contact_person', 'N/A') or 'N/A'), cell_style),
             Paragraph('Interne Notizen:', label_style), Paragraph(notes_text, notes_style)],
        ]
        
        # Equal column widths for perfect vertical alignment: 45mm for each column
        order_table = Table(order_data, colWidths=[45*mm, 45*mm, 45*mm, 45*mm])
        order_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#475569')),
            ('TEXTCOLOR', (2, 0), (2, -1), colors.HexColor('#475569')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f8fafc')),
            ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#f8fafc')),
        ]))
        
        content.append(order_table)
        content.append(Spacer(1, 2*mm))
        
        # Job description - wider column for better wrapping
        job_desc_data = [
            [Paragraph('Auftragsbeschreibung:', label_style), Paragraph(str(order.get('job_description', 'N/A') or 'N/A'), cell_style)],
            [Paragraph('Rechnungsadresse:', label_style), Paragraph(str(order.get('billing_address', 'N/A') or 'N/A'), cell_style)],
            [Paragraph('Bemerkungen:', label_style), Paragraph(str(order.get('remarks', 'N/A') or 'N/A'), cell_style)],
        ]
        
        job_table = Table(job_desc_data, colWidths=[35*mm, 145*mm])  # Back to 145mm
        job_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#475569')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f8fafc')),
        ]))
        
        content.append(job_table)
        content.append(Spacer(1, 6*mm))
        
        # Rapportierung section
        content.append(Paragraph("Rapportierung", section_style))
        content.append(Spacer(1, 2*mm))
        
        # Get reports and materials from order
        reports = order.get('reports', [])
        materials_list = order.get('materials', [])
        order_status = order.get('status', 'offen')
        
        # Determine totals visibility based on status
        is_active_status = order_status in ['offen', 'terminiert', 'in_bearbeitung']
        show_material_totals = not is_active_status  # Material totals only for non-active
        show_hours_totals = True  # Hours totals always shown
        
        # REPORTS TABLE - Integrated with Stundenaufwand and Stundenansatz
        if reports:
            # Header with 4 columns: Datum/Uhrzeit, Ausgeführte Arbeiten, Stundenaufwand, Stundenansatz
            work_header = [['Datum / Uhrzeit', 'Ausgeführte Arbeiten', 'Std.', 'CHF/Std.']]
            work_rows = []
            
            total_hours = 0
            total_cost = 0
            
            # ONE ROW PER REPORT - No empty rows
            for report in reports:
                date_str = report.get('date', '')
                time_str = report.get('time', '')
                work_performed = report.get('work_performed', '')
                hours_spent = report.get('hours_spent', 0)
                hourly_rate = report.get('hourly_rate', 115.00)
                
                # Format date from YYYY-MM-DD to DD.MM.YYYY
                if date_str:
                    try:
                        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                        formatted_date = date_obj.strftime('%d.%m.%Y')
                    except:
                        formatted_date = date_str
                else:
                    formatted_date = ''
                
                # Format time
                formatted_time = f"{time_str} Uhr" if time_str else ""
                
                # Build datetime string with comma
                datetime_str = formatted_date
                if formatted_time:
                    datetime_str += f", {formatted_time}"  # Comma instead of newline
                
                # Work text
                work_text = work_performed if work_performed else ""
                
                # Hours and rate
                hours_str = str(hours_spent) if hours_spent else ''
                rate_str = f"{hourly_rate:.2f}" if hourly_rate else ''
                
                # Calculate totals
                if hours_spent and hourly_rate:
                    total_hours += float(hours_spent)
                    total_cost += float(hours_spent) * float(hourly_rate)
                
                work_rows.append([
                    Paragraph(datetime_str, cell_style),
                    Paragraph(work_text, cell_style),
                    hours_str,
                    rate_str
                ])
            
            # Add totals as rows at the bottom of the table
            if show_hours_totals and total_hours > 0:
                # Bold style for totals
                totals_style = ParagraphStyle(
                    'TotalsStyle',
                    parent=cell_style,
                    fontName='Helvetica-Bold',
                    fontSize=9,
                    textColor=colors.HexColor('#0c4a6e'),
                )
                
                # For active status: only hours row
                # For billing status: hours + cost rows
                if is_active_status:
                    work_rows.append([
                        Paragraph('Gesamter Stundenaufwand:', totals_style),
                        '',
                        Paragraph(f'{total_hours:.2f}', totals_style),
                        ''
                    ])
                else:
                    work_rows.append([
                        Paragraph('Gesamter Stundenaufwand:', totals_style),
                        '',
                        Paragraph(f'{total_hours:.2f}', totals_style),
                        ''
                    ])
                    work_rows.append([
                        Paragraph('Gesamtbetrag Ausführungen:', totals_style),
                        '',
                        '',
                        Paragraph(format_chf(total_cost), totals_style)
                    ])
            
            # Calculate number of data rows (excluding totals rows)
            num_data_rows = len(reports)
            total_rows = len(work_rows) + 1  # +1 for header
            num_totals_rows = total_rows - num_data_rows - 1
            
            # Create table with proper column widths - Total width = 180mm
            work_table = Table(work_header + work_rows, colWidths=[35*mm, 100*mm, 20*mm, 25*mm])
            
            # Build style commands dynamically
            style_commands = [
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 1), (-1, num_data_rows), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#475569')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ALIGN', (0, 0), (1, -1), 'LEFT'),
                ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),  # Right-align numbers
                ('LEFTPADDING', (0, 0), (-1, -1), 3),
                ('RIGHTPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ]
            
            # Add special styling for totals rows (background color)
            if num_totals_rows > 0:
                totals_start_row = num_data_rows + 1  # +1 for header
                style_commands.append(('BACKGROUND', (0, totals_start_row), (-1, -1), colors.HexColor('#f0f9ff')))
            
            work_table.setStyle(TableStyle(style_commands))
            
            content.append(work_table)
            
            content.append(Spacer(1, 3*mm))
        
        # MATERIAL TABLE - Same width as reports table (180mm total)
        material_header = [['Art.Nr.', 'Material', 'Mge.', 'Einh.', 'Preis/Stk', 'Total']]
        material_rows = []
        material_grand_total = 0
        
        if materials_list:
            # Sort materials: Fix-Material (BF99999) always at the bottom
            sorted_materials = sorted(materials_list, key=lambda m: (m.get('article_number') == 'BF99999', m.get('created_at', '')))
            
            # ONE ROW PER MATERIAL - No empty rows
            for material in sorted_materials:
                art_num = str(material.get('article_number', '')) if material.get('article_number') else ''
                mat_name = str(material.get('material', ''))
                mat_qty = material.get('quantity', 0)
                mat_qty_str = str(mat_qty) if mat_qty else ''
                mat_unit = str(material.get('unit', ''))
                mat_price = material.get('price')
                
                mat_price_str = ''
                mat_total_str = ''
                
                if mat_price is not None:
                    try:
                        # Format with thousands separator
                        mat_price_str = format_chf(float(mat_price)).replace('CHF ', '')
                    except:
                        pass
                
                # Calculate total
                if mat_qty and mat_price:
                    try:
                        total = float(mat_qty) * float(mat_price)
                        # Format with thousands separator
                        mat_total_str = format_chf(total).replace('CHF ', '')
                        material_grand_total += total
                    except:
                        pass
                
                # Use Paragraph for word wrapping in material name
                mat_name_para = Paragraph(mat_name, cell_style)
                
                material_rows.append([
                    art_num,
                    mat_name_para,
                    mat_qty_str,
                    mat_unit,
                    mat_price_str,
                    mat_total_str
                ])
            
            # Add grand total as last row in table (only for non-active status)
            if show_material_totals and material_grand_total > 0:
                # Bold style for totals
                mat_totals_style = ParagraphStyle(
                    'MaterialTotalsStyle',
                    parent=cell_style,
                    fontName='Helvetica-Bold',
                    fontSize=9,
                    textColor=colors.HexColor('#0c4a6e'),
                )
                
                material_rows.append([
                    '',
                    Paragraph('Gesamttotal Material:', mat_totals_style),
                    '',
                    '',
                    '',
                    Paragraph(format_chf(material_grand_total), mat_totals_style)
                ])
        
        # Calculate number of data rows (excluding totals row)
        num_material_data_rows = len(sorted_materials) if materials_list else 0
        total_material_rows = len(material_rows) + 1  # +1 for header
        has_material_total_row = show_material_totals and material_grand_total > 0
        
        # Create material table - Same total width as work_table (180mm)
        # Distribute: 25mm + 85mm + 18mm + 20mm + 16mm + 16mm = 180mm
        material_table = Table(material_header + material_rows, colWidths=[25*mm, 85*mm, 18*mm, 20*mm, 16*mm, 16*mm])
        
        # Build style commands dynamically
        mat_style_commands = [
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, num_material_data_rows), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#475569')),
            ('ALIGN', (0, 0), (1, -1), 'LEFT'),
            ('ALIGN', (2, 1), (2, -1), 'CENTER'),  # Center quantity
            ('ALIGN', (3, 1), (3, -1), 'CENTER'),  # Center unit
            ('ALIGN', (4, 1), (-1, -1), 'RIGHT'),  # Right-align price and total
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ]
        
        # Add special styling for totals row (background color)
        if has_material_total_row:
            mat_totals_row = num_material_data_rows + 1  # +1 for header
            mat_style_commands.append(('BACKGROUND', (0, mat_totals_row), (-1, mat_totals_row), colors.HexColor('#f0f9ff')))
        
        material_table.setStyle(TableStyle(mat_style_commands))
        
        content.append(material_table)
        
        content.append(Spacer(1, 5*mm))
        
        # Footer
        footer_text = f"Erstellt am: {datetime.now(timezone.utc).strftime('%d.%m.%Y %H:%M')} | Quelldatei: {order.get('filename', 'N/A')}"
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=7,
            textColor=colors.grey,
        )
        content.append(Paragraph(footer_text, footer_style))
        
        # Build PDF
        doc.build(content)
        buffer.seek(0)
        
        # Create filename: InterneRef_ErstellungsdatumZeit_Auftraggeber.pdf
        internal_ref = order.get('internal_reference', order_id)
        client = order.get('client', 'Unbekannt')
        # Clean client name (remove special characters for filename)
        client_clean = ''.join(c for c in client if c.isalnum() or c in (' ', '-', '_')).replace(' ', '_')
        # Get current datetime
        now = datetime.now(timezone.utc)
        datetime_str = now.strftime('%Y%m%d%H%M')
        
        filename = f"{internal_ref}_{datetime_str}_{client_clean}.pdf"
        
        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error generating PDF: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating PDF: {str(e)}")

@api_router.post("/orders/{order_id}/reports")
async def add_report(order_id: str, report: OrderReport, current_user: User = Depends(get_current_user)):
    """Add a report to an order"""
    try:
        report_dict = report.model_dump()
        report_dict['created_at'] = report_dict['created_at'].isoformat()
        
        # Update order with new report
        result = await db.orders.update_one(
            {"id": order_id},
            {"$push": {"reports": report_dict}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Check if status should be updated automatically
        await update_order_status(order_id)
        
        return {"message": "Report added successfully", "report_id": report.id}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error adding report: {e}")
        raise HTTPException(status_code=500, detail=f"Error adding report: {str(e)}")

@api_router.put("/orders/{order_id}/reports/{report_id}")
async def update_report(order_id: str, report_id: str, report: OrderReport, current_user: User = Depends(get_current_user)):
    """Update a specific report"""
    try:
        report_dict = report.model_dump()
        report_dict['created_at'] = report_dict['created_at'].isoformat()
        
        result = await db.orders.update_one(
            {"id": order_id, "reports.id": report_id},
            {"$set": {"reports.$": report_dict}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order or report not found")
        
        # Check if status should be updated automatically
        await update_order_status(order_id)
        
        return {"message": "Report updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating report: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating report: {str(e)}")

@api_router.delete("/orders/{order_id}/reports/{report_id}")
async def delete_report(order_id: str, report_id: str, current_user: User = Depends(get_current_user)):
    """Delete a specific report"""
    try:
        result = await db.orders.update_one(
            {"id": order_id},
            {"$pull": {"reports": {"id": report_id}}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        return {"message": "Report deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting report: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting report: {str(e)}")

@api_router.post("/orders/{order_id}/materials")
async def add_material(order_id: str, material: OrderMaterial, current_user: User = Depends(get_current_user)):
    """Add material to an order"""
    try:
        material_dict = material.model_dump()
        
        result = await db.orders.update_one(
            {"id": order_id},
            {"$push": {"materials": material_dict}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        return {"message": "Material added successfully", "material_id": material.id}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error adding material: {e}")
        raise HTTPException(status_code=500, detail=f"Error adding material: {str(e)}")

@api_router.put("/orders/{order_id}/materials/{material_id}")
async def update_material(order_id: str, material_id: str, material: OrderMaterial, current_user: User = Depends(get_current_user)):
    """Update a specific material"""
    try:
        material_dict = material.model_dump()
        
        result = await db.orders.update_one(
            {"id": order_id, "materials.id": material_id},
            {"$set": {"materials.$": material_dict}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order or material not found")
        
        return {"message": "Material updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating material: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating material: {str(e)}")

@api_router.delete("/orders/{order_id}/materials/{material_id}")
async def delete_material(order_id: str, material_id: str, current_user: User = Depends(get_current_user)):
    """Delete a specific material"""
    try:
        result = await db.orders.update_one(
            {"id": order_id},
            {"$pull": {"materials": {"id": material_id}}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        await update_order_status(order_id)
        return {"message": "Material deleted successfully"}
    except Exception as e:
        logging.error(f"Error deleting material: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting material: {str(e)}")

@api_router.post("/orders/{order_id}/materials/extract")
async def extract_materials_from_file(
    order_id: str, 
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Extract materials from uploaded image, PDF, Outlook email or HTML using LLM"""
    try:
        logging.info(f"Extracting materials from file: {file.filename}, content_type: {file.content_type}")
        
        # Read file content
        file_content = await file.read()
        logging.info(f"File size: {len(file_content)} bytes")
        
        # Handle Outlook email files (.eml, .msg)
        if file.filename.lower().endswith('.eml'):
            logging.info("Processing EML file")
            # Parse EML file
            import email
            from email import policy
            msg = email.message_from_bytes(file_content, policy=policy.default)
            
            # Try to extract from email body first
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body += part.get_payload(decode=True).decode('utf-8', errors='ignore')
            else:
                body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
            
            # Check if email has attachments (images/PDFs)
            attachments_to_process = []
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    if content_type in ['image/jpeg', 'image/png', 'image/jpg', 'application/pdf']:
                        attachment_data = part.get_payload(decode=True)
                        attachments_to_process.append({
                            'data': attachment_data,
                            'type': content_type
                        })
            
            # Process first attachment if available, otherwise use body
            if attachments_to_process:
                import base64
                base64_content = base64.b64encode(attachments_to_process[0]['data']).decode('utf-8')
                media_type = attachments_to_process[0]['type']
            else:
                # Use email body text directly
                import base64
                base64_content = base64.b64encode(body.encode('utf-8')).decode('utf-8')
                media_type = 'text/plain'
                logging.info("Using EML body text")
                
        elif file.filename.lower().endswith('.msg'):
            logging.info("Processing MSG file")
            # For .msg files, we need extract-msg library
            # Convert to text/extract attachments
            try:
                import extract_msg
                import io
                
                # Create BytesIO object from file content
                msg_file = io.BytesIO(file_content)
                msg = extract_msg.Message(msg_file)
                
                try:
                    body = msg.body or ""
                    
                    # Check for attachments
                    attachments_to_process = []
                    for attachment in msg.attachments:
                        if hasattr(attachment, 'data'):
                            # Determine type from filename
                            att_name = attachment.longFilename or attachment.shortFilename or ''
                            if att_name.lower().endswith(('.jpg', '.jpeg', '.png')):
                                attachments_to_process.append({
                                    'data': attachment.data,
                                    'type': 'image/jpeg'
                                })
                            elif att_name.lower().endswith('.pdf'):
                                attachments_to_process.append({
                                    'data': attachment.data,
                                    'type': 'application/pdf'
                                })
                    
                    # Process first attachment if available
                    if attachments_to_process:
                        import base64
                        base64_content = base64.b64encode(attachments_to_process[0]['data']).decode('utf-8')
                        media_type = attachments_to_process[0]['type']
                        logging.info(f"Using MSG attachment: {att_name}, type: {media_type}")
                    else:
                        import base64
                        base64_content = base64.b64encode(body.encode('utf-8')).decode('utf-8')
                        media_type = 'text/plain'
                        logging.info("Using MSG body text")
                finally:
                    # Always close the MSG file to avoid OLE file issues
                    msg.close()
                    
            except Exception as e:
                logging.error(f"Error parsing .msg file: {e}")
                # Fallback: try to extract text content
                import base64
                base64_content = base64.b64encode(file_content).decode('utf-8')
                media_type = 'text/plain'
                
        elif file.filename.lower().endswith(('.html', '.htm')):
            logging.info("Processing HTML file")
            try:
                from bs4 import BeautifulSoup
                html_content = file_content.decode('utf-8', errors='ignore')
                soup = BeautifulSoup(html_content, 'html.parser')
                
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                
                # Get text
                text = soup.get_text()
                # Clean up whitespace
                lines = (line.strip() for line in text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                text = '\n'.join(chunk for chunk in chunks if chunk)
                
                import base64
                base64_content = base64.b64encode(text.encode('utf-8')).decode('utf-8')
                media_type = 'text/plain'
                logging.info(f"Extracted {len(text)} characters from HTML")
            except Exception as e:
                logging.error(f"Error parsing HTML file: {e}")
                import base64
                base64_content = base64.b64encode(file_content).decode('utf-8')
                media_type = 'text/plain'
        
        elif file.filename.lower().endswith(('.xlsx', '.xls')):
            logging.info("Processing Excel file")
            try:
                import pandas as pd
                import io
                
                # Read Excel file
                if file.filename.lower().endswith('.xlsx'):
                    df = pd.read_excel(io.BytesIO(file_content), engine='openpyxl')
                else:
                    df = pd.read_excel(io.BytesIO(file_content), engine='xlrd')
                
                # Convert DataFrame to text
                text = df.to_string(index=False)
                
                import base64
                base64_content = base64.b64encode(text.encode('utf-8')).decode('utf-8')
                media_type = 'text/plain'
                logging.info(f"Extracted {len(text)} characters from Excel with {len(df)} rows")
            except Exception as e:
                logging.error(f"Error parsing Excel file: {e}")
                import base64
                base64_content = base64.b64encode(file_content).decode('utf-8')
                media_type = 'text/plain'
        else:
            logging.info(f"Processing regular file: {file.filename}")
            # Regular image/PDF file
            import base64
            base64_content = base64.b64encode(file_content).decode('utf-8')
            
            # Determine media type
            media_type = file.content_type or 'image/jpeg'
            if file.filename.lower().endswith('.pdf'):
                media_type = 'application/pdf'
            elif file.filename.lower().endswith('.png'):
                media_type = 'image/png'
            elif file.filename.lower().endswith(('.jpg', '.jpeg')):
                media_type = 'image/jpeg'
            elif file.filename.lower().endswith('.heic'):
                media_type = 'image/heic'
        
        # Get LLM client using emergentintegrations
        api_key = os.environ.get('EMERGENT_LLM_KEY')
        if not api_key:
            raise HTTPException(status_code=500, detail="API key not configured")
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"material-extraction-{uuid.uuid4()}",
            system_message="You are an assistant that extracts material lists from documents. Extract material name, quantity, unit, and price (in CHF) when available. Return data in JSON format."
        ).with_model("gemini", "gemini-2.0-flash")
        
        # Prepare prompt for material and supplier extraction
        prompt = """Bitte extrahiere folgende Informationen aus dieser Materialliste oder Dokument:

1. **Lieferant**: Name des Lieferanten (falls im Dokument ersichtlich, z.B. in Kopf- oder Fusszeile, Logo, Adresse)
2. **Lieferanten-ID**: Die zweistellige Lieferanten-ID (z.B. "02", "15") aus den Artikelnummern (Format "XX - XXXXXX")
3. **Materialien**: Alle aufgelisteten Materialien mit Details

Für jedes Material, extrahiere:
- Material-Name oder Artikelbezeichnung
- Artikelnummer: Extrahiere die VOLLSTÄNDIGE Artikelnummer genau wie sie im Dokument steht (z.B. "02 - 325692" oder "15-123456" oder "ART123"). Falls keine Artikelnummer vorhanden ist, setze null.
- Menge (nur Zahlen)
- Einheit (z.B. Stück, kg, m, Liter, etc.)
- Preis pro Artikel in CHF (nur wenn vorhanden, sonst null)

Gib die Daten als JSON zurück:
{
  "supplier_name": "Lieferantenname oder null",
  "supplier_id_from_articles": "02 oder null",
  "materials": [
    {
      "material": "Artikelname",
      "article_number": "02 - 325692",
      "quantity": 5.0,
      "unit": "Stück",
      "price": 25.50
    }
  ]
}

WICHTIG: 
- Gib NUR das JSON zurück, keine zusätzlichen Erklärungen
- Artikelnummer: Übernimm die EXAKTE Schreibweise aus dem Dokument, einschließlich Bindestriche, Leerzeichen und alle Zeichen
- Wenn keine Artikelnummer vorhanden ist, setze "article_number": null
- Wenn kein Preis angegeben ist, setze "price": null
- Menge als Dezimalzahl (z.B. 2.5)
- Preise mit genau 2 Dezimalstellen"""

        # Call LLM - different approach for text vs. image
        logging.info(f"Calling LLM with media_type: {media_type}")
        
        if media_type == 'text/plain':
            # For text content, decode base64 back to text
            import base64
            text_content = base64.b64decode(base64_content).decode('utf-8', errors='ignore')
            logging.info(f"Text content length: {len(text_content)} characters")
            
            # Use text-only message
            user_message = UserMessage(text=f"{prompt}\n\nText-Inhalt:\n{text_content}")
            response = await chat.send_message(user_message)
            response_text = response.strip()
        else:
            # For images/PDFs, use vision capability with file
            logging.info(f"Using vision mode for {media_type}")
            
            # Save to temp file
            import tempfile
            file_extension = {
                'application/pdf': '.pdf',
                'image/jpeg': '.jpg',
                'image/png': '.png',
                'image/heic': '.heic'
            }.get(media_type, '.jpg')
            
            import base64
            file_bytes = base64.b64decode(base64_content)
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
                temp_file.write(file_bytes)
                temp_path = temp_file.name
            
            try:
                file_obj = FileContentWithMimeType(
                    file_path=temp_path,
                    mime_type=media_type
                )
                
                user_message = UserMessage(
                    text=prompt,
                    file_contents=[file_obj]
                )
                
                response = await chat.send_message(user_message)
                response_text = response.strip()
            finally:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
        
        
        logging.info(f"LLM response length: {len(response_text)} characters")
        logging.info(f"LLM response preview: {response_text[:200]}...")
        
        # Clean up response (remove markdown code blocks if present)
        if response_text.startswith('```'):
            response_text = response_text.split('\n', 1)[1]
            response_text = response_text.rsplit('\n```', 1)[0]
            logging.info("Removed markdown code blocks")
        
        # Parse JSON
        import json
        try:
            extraction_data = json.loads(response_text)
            logging.info(f"Successfully extracted data from document")
            
            # Extract supplier and materials
            supplier_name = extraction_data.get('supplier_name')
            supplier_id_from_articles = extraction_data.get('supplier_id_from_articles')
            materials_data = extraction_data.get('materials', [])
            
            logging.info(f"Extracted {len(materials_data)} materials, supplier: {supplier_name}")
            
            # Intelligent Learning System: Save/update supplier with duplicate detection
            supplier_id = None
            if supplier_name and supplier_name.lower() != 'null':
                # Get existing suppliers for similarity check
                existing_suppliers = await db.suppliers.find(
                    {"tenant_id": current_user.tenant_id}, 
                    {"_id": 0}
                ).to_list(1000)
                
                # Check for similar existing supplier
                similar_supplier = find_existing_supplier(supplier_name, existing_suppliers, threshold=0.8)
                
                if similar_supplier:
                    supplier_id = similar_supplier['id']
                    logging.info(f"Found similar supplier: '{supplier_name}' matched with existing '{similar_supplier['name']}' (ID: {supplier_id})")
                else:
                    # Create new supplier
                    new_supplier = Supplier(
                        name=supplier_name,
                        tenant_id=current_user.tenant_id
                    )
                    supplier_dict = new_supplier.model_dump()
                    supplier_dict['created_at'] = supplier_dict['created_at'].isoformat()
                    supplier_dict['updated_at'] = supplier_dict['updated_at'].isoformat()
                    await db.suppliers.insert_one(supplier_dict)
                    supplier_id = new_supplier.id
                    logging.info(f"Created new supplier: {supplier_name} with ID {supplier_id}")
            
            # Intelligent Learning System: Add materials to pool with duplicate detection and price updates
            for material in materials_data:
                article_number = material.get('article_number')
                price = material.get('price')
                
                if article_number and price is not None:
                    # Check if material exists in pool for this supplier (to avoid duplicates per supplier)
                    existing_materials = await db.material_pool.find(
                        {"tenant_id": current_user.tenant_id},
                        {"_id": 0}
                    ).to_list(5000)
                    
                    existing_material = find_existing_material_by_article(
                        article_number, supplier_name, existing_materials
                    )
                    
                    if existing_material:
                        # Update price if different (newer price from uploaded document is preferred)
                        old_price = existing_material.get('price')
                        if old_price != price:
                            logging.info(f"Updating price for {article_number} from {supplier_name}: {old_price} CHF -> {price} CHF")
                            await db.material_pool.update_one(
                                {"id": existing_material['id']},
                                {"$set": {
                                    "price": price,
                                    "last_updated": datetime.now(timezone.utc).isoformat(),
                                    "material_name": material.get('material', ''),
                                    "unit": material.get('unit'),
                                    "supplier_id": supplier_id,
                                    "supplier_name": supplier_name
                                }}
                            )
                        else:
                            logging.info(f"Material {article_number} from {supplier_name} already exists with same price")
                    else:
                        # Update price if different (newer price from uploaded document is always correct)
                        if existing_material.get('price') != price:
                            logging.info(f"Updating price for {article_number}: {existing_material.get('price')} CHF -> {price} CHF")
                            await db.material_pool.update_one(
                                {"article_number": article_number},
                                {"$set": {
                                    "price": price,
                                    "last_updated": datetime.now(timezone.utc).isoformat(),
                                    "material_name": material.get('material', ''),
                                    "unit": material.get('unit'),
                                    "supplier_id": supplier_id,
                                    "supplier_name": supplier_name
                                }}
                            )
                    else:
                        # Add new material to pool
                        new_material = MaterialPoolItem(
                            material_name=material.get('material', ''),
                            article_number=article_number,
                            price=price,
                            unit=material.get('unit'),
                            supplier_id=supplier_id,
                            supplier_name=supplier_name,
                            tenant_id=current_user.tenant_id
                        )
                        material_dict = new_material.model_dump()
                        material_dict['created_at'] = material_dict['created_at'].isoformat()
                        material_dict['last_updated'] = material_dict['last_updated'].isoformat()
                        await db.material_pool.insert_one(material_dict)
                        logging.info(f"Added new material to pool: {article_number} - {material.get('material')}")
            
            # Return extracted data including supplier info for review
            return {
                "supplier_name": supplier_name,
                "supplier_id": supplier_id,
                "materials": materials_data
            }
        except json.JSONDecodeError as e:
            logging.error(f"JSON parsing error: {e}")
            logging.error(f"Response text was: {response_text}")
            raise HTTPException(status_code=500, detail="Fehler beim Parsen der extrahierten Daten")
        
    except Exception as e:
        logging.error(f"Error extracting materials: {e}")
        import traceback
        logging.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Fehler beim Extrahieren der Materialien: {str(e)}")


# ===== Supplier Management Endpoints =====
@api_router.post("/suppliers")
async def create_supplier(supplier: Supplier, current_user: User = Depends(get_current_user)):
    """Create a new supplier"""
    try:
        # Check if supplier already exists
        existing = await db.suppliers.find_one({"name": supplier.name}, {"_id": 0})
        if existing:
            return Supplier(**existing)
        
        supplier_dict = supplier.model_dump()
        supplier_dict['created_at'] = supplier_dict['created_at'].isoformat()
        supplier_dict['updated_at'] = supplier_dict['updated_at'].isoformat()
        
        await db.suppliers.insert_one(supplier_dict)
        return supplier
    except Exception as e:
        logging.error(f"Error creating supplier: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating supplier: {str(e)}")

@api_router.get("/suppliers")
async def get_suppliers(current_user: User = Depends(get_current_user)):
    """Get all suppliers"""
    try:
        suppliers = await db.suppliers.find({}, {"_id": 0}).to_list(1000)
        return suppliers
    except Exception as e:
        logging.error(f"Error fetching suppliers: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching suppliers: {str(e)}")

@api_router.get("/suppliers/search")
async def search_suppliers(q: str, current_user: User = Depends(get_current_user)):
    """Search suppliers by name (autocomplete)"""
    try:
        suppliers = await db.suppliers.find(
            {"name": {"$regex": q, "$options": "i"}},
            {"_id": 0}
        ).limit(10).to_list(10)
        return suppliers
    except Exception as e:
        logging.error(f"Error searching suppliers: {e}")
        raise HTTPException(status_code=500, detail=f"Error searching suppliers: {str(e)}")

# ===== Customer Management Endpoints =====
@api_router.post("/customers")
async def create_customer(customer: Customer, current_user: User = Depends(get_current_user)):
    """Create a new customer"""
    try:
        # Check if customer already exists
        existing = await db.customers.find_one({"name": customer.name}, {"_id": 0})
        if existing:
            return Customer(**existing)
        
        customer_dict = customer.model_dump()
        customer_dict['created_at'] = customer_dict['created_at'].isoformat()
        customer_dict['updated_at'] = customer_dict['updated_at'].isoformat()
        
        await db.customers.insert_one(customer_dict)
        return customer
    except Exception as e:
        logging.error(f"Error creating customer: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating customer: {str(e)}")

@api_router.get("/customers")
async def get_customers(current_user: User = Depends(get_current_user)):
    """Get all customers"""
    try:
        customers = await db.customers.find({}, {"_id": 0}).to_list(1000)
        return customers
    except Exception as e:
        logging.error(f"Error fetching customers: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching customers: {str(e)}")

@api_router.get("/customers/search")
async def search_customers(q: str, current_user: User = Depends(get_current_user)):
    """Search customers by name (autocomplete)"""
    try:
        customers = await db.customers.find(
            {"name": {"$regex": q, "$options": "i"}},
            {"_id": 0}
        ).limit(10).to_list(10)
        return customers
    except Exception as e:
        logging.error(f"Error searching customers: {e}")
        raise HTTPException(status_code=500, detail=f"Error searching customers: {str(e)}")

# ===== Material Pool Management Endpoints =====
@api_router.post("/materials/pool")
async def add_to_material_pool(material: MaterialPoolItem, current_user: User = Depends(get_current_user)):
    """Add or update material in the pool"""
    try:
        # Check if material with same article number exists
        existing = await db.material_pool.find_one(
            {"article_number": material.article_number},
            {"_id": 0}
        )
        
        if existing:
            # Update price if different
            if existing.get('price') != material.price:
                logging.info(f"Updating price for article {material.article_number}: {existing.get('price')} -> {material.price}")
                await db.material_pool.update_one(
                    {"article_number": material.article_number},
                    {"$set": {
                        "price": material.price,
                        "last_updated": datetime.now(timezone.utc).isoformat(),
                        "material_name": material.material_name,
                        "unit": material.unit,
                        "supplier_id": material.supplier_id,
                        "supplier_name": material.supplier_name
                    }}
                )
            return {"message": "Material updated", "id": existing.get('id')}
        
        # Add new material
        material_dict = material.model_dump()
        material_dict['created_at'] = material_dict['created_at'].isoformat()
        material_dict['last_updated'] = material_dict['last_updated'].isoformat()
        
        await db.material_pool.insert_one(material_dict)
        return {"message": "Material added", "id": material.id}
    except Exception as e:
        logging.error(f"Error adding material to pool: {e}")
        raise HTTPException(status_code=500, detail=f"Error adding material to pool: {str(e)}")

@api_router.get("/materials/pool")
async def get_material_pool(current_user: User = Depends(get_current_user)):
    """Get all materials in the pool"""
    try:
        materials = await db.material_pool.find({}, {"_id": 0}).to_list(10000)
        return materials
    except Exception as e:
        logging.error(f"Error fetching material pool: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching material pool: {str(e)}")

@api_router.get("/materials/pool/search")
async def search_material_pool(q: str, current_user: User = Depends(get_current_user)):
    """Search materials in pool by name or article number (autocomplete)"""
    try:
        # Search by material name or article number
        materials = await db.material_pool.find(
            {"$or": [
                {"material_name": {"$regex": q, "$options": "i"}},
                {"article_number": {"$regex": q, "$options": "i"}}
            ]},
            {"_id": 0}
        ).limit(10).to_list(10)
        return materials
    except Exception as e:
        logging.error(f"Error searching material pool: {e}")
        raise HTTPException(status_code=500, detail=f"Error searching material pool: {str(e)}")

@api_router.get("/materials/pool/by-article/{article_number}")
async def get_material_by_article(article_number: str, current_user: User = Depends(get_current_user)):
    """Get material by article number"""
    try:
        material = await db.material_pool.find_one(
            {"article_number": article_number},
            {"_id": 0}
        )
        if not material:
            raise HTTPException(status_code=404, detail="Material not found")
        return material
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error fetching material: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching material: {str(e)}")


@api_router.put("/orders/{order_id}/status")
async def update_status(order_id: str, status: str, current_user: User = Depends(get_current_user)):
    """Update order status"""
    try:
        valid_statuses = ["offen", "terminiert", "in_bearbeitung", "erledigt", "verrechnet"]
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail="Invalid status")
        
        result = await db.orders.update_one(
            {"id": order_id},
            {"$set": {"status": status}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        
        return {"message": "Status updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating status: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating status: {str(e)}")

async def update_order_status(order_id: str):
    """Automatically update order status based on reports (bidirectional)"""
    try:
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            return
        
        current_status = order.get('status', 'offen')
        reports = order.get('reports', [])
        
        # Don't auto-change if already erledigt or verrechnet (can only be changed manually)
        if current_status in ['erledigt', 'verrechnet']:
            return
        
        # Determine the correct status based on report data
        new_status = 'offen'  # Default starting point
        
        # Check report conditions
        has_scheduled = False  # Has date AND time
        has_work_data = False  # Has work_performed or hours_spent
        has_current_or_past = False  # Has date today or in past
        
        from datetime import date
        today = date.today()
        
        for r in reports:
            # Check if report has both date and time
            if r.get('date') and r.get('time'):
                has_scheduled = True
                
                # Check if date is today or past
                try:
                    report_date = datetime.strptime(r['date'], '%Y-%m-%d').date()
                    if report_date <= today:
                        has_current_or_past = True
                except:
                    pass
            
            # Check if report has work data
            if r.get('work_performed') or r.get('hours_spent'):
                has_work_data = True
        
        # Determine status based on conditions (forward and backward)
        if not reports or (not has_scheduled and not has_work_data):
            # No reports or no meaningful data → offen
            new_status = 'offen'
        elif has_scheduled and not has_work_data and not has_current_or_past:
            # Has date+time but no work and future date → terminiert
            new_status = 'terminiert'
        elif has_work_data or has_current_or_past:
            # Has work data OR date is today/past → in_bearbeitung
            new_status = 'in_bearbeitung'
        elif has_scheduled:
            # Fallback: has date+time → terminiert
            new_status = 'terminiert'
        
        # Update status if changed
        if new_status != current_status:
            await db.orders.update_one(
                {"id": order_id},
                {"$set": {"status": new_status}}
            )
    except Exception as e:
        logging.error(f"Error auto-updating status: {e}")

@api_router.get("/orders/{order_id}/original-file")
async def get_original_file(
    order_id: str, 
    token: Optional[str] = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))
):
    """Get the original uploaded file"""
    try:
        # Authenticate user - either from token query param or Authorization header
        current_user = None
        if token:
            # Use token from query parameter
            current_user = await get_user_from_token(token)
        elif credentials:
            # Use Authorization header
            current_user = await get_current_user(credentials)
        else:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        # Fetch order from database
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Get original file data
        if not order.get('original_file_data'):
            raise HTTPException(status_code=404, detail="Original file not found")
        
        original_file_data = base64.b64decode(order['original_file_data'])
        filename = order.get('filename', 'original_file')
        
        # Determine content type
        if filename.lower().endswith('.pdf'):
            media_type = "application/pdf"
        elif filename.lower().endswith('.eml'):
            media_type = "message/rfc822"
        else:
            media_type = "application/octet-stream"
        
        # Return original file
        return StreamingResponse(
            io.BytesIO(original_file_data),
            media_type=media_type,
            headers={"Content-Disposition": f"inline; filename={filename}"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error retrieving original file: {e}")
        raise HTTPException(status_code=500, detail=f"Error retrieving original file: {str(e)}")

@api_router.get("/orders/{order_id}/combined-pdf")
async def generate_combined_pdf(
    order_id: str, 
    token: Optional[str] = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))
):
    """Generate a combined PDF with order form and original document"""
    try:
        # Authenticate user - either from token query param or Authorization header
        current_user = None
        if token:
            # Use token from query parameter
            current_user = await get_user_from_token(token)
        elif credentials:
            # Use Authorization header
            current_user = await get_current_user(credentials)
        else:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        # Fetch order from database
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Convert ISO strings back to datetime objects
        if isinstance(order.get('created_at'), str):
            order['created_at'] = datetime.fromisoformat(order['created_at'])
        if isinstance(order.get('date_received'), str):
            order['date_received'] = datetime.fromisoformat(order['date_received'])
        
        # Get order form PDF (reuse existing generate_order_pdf logic)
        # Generate order form PDF first
        order_form_response = await generate_order_pdf(order_id, current_user)
        order_form_bytes = io.BytesIO()
        async for chunk in order_form_response.body_iterator:
            order_form_bytes.write(chunk)
        order_form_bytes.seek(0)
        
        # Create PDF merger
        merger = PdfMerger()
        
        # Add order form as first page
        merger.append(order_form_bytes)
        
        # Handle original file
        if order.get('original_file_data'):
            original_file_data = base64.b64decode(order['original_file_data'])
            filename = order.get('filename', '').lower()
            
            if filename.endswith('.pdf'):
                # If original was PDF, add it directly
                original_pdf = io.BytesIO(original_file_data)
                merger.append(original_pdf)
            elif filename.endswith('.eml'):
                # If original was EML, convert to text and create PDF
                with tempfile.NamedTemporaryFile(delete=False, suffix='.eml') as temp_eml:
                    temp_eml.write(original_file_data)
                    temp_eml_path = temp_eml.name
                
                try:
                    # Parse EML
                    email_data = parse_eml_file(temp_eml_path)
                    
                    # Create PDF from email
                    email_pdf_buffer = io.BytesIO()
                    doc = SimpleDocTemplate(email_pdf_buffer, pagesize=A4, rightMargin=15*mm, leftMargin=15*mm,
                                          topMargin=15*mm, bottomMargin=15*mm)
                    
                    styles = getSampleStyleSheet()
                    title_style = ParagraphStyle(
                        'EmailTitle',
                        parent=styles['Heading1'],
                        fontSize=14,
                        textColor=colors.HexColor('#0c4a6e'),
                        spaceAfter=10,
                    )
                    label_style = ParagraphStyle(
                        'EmailLabel',
                        parent=styles['Normal'],
                        fontSize=9,
                        fontName='Helvetica-Bold',
                        textColor=colors.HexColor('#475569'),
                    )
                    body_style = ParagraphStyle(
                        'EmailBody',
                        parent=styles['Normal'],
                        fontSize=9,
                        leading=11,
                    )
                    
                    content = []
                    content.append(Paragraph("Ursprüngliche E-Mail", title_style))
                    content.append(Spacer(1, 5*mm))
                    
                    # Email metadata
                    email_info = [
                        [Paragraph('Von:', label_style), Paragraph(str(email_data.get('from', 'N/A')), body_style)],
                        [Paragraph('Betreff:', label_style), Paragraph(str(email_data.get('subject', 'N/A')), body_style)],
                        [Paragraph('Datum:', label_style), Paragraph(str(email_data.get('date', 'N/A')), body_style)],
                    ]
                    
                    email_table = Table(email_info, colWidths=[25*mm, 155*mm])
                    email_table.setStyle(TableStyle([
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 0),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ]))
                    
                    content.append(email_table)
                    content.append(Spacer(1, 5*mm))
                    content.append(Paragraph('E-Mail Inhalt:', label_style))
                    content.append(Spacer(1, 2*mm))
                    
                    # Email body
                    body_text = email_data.get('body', 'Kein Text verfügbar')[:3000]  # Limit text
                    # Clean HTML tags and escape special characters for Paragraph
                    import re
                    from html import escape
                    # Remove HTML tags
                    body_text = re.sub(r'<[^>]+>', '', body_text)
                    # Escape special characters
                    body_text = escape(body_text)
                    # Replace newlines with <br/> for proper formatting
                    body_text = body_text.replace('\n', '<br/>')
                    content.append(Paragraph(body_text, body_style))
                    
                    doc.build(content)
                    email_pdf_buffer.seek(0)
                    
                    # Add email PDF to merger
                    merger.append(email_pdf_buffer)
                    
                    # Add PDF attachments from email
                    if email_data.get('pdf_attachments'):
                        for pdf_filename, pdf_data in email_data['pdf_attachments']:
                            # Create a BytesIO object from the PDF attachment data
                            attachment_pdf = io.BytesIO(pdf_data)
                            try:
                                # Add attachment to merger
                                merger.append(attachment_pdf)
                            except Exception as e:
                                logging.warning(f"Could not add PDF attachment {pdf_filename}: {e}")
                    
                finally:
                    if os.path.exists(temp_eml_path):
                        os.unlink(temp_eml_path)
        
        # Write merged PDF to buffer
        output_buffer = io.BytesIO()
        merger.write(output_buffer)
        merger.close()
        output_buffer.seek(0)
        
        # Create filename: InterneRef_ErstellungsdatumZeit_Auftraggeber_Komplett.pdf
        internal_ref = order.get('internal_reference', order_id)
        client = order.get('client', 'Unbekannt')
        # Clean client name (remove special characters for filename)
        client_clean = ''.join(c for c in client if c.isalnum() or c in (' ', '-', '_')).replace(' ', '_')
        # Get current datetime
        now = datetime.now(timezone.utc)
        datetime_str = now.strftime('%Y%m%d%H%M')
        
        filename = f"{internal_ref}_{datetime_str}_{client_clean}_Komplett.pdf"
        
        return StreamingResponse(
            output_buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error generating combined PDF: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating combined PDF: {str(e)}")

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)



# ===== Tenant Management Endpoints (Owner Only) =====
@api_router.post("/tenants", response_model=Tenant)
async def create_tenant(tenant_data: dict, current_user: User = Depends(get_current_user)):
    """Create a new tenant/company (Owner only)"""
    if not current_user.is_owner:
        raise HTTPException(status_code=403, detail="Only platform owner can create tenants")
    
    try:
        tenant = Tenant(
            name=tenant_data.get('name'),
            created_by=current_user.id
        )
        
        tenant_dict = tenant.model_dump()
        tenant_dict['created_at'] = tenant_dict['created_at'].isoformat()
        if tenant_dict.get('subscription_expires'):
            tenant_dict['subscription_expires'] = tenant_dict['subscription_expires'].isoformat()
        
        await db.tenants.insert_one(tenant_dict)
        return tenant
    except Exception as e:
        logging.error(f"Error creating tenant: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating tenant: {str(e)}")

@api_router.get("/tenants")
async def get_tenants(current_user: User = Depends(get_current_user)):
    """Get all tenants (Owner only)"""
    if not current_user.is_owner:
        raise HTTPException(status_code=403, detail="Only platform owner can view all tenants")
    
    try:
        tenants = await db.tenants.find({}, {"_id": 0}).to_list(1000)
        return tenants
    except Exception as e:
        logging.error(f"Error fetching tenants: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching tenants: {str(e)}")

@api_router.get("/tenants/{tenant_id}")
async def get_tenant(tenant_id: str, current_user: User = Depends(get_current_user)):
    """Get tenant details"""
    if not current_user.is_owner and current_user.tenant_id != tenant_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0})
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        return tenant
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error fetching tenant: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching tenant: {str(e)}")

@api_router.patch("/tenants/{tenant_id}")
async def update_tenant(tenant_id: str, updates: dict, current_user: User = Depends(get_current_user)):
    """Update tenant (Owner only)"""
    if not current_user.is_owner:
        raise HTTPException(status_code=403, detail="Only platform owner can update tenants")
    
    try:
        result = await db.tenants.update_one(
            {"id": tenant_id},
            {"$set": updates}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Tenant not found")
        
        return {"message": "Tenant updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating tenant: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating tenant: {str(e)}")

# ===== User Management Endpoints =====
@api_router.post("/users", response_model=User)
async def create_user(user_data: dict, current_user: User = Depends(get_current_user)):
    """Create a new user (Admin or Owner only)"""
    if not check_permission(current_user, "manage_users"):
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        # Check if username exists
        existing = await db.users.find_one({"username": user_data.get('username')}, {"_id": 0})
        if existing:
            raise HTTPException(status_code=400, detail="Username already exists")
        
        # Set tenant_id for non-owner users
        tenant_id = None
        if not user_data.get('is_owner', False):
            if current_user.is_owner:
                # Owner creating user - must specify tenant
                tenant_id = user_data.get('tenant_id')
                if not tenant_id:
                    raise HTTPException(status_code=400, detail="Tenant ID required for non-owner users")
            else:
                # Admin creating user - use own tenant
                tenant_id = current_user.tenant_id
        
        new_user = User(
            username=user_data.get('username'),
            hashed_password=get_password_hash(user_data.get('password')),
            tenant_id=tenant_id,
            role=user_data.get('role', 'handwerker'),
            is_owner=user_data.get('is_owner', False),
            full_name=user_data.get('full_name'),
            email=user_data.get('email'),
            created_by=current_user.id
        )
        
        user_dict = new_user.model_dump()
        user_dict['created_at'] = user_dict['created_at'].isoformat()
        
        await db.users.insert_one(user_dict)
        
        # Don't return hashed_password
        user_dict.pop('hashed_password')
        return User(**user_dict, hashed_password="***")
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error creating user: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating user: {str(e)}")

@api_router.get("/users")
async def get_users(current_user: User = Depends(get_current_user)):
    """Get all users (filtered by tenant for non-owner)"""
    if not check_permission(current_user, "manage_users"):
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        query = {}
        if not current_user.is_owner:
            # Non-owner can only see users in their tenant
            query["tenant_id"] = current_user.tenant_id
        
        users = await db.users.find(query, {"_id": 0, "hashed_password": 0}).to_list(1000)
        return users
    except Exception as e:
        logging.error(f"Error fetching users: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching users: {str(e)}")

@api_router.get("/users/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user info with permissions"""
    user_dict = current_user.model_dump()
    user_dict.pop('hashed_password', None)
    user_dict['permissions'] = get_user_permissions(current_user)
    return user_dict

@api_router.patch("/users/{user_id}")
async def update_user(user_id: str, updates: dict, current_user: User = Depends(get_current_user)):
    """Update user (Admin or Owner only)"""
    if not check_permission(current_user, "manage_users"):
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        # Get user to update
        user_to_update = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not user_to_update:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Non-owner can only update users in their tenant
        if not current_user.is_owner and user_to_update.get('tenant_id') != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Can only update users in your tenant")
        
        # Hash password if provided
        if 'password' in updates:
            updates['hashed_password'] = get_password_hash(updates.pop('password'))
        
        result = await db.users.update_one(
            {"id": user_id},
            {"$set": updates}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="User not found")
        
        return {"message": "User updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating user: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating user: {str(e)}")

@api_router.delete("/users/{user_id}")
async def delete_user(user_id: str, current_user: User = Depends(get_current_user)):
    """Delete/deactivate user (Admin or Owner only)"""
    if not check_permission(current_user, "manage_users"):
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        # Get user to delete
        user_to_delete = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not user_to_delete:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Non-owner can only delete users in their tenant
        if not current_user.is_owner and user_to_delete.get('tenant_id') != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Can only delete users in your tenant")
        
        # Can't delete yourself
        if user_id == current_user.id:
            raise HTTPException(status_code=400, detail="Cannot delete yourself")
        
        # Deactivate instead of delete
        result = await db.users.update_one(
            {"id": user_id},
            {"$set": {"is_active": False}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="User not found")
        
        return {"message": "User deactivated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting user: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting user: {str(e)}")

# ===== Comments API (Internal Notes Chat-Log) =====
@api_router.post("/orders/{order_id}/comments")
async def add_comment(order_id: str, comment_data: dict, current_user: User = Depends(get_current_user_with_tenant)):
    """Add a comment to order internal notes"""
    try:
        # Verify order belongs to user's tenant
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        if not current_user.is_owner and order.get('tenant_id') != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        comment = Comment(
            order_id=order_id,
            tenant_id=current_user.tenant_id or order.get('tenant_id'),
            user_id=current_user.id,
            username=current_user.full_name or current_user.username,
            text=comment_data.get('text', '')
        )
        
        comment_dict = comment.model_dump()
        comment_dict['created_at'] = comment_dict['created_at'].isoformat()
        
        await db.comments.insert_one(comment_dict)
        return comment
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error adding comment: {e}")
        raise HTTPException(status_code=500, detail=f"Error adding comment: {str(e)}")

@api_router.get("/orders/{order_id}/comments")
async def get_comments(order_id: str, current_user: User = Depends(get_current_user_with_tenant)):
    """Get all comments for an order"""
    try:
        # Verify order belongs to user's tenant
        order = await db.orders.find_one({"id": order_id}, {"_id": 0})
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        if not current_user.is_owner and order.get('tenant_id') != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        comments = await db.comments.find(
            {"order_id": order_id, "is_deleted": False},
            {"_id": 0}
        ).sort("created_at", 1).to_list(1000)
        
        return comments
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error fetching comments: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching comments: {str(e)}")

@api_router.delete("/orders/{order_id}/comments/{comment_id}")
async def delete_comment(order_id: str, comment_id: str, current_user: User = Depends(get_current_user_with_tenant)):
    """Delete a comment (soft delete)"""
    try:
        comment = await db.comments.find_one({"id": comment_id}, {"_id": 0})
        if not comment:
            raise HTTPException(status_code=404, detail="Comment not found")
        
        # Only comment owner or admin can delete
        if comment.get('user_id') != current_user.id and not check_permission(current_user, "manage_users"):
            raise HTTPException(status_code=403, detail="Can only delete your own comments")
        
        result = await db.comments.update_one(
            {"id": comment_id},
            {"$set": {"is_deleted": True}}
        )
        
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Comment not found")
        
        return {"message": "Comment deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting comment: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting comment: {str(e)}")


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================
# OWNER-ONLY Helper Function
# ============================================

async def get_current_owner(current_user: User = Depends(get_current_user)):
    """Verify that the current user is the platform owner"""
    if not current_user.is_owner:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Owner privileges required."
        )
    return current_user


# ============================================
# AUDIT LOG Helper Function
# ============================================

async def create_audit_log(
    user: User,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None
):
    """Create an audit log entry"""
    try:
        audit_log = AuditLog(
            tenant_id=user.tenant_id,
            user_id=user.id,
            username=user.username,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details
        )
        
        log_dict = audit_log.model_dump()
        log_dict['created_at'] = log_dict['created_at'].isoformat()
        
        await db.audit_logs.insert_one(log_dict)
    except Exception as e:
        logging.error(f"Error creating audit log: {e}")

# ============================================
# ADMIN-ONLY Helper Function
# ============================================

async def get_current_admin(current_user: User = Depends(get_current_user)):
    """Verify that the current user is an admin (or owner)"""
    if not (current_user.role == "admin" or current_user.is_owner):
        raise HTTPException(
            status_code=403,
            detail="Access denied. Admin privileges required."
        )
    return current_user

# ============================================
# USER MANAGEMENT ENDPOINTS (Admin/Owner)
# ============================================

@api_router.get("/users")
async def get_all_users(admin: User = Depends(get_current_admin)):
    """Get all users in the current tenant (admin) or all users (owner)"""
    try:
        if admin.is_owner:
            # Owner can see all users across all tenants
            users = await db.users.find({"is_owner": False}, {"_id": 0, "hashed_password": 0}).to_list(5000)
        else:
            # Admin can only see users in their tenant
            users = await db.users.find(
                {"tenant_id": admin.tenant_id},
                {"_id": 0, "hashed_password": 0}
            ).to_list(5000)
        
        # Sort by created_at descending
        users.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)
        
        return users
    except Exception as e:
        logging.error(f"Error getting users: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/users")
async def create_user(user_create: UserCreate, admin: User = Depends(get_current_admin)):
    """Create a new user (admin creates user in their tenant)"""
    try:
        # Check if username already exists
        existing_user = await db.users.find_one({"username": user_create.username})
        if existing_user:
            raise HTTPException(status_code=400, detail="Username already exists")
        
        # Validate role
        allowed_roles = ["handwerker", "buero", "admin"]
        if user_create.role not in allowed_roles:
            raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {allowed_roles}")
        
        # Create user
        new_user = User(
            username=user_create.username,
            hashed_password=pwd_context.hash(user_create.password),
            tenant_id=admin.tenant_id,  # User belongs to admin's tenant
            role=user_create.role,
            full_name=user_create.full_name,
            email=user_create.email,
            created_by=admin.id
        )
        
        # Convert to dict and serialize
        user_dict = new_user.model_dump()
        user_dict['created_at'] = user_dict['created_at'].isoformat()
        
        # Insert into database
        await db.users.insert_one(user_dict)
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="user_created",
            resource_type="user",
            resource_id=new_user.id,
            details={"username": new_user.username, "role": new_user.role}
        )
        
        logging.info(f"Admin {admin.username} created new user: {new_user.username}")
        
        # Return user without password
        user_response = {k: v for k, v in user_dict.items() if k != 'hashed_password'}
        return user_response
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error creating user: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.put("/users/{user_id}")
async def update_user(user_id: str, user_update: UserUpdate, admin: User = Depends(get_current_admin)):
    """Update a user"""
    try:
        # Find the user
        existing_user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not existing_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Check permissions: Admin can only edit users in their tenant
        if not admin.is_owner and existing_user.get('tenant_id') != admin.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Prevent editing owner users
        if existing_user.get('is_owner'):
            raise HTTPException(status_code=403, detail="Cannot edit owner users")
        
        # Prepare update data
        update_data = {k: v for k, v in user_update.model_dump().items() if v is not None}
        
        if not update_data:
            raise HTTPException(status_code=400, detail="No update data provided")
        
        # Validate role if being updated
        if 'role' in update_data:
            allowed_roles = ["handwerker", "buero", "admin"]
            if update_data['role'] not in allowed_roles:
                raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {allowed_roles}")
        
        # Update in database
        await db.users.update_one(
            {"id": user_id},
            {"$set": update_data}
        )
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="user_updated",
            resource_type="user",
            resource_id=user_id,
            details={"updated_fields": list(update_data.keys())}
        )
        
        logging.info(f"Admin {admin.username} updated user: {user_id}")
        
        # Return updated user
        updated_user = await db.users.find_one({"id": user_id}, {"_id": 0, "hashed_password": 0})
        return updated_user
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating user: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.delete("/users/{user_id}")
async def deactivate_user(user_id: str, admin: User = Depends(get_current_admin)):
    """Deactivate a user"""
    try:
        # Find the user
        existing_user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not existing_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Check permissions
        if not admin.is_owner and existing_user.get('tenant_id') != admin.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Prevent deactivating owner users
        if existing_user.get('is_owner'):
            raise HTTPException(status_code=403, detail="Cannot deactivate owner users")
        
        # Prevent admin from deactivating themselves
        if user_id == admin.id:
            raise HTTPException(status_code=400, detail="Cannot deactivate yourself")
        
        # Deactivate user
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"is_active": False}}
        )
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="user_deactivated",
            resource_type="user",
            resource_id=user_id,
            details={"username": existing_user.get('username')}
        )
        
        logging.info(f"Admin {admin.username} deactivated user: {user_id}")
        
        return {"message": "User deactivated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deactivating user: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/users/{user_id}/reset-password")
async def reset_user_password(user_id: str, password_reset: PasswordReset, admin: User = Depends(get_current_admin)):
    """Reset a user's password (admin only)"""
    try:
        # Find the user
        existing_user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not existing_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Check permissions
        if not admin.is_owner and existing_user.get('tenant_id') != admin.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Prevent resetting owner passwords
        if existing_user.get('is_owner'):
            raise HTTPException(status_code=403, detail="Cannot reset owner passwords")
        
        # Hash new password
        hashed_password = pwd_context.hash(password_reset.new_password)
        
        # Update password
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"hashed_password": hashed_password}}
        )
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="password_reset",
            resource_type="user",
            resource_id=user_id,
            details={"username": existing_user.get('username')}
        )
        
        logging.info(f"Admin {admin.username} reset password for user: {user_id}")
        
        return {"message": "Password reset successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error resetting password: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============================================
# TENANT SETTINGS ENDPOINTS (Admin)
# ============================================

@api_router.get("/tenant/settings")
async def get_tenant_settings(admin: User = Depends(get_current_admin)):
    """Get tenant settings (admin only)"""
    try:
        # Owner cannot access this (they use owner dashboard)
        if admin.is_owner:
            raise HTTPException(status_code=403, detail="Owner should use owner dashboard")
        
        # Get tenant
        tenant = await db.tenants.find_one({"id": admin.tenant_id}, {"_id": 0})
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        
        return tenant
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting tenant settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.put("/tenant/settings")
async def update_tenant_settings(tenant_update: TenantUpdate, admin: User = Depends(get_current_admin)):
    """Update tenant settings (admin only)"""
    try:
        # Owner cannot access this
        if admin.is_owner:
            raise HTTPException(status_code=403, detail="Owner should use owner dashboard")
        
        # Prepare update data
        update_data = {k: v for k, v in tenant_update.model_dump().items() if v is not None}
        
        if not update_data:
            raise HTTPException(status_code=400, detail="No update data provided")
        
        # Add updated_at
        update_data['updated_at'] = datetime.now(timezone.utc).isoformat()
        
        # Serialize datetime fields
        if 'subscription_expires' in update_data and update_data['subscription_expires']:
            update_data['subscription_expires'] = update_data['subscription_expires'].isoformat()
        
        # Update tenant
        await db.tenants.update_one(
            {"id": admin.tenant_id},
            {"$set": update_data}
        )
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="tenant_settings_updated",
            resource_type="tenant",
            resource_id=admin.tenant_id,
            details={"updated_fields": list(update_data.keys())}
        )
        
        logging.info(f"Admin {admin.username} updated tenant settings: {admin.tenant_id}")
        
        # Return updated tenant
        updated_tenant = await db.tenants.find_one({"id": admin.tenant_id}, {"_id": 0})
        return updated_tenant
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating tenant settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/tenant/statistics")
async def get_tenant_statistics(admin: User = Depends(get_current_admin)):
    """Get tenant statistics and reports (admin only)"""
    try:
        if admin.is_owner:
            raise HTTPException(status_code=403, detail="Owner should use owner dashboard")
        
        tenant_id = admin.tenant_id
        
        # User stats
        users = await db.users.find({"tenant_id": tenant_id}, {"_id": 0}).to_list(1000)
        user_stats = {
            "total": len(users),
            "active": len([u for u in users if u.get('is_active', True)]),
            "by_role": {}
        }
        for user in users:
            role = user.get('role', 'handwerker')
            user_stats['by_role'][role] = user_stats['by_role'].get(role, 0) + 1
        
        # Order stats
        orders = await db.orders.find({"tenant_id": tenant_id}, {"_id": 0}).to_list(None)
        order_stats = {
            "total": len(orders),
            "by_status": {},
            "archived": len([o for o in orders if o.get('archived', False)])
        }
        for order in orders:
            status = order.get('status', 'offen')
            order_stats['by_status'][status] = order_stats['by_status'].get(status, 0) + 1
        
        # Calculate total hours and revenue
        total_hours = 0
        total_revenue = 0
        for order in orders:
            reports = order.get('reports', [])
            for report in reports:
                hours = report.get('hours_spent', 0)
                rate = report.get('hourly_rate', 115.00)
                if hours and rate:
                    total_hours += float(hours)
                    total_revenue += float(hours) * float(rate)
        
        # Material stats
        material_pool_count = await db.material_pool.count_documents({"tenant_id": tenant_id})
        supplier_count = await db.suppliers.count_documents({"tenant_id": tenant_id})
        customer_count = await db.customers.count_documents({"tenant_id": tenant_id})
        
        # Recent activity (last 30 days)
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
        recent_orders = len([o for o in orders if datetime.fromisoformat(o.get('date_received', '2000-01-01')) > thirty_days_ago])
        
        return {
            "users": user_stats,
            "orders": order_stats,
            "financial": {
                "total_hours": round(total_hours, 2),
                "total_revenue": round(total_revenue, 2)
            },
            "resources": {
                "material_pool_items": material_pool_count,
                "suppliers": supplier_count,
                "customers": customer_count
            },
            "recent_activity": {
                "orders_last_30_days": recent_orders
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting tenant statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============================================
# REPORTING & EXPORT ENDPOINTS (Admin)
# ============================================

@api_router.get("/reports/orders-summary")
async def get_orders_summary_report(
    admin: User = Depends(get_current_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    status: Optional[str] = None
):
    """Get orders summary report with filters"""
    try:
        if admin.is_owner:
            raise HTTPException(status_code=403, detail="Owner should use owner dashboard")
        
        # Build query
        query = {"tenant_id": admin.tenant_id}
        
        if status:
            query["status"] = status
        
        if start_date or end_date:
            date_query = {}
            if start_date:
                date_query["$gte"] = start_date
            if end_date:
                date_query["$lte"] = end_date
            if date_query:
                query["date_received"] = date_query
        
        # Get orders
        orders = await db.orders.find(query, {"_id": 0}).to_list(5000)
        
        # Calculate summary
        summary = {
            "total_orders": len(orders),
            "by_status": {},
            "total_hours": 0,
            "total_revenue": 0,
            "total_material_cost": 0,
            "orders": []
        }
        
        for order in orders:
            # Status breakdown
            order_status = order.get('status', 'offen')
            summary['by_status'][order_status] = summary['by_status'].get(order_status, 0) + 1
            
            # Calculate hours and revenue
            reports = order.get('reports', [])
            order_hours = 0
            order_revenue = 0
            for report in reports:
                hours = report.get('hours_spent', 0)
                rate = report.get('hourly_rate', 115.00)
                if hours and rate:
                    order_hours += float(hours)
                    order_revenue += float(hours) * float(rate)
            
            summary['total_hours'] += order_hours
            summary['total_revenue'] += order_revenue
            
            # Calculate material costs
            materials = order.get('materials', [])
            order_material_cost = 0
            for material in materials:
                qty = material.get('quantity', 0)
                price = material.get('price', 0)
                if qty and price:
                    order_material_cost += float(qty) * float(price)
            
            summary['total_material_cost'] += order_material_cost
            
            # Add order summary
            summary['orders'].append({
                "id": order.get('id'),
                "internal_reference": order.get('internal_reference'),
                "client": order.get('client'),
                "status": order.get('status'),
                "date_received": order.get('date_received'),
                "hours": round(order_hours, 2),
                "revenue": round(order_revenue, 2),
                "material_cost": round(order_material_cost, 2)
            })
        
        # Round totals
        summary['total_hours'] = round(summary['total_hours'], 2)
        summary['total_revenue'] = round(summary['total_revenue'], 2)
        summary['total_material_cost'] = round(summary['total_material_cost'], 2)
        
        return summary
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting orders summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/reports/monthly-breakdown")
async def get_monthly_breakdown_report(admin: User = Depends(get_current_admin), year: int = None):
    """Get monthly breakdown of orders, hours, and revenue"""
    try:
        if admin.is_owner:
            raise HTTPException(status_code=403, detail="Owner should use owner dashboard")
        
        if not year:
            year = datetime.now(timezone.utc).year
        
        # Get all orders for the year
        orders = await db.orders.find({"tenant_id": admin.tenant_id}, {"_id": 0}).to_list(None)
        
        # Initialize monthly data
        monthly_data = {}
        for month in range(1, 13):
            monthly_data[month] = {
                "month": month,
                "month_name": datetime(year, month, 1).strftime("%B"),
                "orders_count": 0,
                "total_hours": 0,
                "total_revenue": 0,
                "total_material_cost": 0
            }
        
        # Process orders
        for order in orders:
            date_received = order.get('date_received')
            if not date_received:
                continue
            
            try:
                order_date = datetime.fromisoformat(date_received.replace('Z', '+00:00'))
                if order_date.year != year:
                    continue
                
                month = order_date.month
                monthly_data[month]['orders_count'] += 1
                
                # Calculate hours and revenue
                reports = order.get('reports', [])
                for report in reports:
                    hours = report.get('hours_spent', 0)
                    rate = report.get('hourly_rate', 115.00)
                    if hours and rate:
                        monthly_data[month]['total_hours'] += float(hours)
                        monthly_data[month]['total_revenue'] += float(hours) * float(rate)
                
                # Calculate material costs
                materials = order.get('materials', [])
                for material in materials:
                    qty = material.get('quantity', 0)
                    price = material.get('price', 0)
                    if qty and price:
                        monthly_data[month]['total_material_cost'] += float(qty) * float(price)
            except:
                continue
        
        # Round values and convert to list
        result = []
        for month_data in monthly_data.values():
            month_data['total_hours'] = round(month_data['total_hours'], 2)
            month_data['total_revenue'] = round(month_data['total_revenue'], 2)
            month_data['total_material_cost'] = round(month_data['total_material_cost'], 2)
            result.append(month_data)
        
        return {
            "year": year,
            "monthly_data": result,
            "totals": {
                "orders": sum(m['orders_count'] for m in result),
                "hours": round(sum(m['total_hours'] for m in result), 2),
                "revenue": round(sum(m['total_revenue'] for m in result), 2),
                "material_cost": round(sum(m['total_material_cost'] for m in result), 2)
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting monthly breakdown: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/export/orders-csv")
async def export_orders_csv(admin: User = Depends(get_current_admin)):
    """Export orders to CSV"""
    try:
        if admin.is_owner:
            raise HTTPException(status_code=403, detail="Owner should use owner dashboard")
        
        from io import StringIO
        import csv
        
        # Get orders
        orders = await db.orders.find({"tenant_id": admin.tenant_id}, {"_id": 0}).to_list(None)
        
        # Create CSV
        output = StringIO()
        writer = csv.writer(output)
        
        # Header
        writer.writerow([
            'Interne Ref.',
            'Externe Auftrags-Nr.',
            'Auftraggeber',
            'Status',
            'Empfangsdatum',
            'Ort',
            'Liegenschaft',
            'Objekt',
            'Kontakt',
            'Gesamtstunden',
            'Umsatz (CHF)',
            'Materialkosten (CHF)'
        ])
        
        # Data rows
        for order in orders:
            # Calculate hours and revenue
            reports = order.get('reports', [])
            total_hours = sum(float(r.get('hours_spent', 0)) for r in reports)
            total_revenue = sum(
                float(r.get('hours_spent', 0)) * float(r.get('hourly_rate', 115.00))
                for r in reports
            )
            
            # Calculate material costs
            materials = order.get('materials', [])
            material_cost = sum(
                float(m.get('quantity', 0)) * float(m.get('price', 0))
                for m in materials
            )
            
            writer.writerow([
                order.get('internal_reference', ''),
                order.get('order_number', ''),
                order.get('client', ''),
                order.get('status', ''),
                order.get('date_received', ''),
                order.get('location', ''),
                order.get('property_name', ''),
                order.get('object_info', ''),
                order.get('contact_person', ''),
                round(total_hours, 2),
                round(total_revenue, 2),
                round(material_cost, 2)
            ])
        
        # Create response
        from fastapi.responses import StreamingResponse
        output.seek(0)
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="export_orders_csv",
            resource_type="order",
            details={"orders_count": len(orders)}
        )
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=orders_export.csv"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error exporting orders to CSV: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============================================
# AUDIT LOG ENDPOINTS (Admin/Owner)
# ============================================

@api_router.get("/audit-logs")
async def get_audit_logs(
    admin: User = Depends(get_current_admin),
    limit: int = 100,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    user_id: Optional[str] = None
):
    """Get audit logs (filtered by tenant for admin, all for owner)"""
    try:
        # Build query
        query = {}
        
        # Tenant filtering
        if not admin.is_owner:
            query["tenant_id"] = admin.tenant_id
        
        # Additional filters
        if action:
            query["action"] = action
        if resource_type:
            query["resource_type"] = resource_type
        if user_id:
            query["user_id"] = user_id
        
        # Get logs
        logs = await db.audit_logs.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(None)
        
        return logs
    except Exception as e:
        logging.error(f"Error getting audit logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/audit-logs/stats")
async def get_audit_log_stats(admin: User = Depends(get_current_admin)):
    """Get audit log statistics"""
    try:
        query = {}
        if not admin.is_owner:
            query["tenant_id"] = admin.tenant_id
        
        # Get total count
        total_logs = await db.audit_logs.count_documents(query)
        
        # Get logs by action
        pipeline = [
            {"$match": query},
            {"$group": {"_id": "$action", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ]
        actions = await db.audit_logs.aggregate(pipeline).to_list(None)
        
        # Get logs by user
        pipeline = [
            {"$match": query},
            {"$group": {"_id": "$username", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 10}
        ]
        users = await db.audit_logs.aggregate(pipeline).to_list(None)
        
        return {
            "total_logs": total_logs,
            "by_action": {item['_id']: item['count'] for item in actions},
            "top_users": [{"username": item['_id'], "count": item['count']} for item in users]
        }
    except Exception as e:
        logging.error(f"Error getting audit log stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

        # Check permissions
        if not admin.is_owner and existing_user.get('tenant_id') != admin.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Prevent deactivating owner users
        if existing_user.get('is_owner'):
            raise HTTPException(status_code=403, detail="Cannot deactivate owner users")
        
        # Prevent admin from deactivating themselves
        if user_id == admin.id:
            raise HTTPException(status_code=400, detail="Cannot deactivate yourself")
        
        # Deactivate user
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"is_active": False}}
        )
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="user_deactivated",
            resource_type="user",
            resource_id=user_id,
            details={"username": existing_user.get('username')}
        )
        
        logging.info(f"Admin {admin.username} deactivated user: {user_id}")
        
        return {"message": "User deactivated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deactivating user: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/users/{user_id}/reset-password")
async def reset_user_password(user_id: str, password_reset: PasswordReset, admin: User = Depends(get_current_admin)):
    """Reset a user's password (admin only)"""
    try:
        # Find the user
        existing_user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not existing_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Check permissions
        if not admin.is_owner and existing_user.get('tenant_id') != admin.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Prevent resetting owner passwords
        if existing_user.get('is_owner'):
            raise HTTPException(status_code=403, detail="Cannot reset owner passwords")
        
        # Hash new password
        hashed_password = pwd_context.hash(password_reset.new_password)
        
        # Update password
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"hashed_password": hashed_password}}
        )
        
        # Audit log
        await create_audit_log(
            user=admin,
            action="password_reset",
            resource_type="user",
            resource_id=user_id,
            details={"username": existing_user.get('username')}
        )
        
        logging.info(f"Admin {admin.username} reset password for user: {user_id}")
        
        return {"message": "Password reset successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error resetting password: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# OWNER DASHBOARD ENDPOINTS
# ============================================

@api_router.get("/owner/dashboard/overview")
async def get_owner_dashboard_overview(owner: User = Depends(get_current_owner)):
    """Get system-wide overview for owner dashboard"""
    try:
        # Get all tenants
        tenants = await db.tenants.find({}, {"_id": 0}).to_list(1000)
        total_tenants = len(tenants)
        active_tenants = len([t for t in tenants if t.get('is_active', True)])
        
        # Get all users (excluding owner)
        total_users = await db.users.count_documents({"is_owner": False})
        
        # Get all orders
        total_orders = await db.orders.count_documents({})
        
        # Calculate subscription stats
        subscription_stats = {
            "trial": 0,
            "basic": 0,
            "professional": 0,
            "enterprise": 0
        }
        
        status_stats = {
            "active": 0,
            "suspended": 0,
            "cancelled": 0,
            "expired": 0
        }
        
        for tenant in tenants:
            plan = tenant.get('subscription_plan', 'trial')
            status = tenant.get('subscription_status', 'active')
            if plan in subscription_stats:
                subscription_stats[plan] += 1
            if status in status_stats:
                status_stats[status] += 1
        
        return {
            "total_tenants": total_tenants,
            "active_tenants": active_tenants,
            "inactive_tenants": total_tenants - active_tenants,
            "total_users": total_users,
            "total_orders": total_orders,
            "subscription_stats": subscription_stats,
            "status_stats": status_stats
        }
    except Exception as e:
        logging.error(f"Error getting dashboard overview: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/owner/tenants")
async def get_all_tenants(owner: User = Depends(get_current_owner)):
    """Get list of all tenants with statistics"""
    try:
        tenants = await db.tenants.find({}, {"_id": 0}).to_list(1000)
        
        # Enrich each tenant with statistics
        enriched_tenants = []
        # Use aggregation pipeline to avoid N+1 queries
        pipeline = [
            {
                "$lookup": {
                    "from": "users",
                    "localField": "id",
                    "foreignField": "tenant_id",
                    "as": "users"
                }
            },
            {
                "$lookup": {
                    "from": "orders", 
                    "localField": "id",
                    "foreignField": "tenant_id",
                    "as": "orders"
                }
            },
            {
                "$addFields": {
                    "user_count": {"$size": "$users"},
                    "order_count": {"$size": "$orders"},
                    "admins": {
                        "$filter": {
                            "input": "$users",
                            "as": "user",
                            "cond": {"$eq": ["$$user.role", "admin"]}
                        }
                    }
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "id": 1,
                    "name": 1,
                    "company_name": 1,
                    "contact_email": 1,
                    "contact_phone": 1,
                    "subscription_plan": 1,
                    "subscription_status": 1,
                    "is_active": 1,
                    "created_at": 1,
                    "user_count": 1,
                    "order_count": 1,
                    "admins": {
                        "$map": {
                            "input": "$admins",
                            "as": "admin",
                            "in": {
                                "username": "$$admin.username",
                                "email": "$$admin.email"
                            }
                        }
                    }
                }
            }
        ]
        
        enriched_tenants = await db.tenants.aggregate(pipeline).to_list(100)
        
        # Sort by created_at descending
        enriched_tenants.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)
        
        return enriched_tenants
    except Exception as e:
        logging.error(f"Error getting tenants: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/owner/tenants")
async def create_tenant(tenant_create: TenantCreate, owner: User = Depends(get_current_owner)):
    """Create a new tenant"""
    try:
        # Create tenant object
        tenant = Tenant(
            **tenant_create.model_dump(),
            created_by=owner.id
        )
        
        # Convert to dict and serialize datetime
        tenant_dict = tenant.model_dump()
        tenant_dict['created_at'] = tenant_dict['created_at'].isoformat()
        tenant_dict['updated_at'] = tenant_dict['updated_at'].isoformat()
        if tenant_dict.get('subscription_expires'):
            tenant_dict['subscription_expires'] = tenant_dict['subscription_expires'].isoformat()
        
        # Insert into database
        await db.tenants.insert_one(tenant_dict)
        
        logging.info(f"Owner {owner.username} created new tenant: {tenant.name} ({tenant.id})")
        
        return tenant
    except Exception as e:
        logging.error(f"Error creating tenant: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.put("/owner/tenants/{tenant_id}")
async def update_tenant(tenant_id: str, tenant_update: TenantUpdate, owner: User = Depends(get_current_owner)):
    """Update an existing tenant"""
    try:
        # Check if tenant exists
        existing_tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0})
        if not existing_tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        
        # Prepare update data (only non-None fields)
        update_data = {k: v for k, v in tenant_update.model_dump().items() if v is not None}
        
        if not update_data:
            raise HTTPException(status_code=400, detail="No update data provided")
        
        # Add updated_at timestamp
        update_data['updated_at'] = datetime.now(timezone.utc).isoformat()
        
        # Serialize datetime fields
        if 'subscription_expires' in update_data and update_data['subscription_expires']:
            update_data['subscription_expires'] = update_data['subscription_expires'].isoformat()
        
        # Update in database
        await db.tenants.update_one(
            {"id": tenant_id},
            {"$set": update_data}
        )
        
        logging.info(f"Owner {owner.username} updated tenant: {tenant_id}")
        
        # Return updated tenant
        updated_tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0})
        return updated_tenant
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating tenant: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.delete("/owner/tenants/{tenant_id}")
async def deactivate_tenant(tenant_id: str, owner: User = Depends(get_current_owner)):
    """Deactivate a tenant (soft delete)"""
    try:
        # Check if tenant exists
        existing_tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0})
        if not existing_tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        
        # Deactivate tenant
        await db.tenants.update_one(
            {"id": tenant_id},
            {"$set": {
                "is_active": False,
                "subscription_status": "cancelled",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        # Deactivate all users in this tenant
        await db.users.update_many(
            {"tenant_id": tenant_id},
            {"$set": {"is_active": False}}
        )
        
        logging.info(f"Owner {owner.username} deactivated tenant: {tenant_id}")
        
        return {"message": "Tenant deactivated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deactivating tenant: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/owner/tenants/{tenant_id}/stats")
async def get_tenant_statistics(tenant_id: str, owner: User = Depends(get_current_owner)):
    """Get detailed statistics for a specific tenant"""
    try:
        # Check if tenant exists
        tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0})
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        
        # Get user statistics
        users = await db.users.find({"tenant_id": tenant_id}, {"_id": 0}).to_list(1000)
        user_stats = {
            "total": len(users),
            "active": len([u for u in users if u.get('is_active', True)]),
            "by_role": {}
        }
        
        for user in users:
            role = user.get('role', 'handwerker')
            user_stats['by_role'][role] = user_stats['by_role'].get(role, 0) + 1
        
        # Get order statistics
        orders = await db.orders.find({"tenant_id": tenant_id}, {"_id": 0}).to_list(None)
        order_stats = {
            "total": len(orders),
            "by_status": {},
            "archived": len([o for o in orders if o.get('archived', False)])
        }
        
        for order in orders:
            status = order.get('status', 'offen')
            order_stats['by_status'][status] = order_stats['by_status'].get(status, 0) + 1
        
        # Get material pool size
        material_pool_count = await db.material_pool.count_documents({"tenant_id": tenant_id})
        
        # Get supplier count
        supplier_count = await db.suppliers.count_documents({"tenant_id": tenant_id})
        
        # Get customer count
        customer_count = await db.customers.count_documents({"tenant_id": tenant_id})
        
        return {
            "tenant": tenant,
            "users": user_stats,
            "orders": order_stats,
            "material_pool_items": material_pool_count,
            "suppliers": supplier_count,
            "customers": customer_count
        }
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting tenant statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== LOGO UPLOAD ENDPOINTS ====================

@app.post("/api/settings/logo")
async def upload_logo(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """Upload tenant logo (Admin only)"""
    try:
        # Check if user is admin
        if current_user.role not in ["admin", "owner"]:
            raise HTTPException(status_code=403, detail="Nur Administratoren können Logos hochladen")
        
        tenant_id = current_user.tenant_id
        if not tenant_id:
            raise HTTPException(status_code=400, detail="Kein Tenant zugeordnet")
        
        # Validate file type
        file_ext = file.filename.split('.')[-1].lower()
        if file_ext not in ['png', 'jpg', 'jpeg', 'svg']:
            raise HTTPException(status_code=400, detail="Nur PNG, JPG, JPEG und SVG Dateien sind erlaubt")
        
        # Read file content
        content = await file.read()
        
        # Check file size (max 2MB)
        if len(content) > 2 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Datei ist zu groß. Maximal 2MB erlaubt")
        
        # For non-SVG images, validate with Pillow
        if file_ext != 'svg':
            try:
                from PIL import Image
                import io
                img = Image.open(io.BytesIO(content))
                img.verify()
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Ungültiges Bildformat: {str(e)}")
        
        # Delete old logo if exists
        logo_dir = "/app/backend/uploads/logos"
        for ext in ['png', 'jpg', 'jpeg', 'svg']:
            old_logo = os.path.join(logo_dir, f"{tenant_id}.{ext}")
            if os.path.exists(old_logo):
                os.remove(old_logo)
        
        # Save new logo
        logo_path = os.path.join(logo_dir, f"{tenant_id}.{file_ext}")
        with open(logo_path, 'wb') as f:
            f.write(content)
        
        logging.info(f"Logo uploaded for tenant {tenant_id}")
        
        return {
            "success": True,
            "message": "Logo erfolgreich hochgeladen",
            "logo_url": f"/api/settings/logo?t={int(time.time())}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error uploading logo: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/settings/logo")
async def get_logo(current_user: dict = Depends(get_current_user)):
    """Get tenant logo"""
    try:
        tenant_id = current_user.tenant_id
        if not tenant_id:
            raise HTTPException(status_code=404, detail="Logo nicht gefunden")
        
        logo_dir = "/app/backend/uploads/logos"
        
        # Check for logo with different extensions
        for ext in ['png', 'jpg', 'jpeg', 'svg']:
            logo_path = os.path.join(logo_dir, f"{tenant_id}.{ext}")
            if os.path.exists(logo_path):
                from fastapi.responses import FileResponse
                
                # Set correct content type
                content_types = {
                    'png': 'image/png',
                    'jpg': 'image/jpeg',
                    'jpeg': 'image/jpeg',
                    'svg': 'image/svg+xml'
                }
                
                return FileResponse(
                    logo_path,
                    media_type=content_types[ext],
                    headers={"Cache-Control": "public, max-age=3600"}
                )
        
        raise HTTPException(status_code=404, detail="Logo nicht gefunden")
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting logo: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/settings/logo")
async def delete_logo(current_user: dict = Depends(get_current_user)):
    """Delete tenant logo (Admin only)"""
    try:
        # Check if user is admin
        if current_user.role not in ["admin", "owner"]:
            raise HTTPException(status_code=403, detail="Nur Administratoren können Logos löschen")
        
        tenant_id = current_user.tenant_id
        if not tenant_id:
            raise HTTPException(status_code=400, detail="Kein Tenant zugeordnet")
        
        logo_dir = "/app/backend/uploads/logos"
        deleted = False
        
        # Delete logo with any extension
        for ext in ['png', 'jpg', 'jpeg', 'svg']:
            logo_path = os.path.join(logo_dir, f"{tenant_id}.{ext}")
            if os.path.exists(logo_path):
                os.remove(logo_path)
                deleted = True
                logging.info(f"Logo deleted for tenant {tenant_id}")
        
        if not deleted:
            raise HTTPException(status_code=404, detail="Kein Logo gefunden")
        
        return {"success": True, "message": "Logo erfolgreich gelöscht"}
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting logo: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== TENANT CREDENTIALS MANAGEMENT ====================

@app.put("/api/owner/tenants/{tenant_id}/credentials")
async def update_tenant_credentials(
    tenant_id: str,
    credentials_data: dict,
    current_user: dict = Depends(get_current_user)
):
    """Update tenant admin credentials (Owner only)"""
    try:
        # Check if user is owner
        if not current_user.is_owner:
            raise HTTPException(status_code=403, detail="Nur Eigentümer können Tenant-Anmeldedaten verwalten")
        
        admin_password = credentials_data.get('admin_password')
        reset_existing = credentials_data.get('reset_existing', False)
        
        if not admin_password or len(admin_password) < 6:
            raise HTTPException(status_code=400, detail="Passwort muss mindestens 6 Zeichen lang sein")
        
        # Find the tenant
        tenant = await db.tenants.find_one({"id": tenant_id}, {"_id": 0})
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant nicht gefunden")
        
        # Hash the new password
        hashed_password = pwd_context.hash(admin_password)
        
        # Find or create admin user for this tenant
        admin_user = await db.users.find_one({"tenant_id": tenant_id, "role": "admin"}, {"_id": 0})
        
        if admin_user:
            # Update existing admin user
            await db.users.update_one(
                {"id": admin_user['id']},
                {
                    "$set": {
                        "hashed_password": hashed_password,
                        "is_active": True,
                        "updated_at": datetime.now(timezone.utc)
                    }
                }
            )
            logging.info(f"Owner {current_user.username} updated password for admin user in tenant {tenant_id}")
            
            return {
                "success": True,
                "message": f"Passwort für bestehenden Admin ({admin_user['username']}) aktualisiert",
                "admin_username": admin_user['username']
            }
        else:
            # Create new admin user for tenant
            admin_username = f"{tenant['name'].lower().replace(' ', '_')}_admin"
            
            new_admin = {
                "id": str(uuid.uuid4()),
                "username": admin_username,
                "hashed_password": hashed_password,
                "full_name": f"{tenant['name']} Administrator",
                "role": "admin",
                "tenant_id": tenant_id,
                "is_active": True,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            }
            
            await db.users.insert_one(new_admin)
            logging.info(f"Owner {current_user.username} created admin user {admin_username} for tenant {tenant_id}")
            
            return {
                "success": True,
                "message": f"Neuer Admin-Benutzer erstellt: {admin_username}",
                "admin_username": admin_username
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating tenant credentials: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== REPORTS EXPORT ENDPOINTS ====================

@app.get("/api/reports/export/csv")
async def export_orders_csv(
    status_group: Optional[str] = None,  # 'active', 'billing', 'invoiced', 'archived', or None for all
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    client: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Export orders to CSV (Admin only)"""
    try:
        if current_user.role not in ["admin", "owner"]:
            raise HTTPException(status_code=403, detail="Nur Administratoren können Aufträge exportieren")
        
        tenant_id = current_user.tenant_id
        
        # Build query
        query = {}
        if tenant_id:
            query["tenant_id"] = tenant_id
        
        # Status group filter
        if status_group:
            status_map = {
                'active': ['offen', 'terminiert', 'in_bearbeitung'],
                'billing': ['erledigt'],
                'invoiced': ['verrechnet'],
                'archived': ['archiv']
            }
            if status_group in status_map:
                query["status"] = {"$in": status_map[status_group]}
        
        # Date filter
        if date_from or date_to:
            query["date"] = {}
            if date_from:
                query["date"]["$gte"] = date_from
            if date_to:
                query["date"]["$lte"] = date_to
        
        # Client filter
        if client:
            query["client"] = {"$regex": client, "$options": "i"}
        
        # Fetch orders with reports and materials
        orders = await db.orders.find(query, {"_id": 0}).sort("date", -1).to_list(10000)
        
        # Batch fetch related data to avoid N+1 queries
        order_ids = [order.get('id') for order in orders]
        
        # Fetch all related data in batch
        reports_list = await db.reports.find(
            {"order_id": {"$in": order_ids}}, 
            {"_id": 0}
        ).to_list(5000)
        
        materials_list = await db.materials.find(
            {"order_id": {"$in": order_ids}}, 
            {"_id": 0}
        ).to_list(5000)
        
        comments_list = await db.comments.find(
            {"order_id": {"$in": order_ids}}, 
            {"_id": 0}
        ).to_list(5000)
        
        # Group by order_id for quick lookup
        reports_by_order = {}
        for report in reports_list:
            order_id = report.get('order_id')
            if order_id not in reports_by_order:
                reports_by_order[order_id] = []
            reports_by_order[order_id].append(report)
        
        materials_by_order = {}
        for material in materials_list:
            order_id = material.get('order_id')
            if order_id not in materials_by_order:
                materials_by_order[order_id] = []
            materials_by_order[order_id].append(material)
        
        comments_by_order = {}
        for comment in comments_list:
            order_id = comment.get('order_id')
            if order_id not in comments_by_order:
                comments_by_order[order_id] = []
            comments_by_order[order_id].append(comment)
        
        # Attach data to orders
        for order in orders:
            order_id = order.get('id')
            order['reports'] = reports_by_order.get(order_id, [])
            order['materials'] = materials_by_order.get(order_id, [])
            order['comments'] = comments_by_order.get(order_id, [])
        
        # Create CSV
        import csv
        from io import StringIO
        
        output = StringIO()
        writer = csv.writer(output)
        
        # Header row
        headers = [
            'Referenz', 'Datum', 'Auftraggeber', 'Liegenschaft', 'Ort', 
            'Status', 'Status-Kategorie', 'Ansprechperson', 'Beschreibung',
            'Anzahl Rapporte', 'Gesamtstunden', 'Gesamtkosten (CHF)',
            'Anzahl Materialien', 'Material-Gesamtkosten (CHF)',
            'Interne Notizen'
        ]
        writer.writerow(headers)
        
        # Data rows
        for order in orders:
            # Determine status category
            status = order.get('status', '').lower()
            if status in ['offen', 'terminiert', 'in_bearbeitung']:
                status_category = 'Aktiv'
            elif status == 'erledigt':
                status_category = 'Abrechnen'
            elif status == 'verrechnet':
                status_category = 'Verrechnet'
            elif status == 'archiv':
                status_category = 'Archiv'
            else:
                status_category = 'Unbekannt'
            
            # Calculate totals
            reports = order.get('reports', [])
            total_hours = sum(float(r.get('hours', 0) or 0) for r in reports)
            total_cost = sum(float(r.get('cost', 0) or 0) for r in reports)
            
            materials = order.get('materials', [])
            material_total = sum(
                float(m.get('quantity', 0) or 0) * float(m.get('price', 0) or 0)
                for m in materials
            )
            
            # Combine internal notes
            comments = order.get('comments', [])
            internal_notes = '; '.join([c.get('text', '') for c in comments])
            
            row = [
                order.get('internal_reference', ''),
                order.get('date', ''),
                order.get('client', ''),
                order.get('property_name', ''),
                order.get('location', ''),
                order.get('status', ''),
                status_category,
                order.get('contact_person', ''),
                order.get('job_description', ''),
                len(reports),
                f"{total_hours:.2f}",
                f"{total_cost:.2f}",
                len(materials),
                f"{material_total:.2f}",
                internal_notes[:500]  # Limit length
            ]
            writer.writerow(row)
        
        # Prepare response
        output.seek(0)
        from fastapi.responses import StreamingResponse
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=auftrage_export_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error exporting CSV: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/reports/export/excel")
async def export_orders_excel(
    status_group: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    client: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Export orders to Excel (Admin only)"""
    try:
        if current_user.role not in ["admin", "owner"]:
            raise HTTPException(status_code=403, detail="Nur Administratoren können Aufträge exportieren")
        
        tenant_id = current_user.tenant_id
        
        # Build query (same as CSV)
        query = {}
        if tenant_id:
            query["tenant_id"] = tenant_id
        
        if status_group:
            status_map = {
                'active': ['offen', 'terminiert', 'in_bearbeitung'],
                'billing': ['erledigt'],
                'invoiced': ['verrechnet'],
                'archived': ['archiv']
            }
            if status_group in status_map:
                query["status"] = {"$in": status_map[status_group]}
        
        if date_from or date_to:
            query["date"] = {}
            if date_from:
                query["date"]["$gte"] = date_from
            if date_to:
                query["date"]["$lte"] = date_to
        
        if client:
            query["client"] = {"$regex": client, "$options": "i"}
        
        # Fetch orders with limit
        orders = await db.orders.find(query, {"_id": 0}).sort("date", -1).to_list(10000)
        
        # Batch fetch related data to avoid N+1 queries
        order_ids = [order.get('id') for order in orders]
        
        # Fetch all related data in batch
        reports_list = await db.reports.find(
            {"order_id": {"$in": order_ids}}, 
            {"_id": 0}
        ).to_list(5000)
        
        materials_list = await db.materials.find(
            {"order_id": {"$in": order_ids}}, 
            {"_id": 0}
        ).to_list(5000)
        
        comments_list = await db.comments.find(
            {"order_id": {"$in": order_ids}}, 
            {"_id": 0}
        ).to_list(5000)
        
        # Group by order_id for quick lookup
        reports_by_order = {}
        for report in reports_list:
            order_id = report.get('order_id')
            if order_id not in reports_by_order:
                reports_by_order[order_id] = []
            reports_by_order[order_id].append(report)
        
        materials_by_order = {}
        for material in materials_list:
            order_id = material.get('order_id')
            if order_id not in materials_by_order:
                materials_by_order[order_id] = []
            materials_by_order[order_id].append(material)
        
        comments_by_order = {}
        for comment in comments_list:
            order_id = comment.get('order_id')
            if order_id not in comments_by_order:
                comments_by_order[order_id] = []
            comments_by_order[order_id].append(comment)
        
        # Attach data to orders
        for order in orders:
            order_id = order.get('id')
            order['reports'] = reports_by_order.get(order_id, [])
            order['materials'] = materials_by_order.get(order_id, [])
            order['comments'] = comments_by_order.get(order_id, [])
        
        # Create Excel file
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Aufträge Export"
        
        # Header row with styling
        headers = [
            'Referenz', 'Datum', 'Auftraggeber', 'Liegenschaft', 'Ort',
            'Status', 'Status-Kategorie', 'Ansprechperson', 'Beschreibung',
            'Anzahl Rapporte', 'Gesamtstunden', 'Gesamtkosten (CHF)',
            'Anzahl Materialien', 'Material-Gesamtkosten (CHF)',
            'Interne Notizen'
        ]
        
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="0ea5e9", end_color="0ea5e9", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        
        # Data rows
        for row_idx, order in enumerate(orders, start=2):
            status = order.get('status', '').lower()
            if status in ['offen', 'terminiert', 'in_bearbeitung']:
                status_category = 'Aktiv'
            elif status == 'erledigt':
                status_category = 'Abrechnen'
            elif status == 'verrechnet':
                status_category = 'Verrechnet'
            elif status == 'archiv':
                status_category = 'Archiv'
            else:
                status_category = 'Unbekannt'
            
            reports = order.get('reports', [])
            total_hours = sum(float(r.get('hours', 0) or 0) for r in reports)
            total_cost = sum(float(r.get('cost', 0) or 0) for r in reports)
            
            materials = order.get('materials', [])
            material_total = sum(
                float(m.get('quantity', 0) or 0) * float(m.get('price', 0) or 0)
                for m in materials
            )
            
            comments = order.get('comments', [])
            internal_notes = '; '.join([c.get('text', '') for c in comments])
            
            row_data = [
                order.get('internal_reference', ''),
                order.get('date', ''),
                order.get('client', ''),
                order.get('property_name', ''),
                order.get('location', ''),
                order.get('status', ''),
                status_category,
                order.get('contact_person', ''),
                order.get('job_description', ''),
                len(reports),
                total_hours,
                total_cost,
                len(materials),
                material_total,
                internal_notes[:500]
            ]
            
            for col, value in enumerate(row_data, start=1):
                ws.cell(row=row_idx, column=col, value=value)
        
        # Adjust column widths
        for col in range(1, len(headers) + 1):
            ws.column_dimensions[chr(64 + col)].width = 15
        
        # Save to BytesIO
        from io import BytesIO
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=auftrage_export_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.xlsx"
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error exporting Excel: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== CALENDAR/ICS ENDPOINTS ====================

@app.get("/api/orders/{order_id}/outlook-event")
async def create_outlook_event(
    order_id: str,
    duration_hours: float = 2.0,
    current_user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Create Outlook event URL with order details and PDF attachment"""
    try:
        tenant_id = current_user.tenant_id
        
        # Find order
        order = await db.orders.find_one(
            {"id": order_id, "tenant_id": tenant_id}, 
            {"_id": 0}
        )
        
        if not order:
            raise HTTPException(status_code=404, detail="Auftrag nicht gefunden")
        
        # Allow for all active status (offen, terminiert, in_bearbeitung)
        active_statuses = ['offen', 'terminiert', 'in_bearbeitung']
        if order.get('status') not in active_statuses:
            raise HTTPException(status_code=400, detail="Kalenderfunktion ist nur für aktive Aufträge verfügbar")
        
        # Get reports for the appointment details
        reports = order.get('reports', [])
        
        # Find a report with date and time, or use first report
        selected_report = None
        for report in reports:
            if report.get('date') and report.get('time'):
                selected_report = report
                break
        
        # If no report with date/time, create a default one
        if not selected_report and reports:
            selected_report = reports[0]
        
        # Parse date and time if available
        from datetime import datetime, timedelta
        from urllib.parse import quote
        
        appointment_time = None
        if selected_report and selected_report.get('date') and selected_report.get('time'):
            try:
                date_str = selected_report.get('date')
                time_str = selected_report.get('time')
                
                appointment_date = datetime.strptime(date_str, '%Y-%m-%d')
                time_parts = time_str.split(':')
                appointment_time = appointment_date.replace(
                    hour=int(time_parts[0]), 
                    minute=int(time_parts[1])
                )
            except (ValueError, IndexError):
                pass
        
        # Build event details with better structure
        # Create summary of job description (max 50 characters)
        job_summary = order.get('job_description', '')[:50]
        if len(order.get('job_description', '')) > 50:
            job_summary += "..."
            
        subject = f"{job_summary} - {order.get('property_name', '')}"
        
        # Create well-structured body text with authenticated PDF link
        token = credentials.credentials
        pdf_link = f"{BACKEND_URL}/api/orders/{order_id}/combined-pdf?token={token}"
        
        body_text = f"""📋 AUFTRAGSDETAILS

🏢 Auftraggeber: {order.get('client', '')}
📍 Liegenschaft: {order.get('property_name', '')}
🗺️ Ort: {order.get('location', '')}
👤 Ansprechperson: {order.get('contact_person', '')}
📄 Referenz: {order.get('internal_reference', '')}

📝 BESCHREIBUNG:
{order.get('job_description', '')}
"""

        if selected_report and selected_report.get('work_performed'):
            body_text += f"""
🔧 ARBEITEN:
{selected_report.get('work_performed', '')}
"""

        body_text += f"""

📎 DOKUMENTE:
🔗 Auftragsdetails (PDF): {pdf_link}

---
Erstellt mit Craftman Portal"""

        # Try Outlook desktop protocol first, fallback to web
        # Desktop Outlook protocol
        outlook_desktop_url = "outlook:"
        
        # Web Outlook as fallback
        outlook_web_url = "https://outlook.live.com/calendar/0/deeplink/compose?"
        
        # Build event details with better structure
        # Create summary of job description (max 50 characters)
        job_summary = order.get('job_description', '')[:50]
        if len(order.get('job_description', '')) > 50:
            job_summary += "..."
            
        subject = f"{job_summary} - {order.get('property_name', '')}"
        
        # Create well-structured body text with authenticated PDF link
        token = credentials.credentials
        pdf_link = f"{BACKEND_URL}/api/orders/{order_id}/combined-pdf?token={token}"
        
        body_text = f"""📋 AUFTRAGSDETAILS

🏢 Auftraggeber: {order.get('client', '')}
📍 Liegenschaft: {order.get('property_name', '')}
🗺️ Ort: {order.get('location', '')}
👤 Ansprechperson: {order.get('contact_person', '')}
📄 Referenz: {order.get('internal_reference', '')}

📝 BESCHREIBUNG:
{order.get('job_description', '')}
"""

        if selected_report and selected_report.get('work_performed'):
            body_text += f"""
🔧 ARBEITEN:
{selected_report.get('work_performed', '')}
"""

        body_text += f"""

📎 DOKUMENTE:
🔗 Auftragsdetails (PDF): {pdf_link}

---
Erstellt mit Craftman Portal"""

        # Build both Outlook URLs
        # Build both Outlook URLs
        params = []
        params.append(f"subject={quote(subject)}")
        params.append(f"body={quote(body_text)}")
        
        if order.get('location'):
            params.append(f"location={quote(order.get('location'))}")
        
        if appointment_time:
            start_time = appointment_time.isoformat()
            end_time = (appointment_time + timedelta(hours=duration_hours)).isoformat()
            params.append(f"startdt={quote(start_time)}")
            params.append(f"enddt={quote(end_time)}")
        
        # Corrected Outlook Web URL - use the proper calendar compose endpoint
        final_outlook_web_url = "https://outlook.live.com/calendar/0/compose?" + "&".join(params)
        
        # Alternative mobile-friendly URL
        mobile_outlook_url = f"https://outlook.office.com/calendar/deeplink/compose?" + "&".join(params)
        
        return {
            "success": True,
            "outlook_web_url": final_outlook_web_url,
            "mobile_outlook_url": mobile_outlook_url,
            "pdf_url": f"/api/orders/{order_id}/combined-pdf",
            "subject": subject,
            "body": body_text
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error creating Outlook event: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Include the router in the main app (must be after all endpoints are defined)
app.include_router(api_router)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()