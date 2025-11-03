#!/usr/bin/env python3
"""
Migrate existing data to add tenant_id
Run this once after implementing multi-tenancy
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')

async def migrate():
    """Add tenant_id to all existing data"""
    client = AsyncIOMotorClient(MONGO_URL)
    db = client['craftman_db']
    
    print("🔄 Starting data migration...")
    
    # Get the test tenant ID
    test_tenant = await db.tenants.find_one({"name": "Test Firma GmbH"})
    if not test_tenant:
        print("❌ Test tenant not found! Run init_owner.py first")
        return
    
    tenant_id = test_tenant['id']
    print(f"✅ Found test tenant: {test_tenant['name']} (ID: {tenant_id})")
    
    # Migrate orders
    orders_result = await db.orders.update_many(
        {"tenant_id": {"$exists": False}},
        {"$set": {"tenant_id": tenant_id}}
    )
    print(f"✅ Migrated {orders_result.modified_count} orders")
    
    # Migrate customers
    customers_result = await db.customers.update_many(
        {"tenant_id": {"$exists": False}},
        {"$set": {"tenant_id": tenant_id}}
    )
    print(f"✅ Migrated {customers_result.modified_count} customers")
    
    # Migrate suppliers
    suppliers_result = await db.suppliers.update_many(
        {"tenant_id": {"$exists": False}},
        {"$set": {"tenant_id": tenant_id}}
    )
    print(f"✅ Migrated {suppliers_result.modified_count} suppliers")
    
    # Migrate material pool
    materials_result = await db.material_pool.update_many(
        {"tenant_id": {"$exists": False}},
        {"$set": {"tenant_id": tenant_id}}
    )
    print(f"✅ Migrated {materials_result.modified_count} material pool items")
    
    print("\n🎉 Migration complete!")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(migrate())
