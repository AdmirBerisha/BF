#!/usr/bin/env python3
"""
Database Index Creation Script
Creates performance indexes for the Craftman Portal
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging

async def create_database_indexes():
    """Create indexes for better query performance"""
    
    mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
    db_name = os.environ.get('DB_NAME', 'craftman_db')
    
    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]
    
    try:
        print("Creating database indexes for performance optimization...")
        
        # Users collection indexes
        await db.users.create_index("tenant_id")
        await db.users.create_index("username", unique=True)
        await db.users.create_index("role")
        await db.users.create_index("is_active")
        print("✓ Users collection indexes created")
        
        # Orders collection indexes
        await db.orders.create_index("tenant_id")
        await db.orders.create_index("internal_reference")
        await db.orders.create_index("status")
        await db.orders.create_index("archived")
        await db.orders.create_index("date")
        await db.orders.create_index("client")
        await db.orders.create_index([("tenant_id", 1), ("status", 1)])
        await db.orders.create_index([("tenant_id", 1), ("archived", 1)])
        print("✓ Orders collection indexes created")
        
        # Reports collection indexes (if exists)
        try:
            await db.reports.create_index("order_id")
            await db.reports.create_index("date")
            print("✓ Reports collection indexes created")
        except Exception:
            print("ℹ Reports collection doesn't exist or no documents")
        
        # Materials collection indexes
        await db.materials.create_index("order_id")
        await db.materials.create_index("tenant_id")
        print("✓ Materials collection indexes created")
        
        # Material Pool collection indexes  
        await db.material_pool.create_index("tenant_id")
        await db.material_pool.create_index("article_number")
        await db.material_pool.create_index("material")
        print("✓ Material Pool collection indexes created")
        
        # Comments collection indexes
        await db.comments.create_index("order_id")
        await db.comments.create_index("created_at")
        print("✓ Comments collection indexes created")
        
        # Suppliers collection indexes
        await db.suppliers.create_index("tenant_id")
        await db.suppliers.create_index("name")
        print("✓ Suppliers collection indexes created")
        
        # Customers collection indexes
        await db.customers.create_index("tenant_id")
        await db.customers.create_index("name")
        print("✓ Customers collection indexes created")
        
        # Tenants collection indexes
        await db.tenants.create_index("id", unique=True)
        await db.tenants.create_index("name")
        await db.tenants.create_index("subscription_status")
        await db.tenants.create_index("is_active")
        print("✓ Tenants collection indexes created")
        
        # Audit logs collection indexes
        await db.audit_logs.create_index("tenant_id")
        await db.audit_logs.create_index("created_at")
        await db.audit_logs.create_index("action")
        await db.audit_logs.create_index("user_id")
        print("✓ Audit logs collection indexes created")
        
        print("\n✅ All database indexes created successfully!")
        print("Database performance should be significantly improved.")
        
    except Exception as e:
        print(f"❌ Error creating indexes: {e}")
    finally:
        client.close()

if __name__ == "__main__":
    asyncio.run(create_database_indexes())