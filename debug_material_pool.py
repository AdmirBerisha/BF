#!/usr/bin/env python3

import requests
import json

def debug_material_pool():
    """Debug material pool to see what's actually in there"""
    
    # Admin credentials
    admin_username = "admin_test"
    admin_password = "Admin@123"
    base_url = "https://invoice-craft-14.preview.emergentagent.com"
    api_url = f"{base_url}/api"
    
    print("🔍 Debugging Material Pool Contents")
    print("=" * 50)
    
    # Login first
    response = requests.post(f"{api_url}/login", 
        json={
            "username": admin_username,
            "password": admin_password
        }, timeout=10)
    
    if response.status_code != 200:
        print(f"❌ Login failed: {response.status_code}")
        return False
    
    auth_token = response.json().get('access_token')
    print("✅ Login successful")
    
    # Check material pool
    headers = {'Authorization': f'Bearer {auth_token}'}
    response = requests.get(f"{api_url}/materials/pool", headers=headers, timeout=10)
    
    if response.status_code == 200:
        materials = response.json()
        print(f"✅ Material pool endpoint found")
        print(f"   Total materials in pool: {len(materials)}")
        
        if materials:
            print("\n📋 All materials in pool:")
            for i, material in enumerate(materials):
                tenant_id = material.get('tenant_id')
                article_number = material.get('article_number')
                material_name = material.get('material_name')
                price = material.get('price')
                supplier_name = material.get('supplier_name')
                supplier_id = material.get('supplier_id')
                
                print(f"   Material {i+1}:")
                print(f"     Name: {material_name}")
                print(f"     Article: {article_number}")
                print(f"     Price: {price} CHF")
                print(f"     Supplier: {supplier_name}")
                print(f"     Supplier ID: {supplier_id}")
                print(f"     Tenant ID: {tenant_id}")
                print()
        else:
            print("   No materials found in pool")
        
        return True
    else:
        print(f"❌ Material pool endpoint failed: {response.status_code}")
        return False

if __name__ == "__main__":
    debug_material_pool()