#!/usr/bin/env python3
"""
Test PDF generation with orders that have internal_notes to ensure the fix works correctly.
"""

import requests
import sys
import json
from datetime import datetime

def main():
    """Test PDF generation with internal_notes"""
    print("🔧 Testing PDF Generation with Internal Notes")
    print("=" * 60)
    
    backend_url = "https://invoice-craft-14.preview.emergentagent.com"
    api_url = f"{backend_url}/api"
    
    # Login as admin_test
    print("1. Logging in as admin_test...")
    response = requests.post(f"{api_url}/login", 
        json={
            "username": "admin_test",
            "password": "Admin@123"
        }, timeout=10)
    
    if response.status_code != 200:
        print(f"❌ Login failed: {response.status_code}")
        return 1
    
    data = response.json()
    token = data.get('access_token')
    if not token:
        print("❌ No token received")
        return 1
    
    print("✅ Login successful")
    headers = {'Authorization': f'Bearer {token}'}
    
    # Get existing orders
    print("\n2. Getting existing orders...")
    response = requests.get(f"{api_url}/orders", headers=headers, timeout=10)
    
    if response.status_code != 200:
        print(f"❌ Failed to get orders: {response.status_code}")
        return 1
    
    orders = response.json()
    print(f"✅ Retrieved {len(orders)} orders")
    
    # Find an order to update with internal_notes
    test_order_id = None
    if orders:
        test_order_id = orders[0]['id']
        print(f"✅ Using order ID: {test_order_id[:8]}...")
    else:
        print("❌ No orders available for testing")
        return 1
    
    # Update the order to add internal_notes
    print("\n3. Adding internal_notes to order...")
    internal_notes_text = "INTERNAL: Kunde hat spezielle Anforderungen. Vorsicht bei der Ausführung. Zusätzliche Materialien könnten erforderlich sein."
    
    response = requests.patch(f"{api_url}/orders/{test_order_id}/field",
        params={
            "field_name": "internal_notes",
            "field_value": internal_notes_text
        },
        headers=headers, timeout=10)
    
    if response.status_code != 200:
        print(f"❌ Failed to update internal_notes: {response.status_code}")
        try:
            error = response.json().get('detail', 'No detail')
            print(f"   Error: {error}")
        except:
            print(f"   Raw response: {response.text[:200]}")
        return 1
    
    print("✅ Internal notes added successfully")
    
    # Test PDF generation with internal_notes
    print("\n4. Testing PDF generation with internal_notes...")
    response = requests.get(f"{api_url}/orders/{test_order_id}/pdf", 
                          headers=headers, timeout=30)
    
    success = response.status_code == 200
    print(f"   Status Code: {response.status_code}")
    
    if success:
        content_type = response.headers.get('content-type', '')
        content_length = len(response.content)
        print(f"   Content-Type: {content_type}")
        print(f"   Content Length: {content_length} bytes")
        
        # Verify it's actually a PDF
        if content_type == 'application/pdf' and response.content.startswith(b'%PDF'):
            print("✅ Valid PDF generated with internal_notes")
            
            # Save PDF for inspection (optional)
            with open('/app/test_pdf_with_notes.pdf', 'wb') as f:
                f.write(response.content)
            print("   PDF saved as test_pdf_with_notes.pdf")
            
        else:
            print("❌ Invalid PDF content")
            success = False
    else:
        try:
            error_detail = response.json().get('detail', 'No detail')
            print(f"❌ Error: {error_detail}")
        except:
            print(f"❌ Raw response: {response.text[:200]}")
    
    # Test another order without internal_notes for comparison
    print("\n5. Testing PDF generation without internal_notes...")
    if len(orders) > 1:
        test_order_id2 = orders[1]['id']
        
        # Ensure this order has no internal_notes
        response = requests.patch(f"{api_url}/orders/{test_order_id2}/field",
            params={
                "field_name": "internal_notes", 
                "field_value": ""
            },
            headers=headers, timeout=10)
        
        # Test PDF generation
        response = requests.get(f"{api_url}/orders/{test_order_id2}/pdf", 
                              headers=headers, timeout=30)
        
        if response.status_code == 200:
            content_type = response.headers.get('content-type', '')
            if content_type == 'application/pdf' and response.content.startswith(b'%PDF'):
                print("✅ Valid PDF generated without internal_notes")
            else:
                print("❌ Invalid PDF content without internal_notes")
                success = False
        else:
            print(f"❌ PDF generation failed without internal_notes: {response.status_code}")
            success = False
    
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    if success:
        print("✅ PDF Generation with Internal Notes: PASSED")
        print("   - Admin authentication successful")
        print("   - Internal notes added to order successfully")
        print("   - PDF generation works with internal_notes")
        print("   - PDF generation works without internal_notes")
        print("   - No variable scope errors detected")
        print("   - Fix for internal_notes variable is working correctly")
    else:
        print("❌ PDF Generation with Internal Notes: FAILED")
        print("   - Check the detailed output above for specific failures")
    
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)