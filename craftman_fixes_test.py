import requests
import json
from datetime import datetime

class CraftmanFixesTester:
    def __init__(self):
        # Use the backend URL from frontend .env
        self.base_url = "https://invoice-craft-14.preview.emergentagent.com"
        self.api_url = f"{self.base_url}/api"
        self.admin_username = "admin_test"
        self.admin_password = "Admin@123"
        self.auth_token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def login_admin(self):
        """Login as admin_test user"""
        try:
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.admin_username,
                    "password": self.admin_password
                }, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.auth_token = data.get('access_token')
                self.log_test("Admin Login", True, f"Token received, role: admin")
                return True
            else:
                error_detail = response.json().get('detail', 'Unknown error') if response.text else f"HTTP {response.status_code}"
                self.log_test("Admin Login", False, error_detail)
                return False
        except Exception as e:
            self.log_test("Admin Login", False, str(e))
            return False

    def test_material_sorting_in_orders(self):
        """Test that materials are sorted with BF99999 (Fix-Material) at the bottom"""
        try:
            if not self.auth_token:
                self.log_test("Material Sorting Test", False, "No auth token available")
                return False

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            
            if response.status_code != 200:
                self.log_test("Material Sorting Test", False, f"Failed to get orders: {response.status_code}")
                return False

            orders = response.json()
            
            # Find orders with materials
            orders_with_materials = [order for order in orders if order.get('materials') and len(order.get('materials', [])) > 1]
            
            if not orders_with_materials:
                self.log_test("Material Sorting Test", False, "No orders found with multiple materials to test sorting")
                return False

            sorting_correct = True
            details_list = []
            
            for order in orders_with_materials[:3]:  # Test first 3 orders with materials
                materials = order.get('materials', [])
                order_ref = order.get('internal_reference', 'Unknown')
                
                # Check if BF99999 materials are at the end
                bf99999_positions = []
                for i, material in enumerate(materials):
                    if material.get('article_number') == 'BF99999':
                        bf99999_positions.append(i)
                
                if bf99999_positions:
                    # All BF99999 materials should be at the end
                    expected_positions = list(range(len(materials) - len(bf99999_positions), len(materials)))
                    if bf99999_positions != expected_positions:
                        sorting_correct = False
                        details_list.append(f"Order {order_ref}: BF99999 at positions {bf99999_positions}, expected at end")
                    else:
                        details_list.append(f"Order {order_ref}: BF99999 correctly at end ({len(bf99999_positions)} items)")
                else:
                    details_list.append(f"Order {order_ref}: No BF99999 materials found")

            details = " | ".join(details_list)
            self.log_test("Material Sorting Test", sorting_correct, details)
            return sorting_correct

        except Exception as e:
            self.log_test("Material Sorting Test", False, str(e))
            return False

    def test_default_material_addition(self):
        """Test that new manual orders automatically get default material Klein- und Reinigungsmaterial"""
        try:
            if not self.auth_token:
                self.log_test("Default Material Addition Test", False, "No auth token available")
                return False

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Create a manual order
            order_data = {
                "internal_reference": f"TEST-{datetime.now().strftime('%H%M%S')}",
                "date_received": datetime.now().isoformat(),
                "client": "Test Client for Material Check",
                "property_name": "Test Property",
                "location": "Test Location",
                "job_description": "Test job for default material verification"
            }
            
            response = requests.post(f"{self.api_url}/orders/manual", 
                                   json=order_data, headers=headers, timeout=10)
            
            if response.status_code != 200:
                error_detail = response.json().get('detail', 'Unknown error') if response.text else f"HTTP {response.status_code}"
                self.log_test("Default Material Addition Test", False, f"Failed to create order: {error_detail}")
                return False

            created_order = response.json()
            order_id = created_order.get('id')
            
            # Get the created order to check materials
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            if response.status_code != 200:
                self.log_test("Default Material Addition Test", False, "Failed to retrieve orders after creation")
                return False

            orders = response.json()
            test_order = next((order for order in orders if order.get('id') == order_id), None)
            
            if not test_order:
                self.log_test("Default Material Addition Test", False, "Created order not found in orders list")
                return False

            materials = test_order.get('materials', [])
            
            # Check if default material exists
            default_material = next((mat for mat in materials if mat.get('article_number') == 'BF99999'), None)
            
            if default_material:
                material_name = default_material.get('material', '')
                expected_name = "Klein- und Reinigungsmaterial"
                name_matches = material_name == expected_name
                
                details = f"Order {test_order.get('internal_reference')}: Found BF99999 material '{material_name}'"
                if name_matches:
                    details += " ✅ Correct name"
                else:
                    details += f" ❌ Expected '{expected_name}'"
                
                # Clean up - delete the test order
                requests.delete(f"{self.api_url}/orders/{order_id}", headers=headers, timeout=10)
                
                self.log_test("Default Material Addition Test", name_matches, details)
                return name_matches
            else:
                # Clean up - delete the test order
                requests.delete(f"{self.api_url}/orders/{order_id}", headers=headers, timeout=10)
                
                self.log_test("Default Material Addition Test", False, f"No BF99999 default material found in new order. Materials: {len(materials)}")
                return False

        except Exception as e:
            self.log_test("Default Material Addition Test", False, str(e))
            return False

    def test_pdf_generation_active_status(self):
        """Test PDF generation for orders with active status (offen, terminiert, in_bearbeitung)"""
        try:
            if not self.auth_token:
                self.log_test("PDF Generation Active Status Test", False, "No auth token available")
                return False

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Get orders
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            if response.status_code != 200:
                self.log_test("PDF Generation Active Status Test", False, "Failed to get orders")
                return False

            orders = response.json()
            
            # Find or create an order with active status and reports
            active_statuses = ['offen', 'terminiert', 'in_bearbeitung']
            test_order = None
            
            # Look for existing order with active status and reports
            for order in orders:
                if (order.get('status') in active_statuses and 
                    order.get('reports') and len(order.get('reports', [])) > 0):
                    test_order = order
                    break
            
            # If no suitable order found, create one and add a report
            if not test_order:
                # Create a test order
                order_data = {
                    "internal_reference": f"PDF-TEST-{datetime.now().strftime('%H%M%S')}",
                    "date_received": datetime.now().isoformat(),
                    "client": "PDF Test Client",
                    "property_name": "PDF Test Property",
                    "job_description": "Test job for PDF generation"
                }
                
                response = requests.post(f"{self.api_url}/orders/manual", 
                                       json=order_data, headers=headers, timeout=10)
                if response.status_code != 200:
                    self.log_test("PDF Generation Active Status Test", False, "Failed to create test order")
                    return False
                
                test_order = response.json()
                order_id = test_order.get('id')
                
                # Add a report with hours
                report_data = {
                    "date": "2024-01-15",
                    "time": "10:00",
                    "work_performed": "Test work for PDF generation",
                    "hours_spent": 2.5
                }
                
                response = requests.post(f"{self.api_url}/orders/{order_id}/reports", 
                                       json=report_data, headers=headers, timeout=10)
                if response.status_code != 200:
                    self.log_test("PDF Generation Active Status Test", False, "Failed to add report to test order")
                    return False
                
                # Set status to in_bearbeitung (active status)
                response = requests.put(f"{self.api_url}/orders/{order_id}/status", 
                                      params={"status": "in_bearbeitung"}, headers=headers, timeout=10)
            else:
                order_id = test_order.get('id')
            
            # Test PDF generation
            response = requests.get(f"{self.api_url}/orders/{order_id}/pdf", 
                                  headers=headers, timeout=30)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                content_type = response.headers.get('content-type', '')
                content_length = len(response.content)
                details += f", Content-Type: {content_type}, Size: {content_length} bytes"
                
                # Verify it's actually a PDF
                if content_type == 'application/pdf' and response.content.startswith(b'%PDF'):
                    details += ", Valid PDF content"
                    order_status = test_order.get('status', 'unknown')
                    details += f", Order status: {order_status}"
                else:
                    success = False
                    details += ", Invalid PDF content"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            # Clean up if we created a test order
            if test_order and test_order.get('internal_reference', '').startswith('PDF-TEST-'):
                requests.delete(f"{self.api_url}/orders/{order_id}", headers=headers, timeout=10)
            
            self.log_test("PDF Generation Active Status Test", success, details)
            return success

        except Exception as e:
            self.log_test("PDF Generation Active Status Test", False, str(e))
            return False

    def test_pdf_generation_billing_status(self):
        """Test PDF generation for orders with billing status (erledigt)"""
        try:
            if not self.auth_token:
                self.log_test("PDF Generation Billing Status Test", False, "No auth token available")
                return False

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Get orders
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            if response.status_code != 200:
                self.log_test("PDF Generation Billing Status Test", False, "Failed to get orders")
                return False

            orders = response.json()
            
            # Find or create an order with erledigt status and reports
            test_order = None
            
            # Look for existing order with erledigt status and reports
            for order in orders:
                if (order.get('status') == 'erledigt' and 
                    order.get('reports') and len(order.get('reports', [])) > 0):
                    test_order = order
                    break
            
            # If no suitable order found, create one
            if not test_order:
                # Create a test order
                order_data = {
                    "internal_reference": f"PDF-BILL-{datetime.now().strftime('%H%M%S')}",
                    "date_received": datetime.now().isoformat(),
                    "client": "PDF Billing Test Client",
                    "property_name": "PDF Billing Test Property",
                    "job_description": "Test job for PDF billing generation"
                }
                
                response = requests.post(f"{self.api_url}/orders/manual", 
                                       json=order_data, headers=headers, timeout=10)
                if response.status_code != 200:
                    self.log_test("PDF Generation Billing Status Test", False, "Failed to create test order")
                    return False
                
                test_order = response.json()
                order_id = test_order.get('id')
                
                # Add a report with hours
                report_data = {
                    "date": "2024-01-15",
                    "time": "14:00",
                    "work_performed": "Completed work for billing PDF test",
                    "hours_spent": 4.0
                }
                
                response = requests.post(f"{self.api_url}/orders/{order_id}/reports", 
                                       json=report_data, headers=headers, timeout=10)
                if response.status_code != 200:
                    self.log_test("PDF Generation Billing Status Test", False, "Failed to add report to test order")
                    return False
                
                # Set status to erledigt (billing status)
                response = requests.put(f"{self.api_url}/orders/{order_id}/status", 
                                      params={"status": "erledigt"}, headers=headers, timeout=10)
            else:
                order_id = test_order.get('id')
            
            # Test PDF generation
            response = requests.get(f"{self.api_url}/orders/{order_id}/pdf", 
                                  headers=headers, timeout=30)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                content_type = response.headers.get('content-type', '')
                content_length = len(response.content)
                details += f", Content-Type: {content_type}, Size: {content_length} bytes"
                
                # Verify it's actually a PDF
                if content_type == 'application/pdf' and response.content.startswith(b'%PDF'):
                    details += ", Valid PDF content"
                    order_status = test_order.get('status', 'unknown')
                    details += f", Order status: {order_status}"
                else:
                    success = False
                    details += ", Invalid PDF content"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            # Clean up if we created a test order
            if test_order and test_order.get('internal_reference', '').startswith('PDF-BILL-'):
                requests.delete(f"{self.api_url}/orders/{order_id}", headers=headers, timeout=10)
            
            self.log_test("PDF Generation Billing Status Test", success, details)
            return success

        except Exception as e:
            self.log_test("PDF Generation Billing Status Test", False, str(e))
            return False

    def run_all_tests(self):
        """Run all Craftman fixes tests"""
        print("🔧 Starting Craftman Application Fixes Testing...")
        print(f"Backend URL: {self.base_url}")
        print(f"API URL: {self.api_url}")
        print("-" * 60)
        
        # Login first
        if not self.login_admin():
            print("❌ Cannot proceed without admin authentication")
            return False
        
        # Run all tests
        tests = [
            self.test_material_sorting_in_orders,
            self.test_default_material_addition,
            self.test_pdf_generation_active_status,
            self.test_pdf_generation_billing_status
        ]
        
        for test in tests:
            test()
            print()  # Add spacing between tests
        
        # Summary
        print("-" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All Craftman fixes are working correctly!")
            return True
        else:
            print("⚠️  Some tests failed. Check the details above.")
            return False

if __name__ == "__main__":
    tester = CraftmanFixesTester()
    success = tester.run_all_tests()
    exit(0 if success else 1)