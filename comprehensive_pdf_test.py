#!/usr/bin/env python3
"""
Comprehensive test for PDF generation fix verification.
Tests multiple scenarios to ensure the internal_notes fix is working correctly.
"""

import requests
import sys
import json
from datetime import datetime

def test_pdf_generation(api_url, headers, order_id, test_name, expected_success=True):
    """Test PDF generation for a specific order"""
    print(f"\n🔍 Testing: {test_name}")
    print(f"   Order ID: {order_id[:8]}...")
    
    response = requests.get(f"{api_url}/orders/{order_id}/pdf", 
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
            print("   ✅ Valid PDF generated")
            return True
        else:
            print("   ❌ Invalid PDF content")
            return False
    else:
        try:
            error_detail = response.json().get('detail', 'No detail')
            print(f"   ❌ Error: {error_detail}")
        except:
            print(f"   ❌ Raw response: {response.text[:200]}")
        return False

def main():
    """Run comprehensive PDF generation tests"""
    print("🔧 Comprehensive PDF Generation Fix Test")
    print("=" * 70)
    
    backend_url = "https://invoice-craft-14.preview.emergentagent.com"
    api_url = f"{backend_url}/api"
    
    # Login as admin_test
    print("1. Authenticating as admin_test...")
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
    
    print("✅ Authentication successful")
    headers = {'Authorization': f'Bearer {token}'}
    
    # Get all orders
    print("\n2. Retrieving orders...")
    response = requests.get(f"{api_url}/orders", headers=headers, timeout=10)
    
    if response.status_code != 200:
        print(f"❌ Failed to get orders: {response.status_code}")
        return 1
    
    orders = response.json()
    print(f"✅ Retrieved {len(orders)} orders")
    
    if len(orders) < 2:
        print("❌ Need at least 2 orders for comprehensive testing")
        return 1
    
    # Test scenarios
    test_results = []
    
    # Scenario 1: Order with internal_notes
    print("\n3. Testing PDF generation with internal_notes...")
    test_order_1 = orders[0]
    order_id_1 = test_order_1['id']
    
    # Add internal_notes
    internal_notes = "INTERNAL: Spezielle Kundenanforderungen. Zusätzliche Vorsichtsmaßnahmen erforderlich. Material: Kupferrohre 15mm, Dichtungen, Werkzeuge."
    
    response = requests.patch(f"{api_url}/orders/{order_id_1}/field",
        params={
            "field_name": "internal_notes",
            "field_value": internal_notes
        },
        headers=headers, timeout=10)
    
    if response.status_code == 200:
        print("✅ Internal notes added successfully")
        result = test_pdf_generation(api_url, headers, order_id_1, "PDF with internal_notes")
        test_results.append(("PDF with internal_notes", result))
    else:
        print(f"❌ Failed to add internal_notes: {response.status_code}")
        test_results.append(("PDF with internal_notes", False))
    
    # Scenario 2: Order without internal_notes (empty)
    print("\n4. Testing PDF generation without internal_notes (empty)...")
    test_order_2 = orders[1]
    order_id_2 = test_order_2['id']
    
    # Clear internal_notes
    response = requests.patch(f"{api_url}/orders/{order_id_2}/field",
        params={
            "field_name": "internal_notes",
            "field_value": ""
        },
        headers=headers, timeout=10)
    
    if response.status_code == 200:
        print("✅ Internal notes cleared")
        result = test_pdf_generation(api_url, headers, order_id_2, "PDF without internal_notes (empty)")
        test_results.append(("PDF without internal_notes (empty)", result))
    else:
        print(f"❌ Failed to clear internal_notes: {response.status_code}")
        test_results.append(("PDF without internal_notes (empty)", False))
    
    # Scenario 3: Order without internal_notes (null)
    if len(orders) > 2:
        print("\n5. Testing PDF generation without internal_notes (null)...")
        test_order_3 = orders[2]
        order_id_3 = test_order_3['id']
        
        # Set internal_notes to null by not setting it (test existing orders)
        result = test_pdf_generation(api_url, headers, order_id_3, "PDF without internal_notes (existing)")
        test_results.append(("PDF without internal_notes (existing)", result))
    
    # Scenario 4: Order with very long internal_notes
    print("\n6. Testing PDF generation with long internal_notes...")
    long_notes = "INTERNAL: " + "Sehr lange interne Notizen. " * 20 + "Ende der Notizen."
    
    response = requests.patch(f"{api_url}/orders/{order_id_1}/field",
        params={
            "field_name": "internal_notes",
            "field_value": long_notes
        },
        headers=headers, timeout=10)
    
    if response.status_code == 200:
        print("✅ Long internal notes added")
        result = test_pdf_generation(api_url, headers, order_id_1, "PDF with long internal_notes")
        test_results.append(("PDF with long internal_notes", result))
    else:
        print(f"❌ Failed to add long internal_notes: {response.status_code}")
        test_results.append(("PDF with long internal_notes", False))
    
    # Scenario 5: Order with special characters in internal_notes
    print("\n7. Testing PDF generation with special characters in internal_notes...")
    special_notes = "INTERNAL: Spezielle Zeichen: äöüß, €, %, &, <, >, \"quotes\", 'apostrophes', [brackets], {braces}, (parentheses)"
    
    response = requests.patch(f"{api_url}/orders/{order_id_2}/field",
        params={
            "field_name": "internal_notes",
            "field_value": special_notes
        },
        headers=headers, timeout=10)
    
    if response.status_code == 200:
        print("✅ Special character notes added")
        result = test_pdf_generation(api_url, headers, order_id_2, "PDF with special characters")
        test_results.append(("PDF with special characters", result))
    else:
        print(f"❌ Failed to add special character notes: {response.status_code}")
        test_results.append(("PDF with special characters", False))
    
    # Summary
    print("\n" + "=" * 70)
    print("📊 COMPREHENSIVE TEST SUMMARY")
    print("=" * 70)
    
    passed_tests = sum(1 for _, result in test_results if result)
    total_tests = len(test_results)
    
    print(f"Tests Passed: {passed_tests}/{total_tests}")
    print(f"Success Rate: {(passed_tests/total_tests*100):.1f}%")
    print()
    
    for test_name, result in test_results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"  {status}: {test_name}")
    
    print()
    
    if passed_tests == total_tests:
        print("🎉 ALL TESTS PASSED!")
        print("✅ PDF generation fix for internal_notes is working correctly")
        print("✅ No variable scope errors detected")
        print("✅ All scenarios (with/without internal_notes) work properly")
        print("✅ Special characters and long text handled correctly")
        return 0
    else:
        print("❌ SOME TESTS FAILED!")
        print("   The internal_notes fix may not be working correctly in all scenarios")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)