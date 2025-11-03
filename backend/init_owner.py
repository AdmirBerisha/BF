#!/usr/bin/env python3
"""
Initialize Platform Owner and first tenant
Run this script once to create the owner account
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext
import uuid
from datetime import datetime, timezone
import os
from dotenv import load_dotenv

load_dotenv()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'craftman_db')

async def init_owner():
    """Initialize platform owner and first tenant"""
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    # Owner credentials
    owner_username = "craftman_owner_2025"
    owner_password = "Cm@2025!Sys#Secure$789"
    
    print("🚀 Initializing Craftman SaaS Platform...")
    
    # Check if owner already exists
    existing_owner = await db.users.find_one({"username": owner_username})
    if existing_owner:
        print("✅ Owner account already exists!")
        return
    
    # Create owner user
    owner_id = str(uuid.uuid4())
    owner_user = {
        "id": owner_id,
        "username": owner_username,
        "hashed_password": pwd_context.hash(owner_password),
        "tenant_id": None,  # Owner has no tenant
        "role": "owner",
        "is_owner": True,
        "full_name": "Platform Owner",
        "email": None,
        "is_active": True,
        "permissions": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": None
    }
    
    await db.users.insert_one(owner_user)
    print(f"✅ Owner account created!")
    print(f"   Username: {owner_username}")
    print(f"   Password: {owner_password}")
    print(f"   PLEASE SAVE THESE CREDENTIALS SECURELY!")
    
    # Create first test tenant (optional)
    tenant_id = str(uuid.uuid4())
    test_tenant = {
        "id": tenant_id,
        "name": "Test Firma GmbH",
        "is_active": True,
        "subscription_status": "active",
        "subscription_expires": None,
        "owner_notes": "Initial test tenant",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": owner_id
    }
    
    await db.tenants.insert_one(test_tenant)
    print(f"✅ Test tenant created: {test_tenant['name']}")
    
    # Create test admin user for the tenant
    test_admin_id = str(uuid.uuid4())
    test_admin = {
        "id": test_admin_id,
        "username": "admin_test",
        "hashed_password": pwd_context.hash("Admin@123"),
        "tenant_id": tenant_id,
        "role": "admin",
        "is_owner": False,
        "full_name": "Test Administrator",
        "email": None,
        "is_active": True,
        "permissions": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": owner_id
    }
    
    await db.users.insert_one(test_admin)
    print(f"✅ Test admin created!")
    print(f"   Username: admin_test")
    print(f"   Password: Admin@123")
    
    print("\n🎉 Initialization complete!")
    print("\n📝 Next steps:")
    print("   1. Login as owner to manage tenants")
    print("   2. Or login as admin_test to test the system")
    print("   3. Create more users via User Management")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(init_owner())
