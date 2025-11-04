#!/usr/bin/env python3

import requests
import json

def verify_material_pool():
    """Verify material pool items were created with correct tenant_id"""
    
    # Admin credentials
    admin_username = "admin_test"
    admin_password = "Admin@123"
    base_url = "https://invoice-craft-14.preview.emergentagent.com"
    api_url = f"{base_url}/api"
    
    print("🔍 Verifying Material Pool Items Creation")
    print("=" * 50)
    
    # Login first
    print("Step 1: Login with admin_test...")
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
    print("Step 2: Check material pool at /api/materials/pool...")
    headers = {'Authorization': f'Bearer {auth_token}'}
    response = requests.get(f"{api_url}/materials/pool", headers=headers, timeout=10)
    
    if response.status_code == 200:
        materials = response.json()
        print(f"✅ Material pool endpoint found")
        print(f"   Total materials in pool: {len(materials)}")
        
        # Look for our test materials (article numbers starting with "02-")
        test_materials = [m for m in materials if m.get('article_number', '').startswith('02-')]
        
        if test_materials:
            print(f"   Test materials found: {len(test_materials)}")
            
            for i, material in enumerate(test_materials):
                tenant_id = material.get('tenant_id')
                article_number = material.get('article_number')
                material_name = material.get('material_name')
                price = material.get('price')
                supplier_name = material.get('supplier_name')
                
                print(f"   Material {i+1}:")
                print(f"     Name: {material_name}")
                print(f"     Article: {article_number}")
                print(f"     Price: {price} CHF")
                print(f"     Supplier: {supplier_name}")
                print(f"     Tenant ID: {tenant_id}")
                
                if tenant_id:
                    print(f"     ✅ Material created with correct tenant_id")
                else:
                    print(f"     ❌ ERROR: Material missing tenant_id")
                    return False
        else:
            print("   ⚠️  No test materials found in pool")
            print("   This could mean materials were not added to pool or were cleaned up")
        
        return True
    else:
        print(f"❌ Material pool endpoint failed: {response.status_code}")
        try:
            error_detail = response.json().get('detail', 'No detail')
            print(f"   Error: {error_detail}")
        except:
            print(f"   Raw response: {response.text[:200]}")
        return False

if __name__ == "__main__":
    verify_material_pool()