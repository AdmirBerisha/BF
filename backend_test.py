import requests
import sys
import json
import tempfile
import os
from datetime import datetime
from pathlib import Path

class OrderExtractionAPITester:
    def __init__(self, base_url="https://pdxtrakt.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.auth_token = None
        self.test_username = f"testuser_{datetime.now().strftime('%H%M%S')}"
        self.test_password = "TestPass123!"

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

    def test_api_root(self):
        """Test API root endpoint"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            if success:
                data = response.json()
                details += f", Response: {data}"
            self.log_test("API Root Endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("API Root Endpoint", False, str(e))
            return False

    def test_user_registration(self):
        """Test user registration"""
        try:
            response = requests.post(f"{self.api_url}/register", 
                json={
                    "username": self.test_username,
                    "password": self.test_password
                }, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                self.auth_token = data.get('access_token')
                details += f", Token received: {'Yes' if self.auth_token else 'No'}"
                details += f", Token type: {data.get('token_type', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("User Registration", success, details)
            return success
        except Exception as e:
            self.log_test("User Registration", False, str(e))
            return False

    def test_user_login(self):
        """Test user login"""
        try:
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.test_username,
                    "password": self.test_password
                }, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                login_token = data.get('access_token')
                details += f", Token received: {'Yes' if login_token else 'No'}"
                # Use login token for subsequent tests
                if login_token:
                    self.auth_token = login_token
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("User Login", success, details)
            return success
        except Exception as e:
            self.log_test("User Login", False, str(e))
            return False

    def test_get_current_user(self):
        """Test get current user info"""
        try:
            if not self.auth_token:
                self.log_test("Get Current User", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.get(f"{self.api_url}/me", headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                details += f", Username: {data.get('username', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Get Current User", success, details)
            return success
        except Exception as e:
            self.log_test("Get Current User", False, str(e))
            return False

    def test_password_change(self):
        """Test password change functionality"""
        try:
            if not self.auth_token:
                self.log_test("Password Change", False, "No auth token available")
                return False
                
            new_password = "NewTestPass456!"
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.post(f"{self.api_url}/change-password", 
                json={
                    "old_password": self.test_password,
                    "new_password": new_password
                }, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                details += f", Message: {data.get('message', 'N/A')}"
                # Update password for future tests
                self.test_password = new_password
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Password Change", success, details)
            return success
        except Exception as e:
            self.log_test("Password Change", False, str(e))
            return False

    def test_login_with_new_password(self):
        """Test login with new password after password change"""
        try:
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.test_username,
                    "password": self.test_password
                }, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                new_token = data.get('access_token')
                details += f", New token received: {'Yes' if new_token else 'No'}"
                if new_token:
                    self.auth_token = new_token
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Login with New Password", success, details)
            return success
        except Exception as e:
            self.log_test("Login with New Password", False, str(e))
            return False

    def test_unauthorized_access(self):
        """Test that protected endpoints require authentication"""
        try:
            # Test without token
            response = requests.get(f"{self.api_url}/orders", timeout=10)
            success = response.status_code == 401
            details = f"Status: {response.status_code}"
            
            if success:
                details += ", Correctly rejected unauthorized request"
            else:
                details += ", Should have returned 401 for unauthorized request"
            
            self.log_test("Unauthorized Access Protection", success, details)
            return success
        except Exception as e:
            self.log_test("Unauthorized Access Protection", False, str(e))
            return False

    def test_get_orders_empty(self):
        """Test getting orders when database is empty (with auth)"""
        try:
            if not self.auth_token:
                self.log_test("Get Orders (Empty)", False, "No auth token available")
                return False, []
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            if success:
                orders = response.json()
                details += f", Orders count: {len(orders)}"
            self.log_test("Get Orders (Empty)", success, details)
            return success, response.json() if success else []
        except Exception as e:
            self.log_test("Get Orders (Empty)", False, str(e))
            return False, []

    def create_test_pdf(self):
        """Create a simple test PDF file"""
        try:
            # Create a simple PDF content (this is a minimal PDF structure)
            pdf_content = b"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj

2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj

3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj

4 0 obj
<<
/Length 44
>>
stream
BT
/F1 12 Tf
72 720 Td
(Order #12345 - Test Property) Tj
ET
endstream
endobj

xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000206 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
299
%%EOF"""
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
                temp_file.write(pdf_content)
                return temp_file.name
        except Exception as e:
            print(f"Error creating test PDF: {e}")
            return None

    def test_extract_order_invalid_file(self):
        """Test extract order with non-PDF/EML file (with auth)"""
        try:
            if not self.auth_token:
                self.log_test("Extract Order (Invalid File Type)", False, "No auth token available")
                return False
                
            # Create a text file instead of PDF/EML
            with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as temp_file:
                temp_file.write(b"This is not a PDF or EML file")
                temp_file_path = temp_file.name

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            with open(temp_file_path, 'rb') as f:
                files = {'file': ('test.txt', f, 'text/plain')}
                response = requests.post(f"{self.api_url}/extract-order", files=files, headers=headers, timeout=30)
            
            # Should return 400 for non-PDF/EML files
            success = response.status_code == 400
            details = f"Status: {response.status_code}"
            if response.status_code == 400:
                try:
                    details += f", Error: {response.json().get('detail', 'No detail')}"
                except:
                    details += ", Error parsing response"
            
            os.unlink(temp_file_path)
            self.log_test("Extract Order (Invalid File Type)", success, details)
            return success
        except Exception as e:
            self.log_test("Extract Order (Invalid File Type)", False, str(e))
            return False

    def test_extract_order_valid_pdf(self):
        """Test extract order with valid PDF file (with auth)"""
        try:
            if not self.auth_token:
                self.log_test("Extract Order (Valid PDF)", False, "No auth token available")
                return False, None
                
            pdf_path = self.create_test_pdf()
            if not pdf_path:
                self.log_test("Extract Order (Valid PDF)", False, "Could not create test PDF")
                return False, None

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            with open(pdf_path, 'rb') as f:
                files = {'file': ('test_order.pdf', f, 'application/pdf')}
                response = requests.post(f"{self.api_url}/extract-order", files=files, headers=headers, timeout=60)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            order_data = None
            
            if success:
                order_data = response.json()
                details += f", Order ID: {order_data.get('id', 'N/A')}"
                details += f", Internal Ref: {order_data.get('internal_reference', 'N/A')}"
                details += f", Date Received: {order_data.get('date_received', 'N/A')}"
                details += f", Filename: {order_data.get('filename', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            os.unlink(pdf_path)
            self.log_test("Extract Order (Valid PDF)", success, details)
            return success, order_data
        except Exception as e:
            self.log_test("Extract Order (Valid PDF)", False, str(e))
            return False, None

    def create_test_eml(self):
        """Create a simple test EML file"""
        try:
            eml_content = """From: customer@example.com
To: craftsman@example.com
Subject: Job Order - Property Maintenance
Date: Mon, 1 Jan 2024 10:00:00 +0000
Content-Type: text/plain; charset=utf-8

Dear Craftsman,

I need maintenance work done at the following property:

Property: 123 Main Street, Apartment 4B
Location: Downtown District
Contact: John Smith (555-123-4567)
Job Description: Fix leaking faucet in kitchen and replace broken tiles in bathroom
Billing Address: 123 Main Street, Apt 4B, City, State 12345
Total Budget: $500
Order Number: ORD-2024-001

Please confirm receipt and provide timeline.

Best regards,
Customer
"""
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".eml") as temp_file:
                temp_file.write(eml_content.encode('utf-8'))
                return temp_file.name
        except Exception as e:
            print(f"Error creating test EML: {e}")
            return None

    def test_extract_order_valid_eml(self):
        """Test extract order with valid EML file (with auth)"""
        try:
            if not self.auth_token:
                self.log_test("Extract Order (Valid EML)", False, "No auth token available")
                return False, None
                
            eml_path = self.create_test_eml()
            if not eml_path:
                self.log_test("Extract Order (Valid EML)", False, "Could not create test EML")
                return False, None

            headers = {'Authorization': f'Bearer {self.auth_token}'}
            with open(eml_path, 'rb') as f:
                files = {'file': ('test_order.eml', f, 'message/rfc822')}
                response = requests.post(f"{self.api_url}/extract-order", files=files, headers=headers, timeout=60)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            order_data = None
            
            if success:
                order_data = response.json()
                details += f", Order ID: {order_data.get('id', 'N/A')}"
                details += f", Internal Ref: {order_data.get('internal_reference', 'N/A')}"
                details += f", Date Received: {order_data.get('date_received', 'N/A')}"
                details += f", Filename: {order_data.get('filename', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            os.unlink(eml_path)
            self.log_test("Extract Order (Valid EML)", success, details)
            return success, order_data
        except Exception as e:
            self.log_test("Extract Order (Valid EML)", False, str(e))
            return False, None

    def test_get_orders_with_data(self):
        """Test getting orders after adding data (with auth)"""
        try:
            if not self.auth_token:
                self.log_test("Get Orders (With Data)", False, "No auth token available")
                return False, []
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            orders = []
            
            if success:
                orders = response.json()
                details += f", Orders count: {len(orders)}"
                if orders:
                    details += f", First order ID: {orders[0].get('id', 'N/A')}"
                    details += f", Internal Ref: {orders[0].get('internal_reference', 'N/A')}"
            
            self.log_test("Get Orders (With Data)", success, details)
            return success, orders
        except Exception as e:
            self.log_test("Get Orders (With Data)", False, str(e))
            return False, []

    def test_delete_order(self, order_id):
        """Test deleting an order (with auth)"""
        try:
            if not self.auth_token:
                self.log_test(f"Delete Order ({order_id[:8]}...)", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.delete(f"{self.api_url}/orders/{order_id}", headers=headers, timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                result = response.json()
                details += f", Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test(f"Delete Order ({order_id[:8]}...)", success, details)
            return success
        except Exception as e:
            self.log_test(f"Delete Order ({order_id[:8]}...)", False, str(e))
            return False

    def test_delete_nonexistent_order(self):
        """Test deleting a non-existent order (with auth)"""
        try:
            if not self.auth_token:
                self.log_test("Delete Non-existent Order", False, "No auth token available")
                return False
                
            fake_id = "nonexistent-order-id"
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.delete(f"{self.api_url}/orders/{fake_id}", headers=headers, timeout=10)
            success = response.status_code == 404
            details = f"Status: {response.status_code}"
            
            if response.status_code == 404:
                details += ", Correctly returned 404 for non-existent order"
            
            self.log_test("Delete Non-existent Order", success, details)
            return success
        except Exception as e:
            self.log_test("Delete Non-existent Order", False, str(e))
            return False

    # ===== STATUS AND RAPPORT SYSTEM TESTS =====
    
    def test_add_report_to_order(self, order_id):
        """Test adding a rapport entry to an order"""
        try:
            if not self.auth_token:
                self.log_test("Add Report to Order", False, "No auth token available")
                return False, None
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            report_data = {
                "date": "2024-01-15",
                "time": "14:30",
                "work_performed": "Reparatur der Wasserleitungen im Badezimmer durchgeführt",
                "hours_spent": 3.5
            }
            
            response = requests.post(f"{self.api_url}/orders/{order_id}/reports", 
                                   json=report_data, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            report_id = None
            
            if success:
                result = response.json()
                report_id = result.get('report_id')
                details += f", Report ID: {report_id}, Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Add Report to Order", success, details)
            return success, report_id
        except Exception as e:
            self.log_test("Add Report to Order", False, str(e))
            return False, None

    def test_update_report(self, order_id, report_id):
        """Test updating a rapport entry"""
        try:
            if not self.auth_token:
                self.log_test("Update Report", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            updated_report_data = {
                "date": "2024-01-15",
                "time": "15:00",
                "work_performed": "Reparatur der Wasserleitungen im Badezimmer abgeschlossen und getestet",
                "hours_spent": 4.0
            }
            
            response = requests.put(f"{self.api_url}/orders/{order_id}/reports/{report_id}", 
                                  json=updated_report_data, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                result = response.json()
                details += f", Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Update Report", success, details)
            return success
        except Exception as e:
            self.log_test("Update Report", False, str(e))
            return False

    def test_add_material_to_order(self, order_id):
        """Test adding material to an order"""
        try:
            if not self.auth_token:
                self.log_test("Add Material to Order", False, "No auth token available")
                return False, None
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            material_data = {
                "material": "Kupferrohr 15mm",
                "quantity": 5.0,
                "unit": "Meter"
            }
            
            response = requests.post(f"{self.api_url}/orders/{order_id}/materials", 
                                   json=material_data, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            material_id = None
            
            if success:
                result = response.json()
                material_id = result.get('material_id')
                details += f", Material ID: {material_id}, Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Add Material to Order", success, details)
            return success, material_id
        except Exception as e:
            self.log_test("Add Material to Order", False, str(e))
            return False, None

    def test_update_material(self, order_id, material_id):
        """Test updating material"""
        try:
            if not self.auth_token:
                self.log_test("Update Material", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            updated_material_data = {
                "material": "Kupferrohr 15mm (verstärkt)",
                "quantity": 6.0,
                "unit": "Meter"
            }
            
            response = requests.put(f"{self.api_url}/orders/{order_id}/materials/{material_id}", 
                                  json=updated_material_data, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                result = response.json()
                details += f", Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Update Material", success, details)
            return success
        except Exception as e:
            self.log_test("Update Material", False, str(e))
            return False

    def test_update_order_status(self, order_id, status):
        """Test updating order status"""
        try:
            if not self.auth_token:
                self.log_test(f"Update Order Status to {status}", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.put(f"{self.api_url}/orders/{order_id}/status", 
                                  params={"status": status}, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                result = response.json()
                details += f", Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test(f"Update Order Status to {status}", success, details)
            return success
        except Exception as e:
            self.log_test(f"Update Order Status to {status}", False, str(e))
            return False

    def test_invalid_status_update(self, order_id):
        """Test updating order status with invalid value"""
        try:
            if not self.auth_token:
                self.log_test("Invalid Status Update", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.put(f"{self.api_url}/orders/{order_id}/status", 
                                  params={"status": "invalid_status"}, headers=headers, timeout=10)
            
            success = response.status_code == 400
            details = f"Status: {response.status_code}"
            
            if success:
                details += ", Correctly rejected invalid status"
            else:
                details += ", Should have returned 400 for invalid status"
            
            self.log_test("Invalid Status Update", success, details)
            return success
        except Exception as e:
            self.log_test("Invalid Status Update", False, str(e))
            return False

    def test_verify_order_with_reports(self, order_id):
        """Test getting order to verify reports and materials were added"""
        try:
            if not self.auth_token:
                self.log_test("Verify Order with Reports", False, "No auth token available")
                return False, None
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            order_data = None
            
            if success:
                orders = response.json()
                # Find our specific order
                order_data = next((order for order in orders if order.get('id') == order_id), None)
                if order_data:
                    reports_count = len(order_data.get('reports', []))
                    materials_count = len(order_data.get('materials', []))
                    current_status = order_data.get('status', 'unknown')
                    details += f", Reports: {reports_count}, Materials: {materials_count}, Status: {current_status}"
                else:
                    details += ", Order not found in response"
                    success = False
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Verify Order with Reports", success, details)
            return success, order_data
        except Exception as e:
            self.log_test("Verify Order with Reports", False, str(e))
            return False, None

    def test_automatic_status_transitions(self, order_id):
        """Test automatic status transitions based on rapport data"""
        try:
            if not self.auth_token:
                self.log_test("Automatic Status Transitions", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Clear all existing reports first
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            if response.status_code == 200:
                orders = response.json()
                order = next((o for o in orders if o.get('id') == order_id), None)
                if order:
                    # Delete existing reports
                    for report in order.get('reports', []):
                        requests.delete(f"{self.api_url}/orders/{order_id}/reports/{report['id']}", 
                                      headers=headers, timeout=10)
            
            # First, set order to "offen" status
            requests.put(f"{self.api_url}/orders/{order_id}/status", 
                        params={"status": "offen"}, headers=headers, timeout=10)
            
            # Use a future date to avoid immediate transition to in_bearbeitung
            from datetime import datetime, timedelta
            future_date = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
            
            # Add a report with ONLY date and time (no work_performed) - should trigger offen -> terminiert
            report_data = {
                "date": future_date,
                "time": "09:00"
                # Explicitly not including work_performed or hours_spent
            }
            
            response = requests.post(f"{self.api_url}/orders/{order_id}/reports", 
                                   json=report_data, headers=headers, timeout=10)
            
            if response.status_code != 200:
                self.log_test("Automatic Status Transitions", False, "Failed to add scheduled report")
                return False
            
            # Check if status changed to "terminiert"
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            if response.status_code != 200:
                self.log_test("Automatic Status Transitions", False, "Failed to get order data after schedule")
                return False
            
            orders = response.json()
            order_data = next((o for o in orders if o.get('id') == order_id), None)
            if not order_data:
                self.log_test("Automatic Status Transitions", False, "Order not found after schedule")
                return False
            
            status_after_schedule = order_data.get('status')
            
            # Now add work performed (should trigger terminiert -> in_bearbeitung)
            work_report_data = {
                "date": future_date,
                "time": "10:00",
                "work_performed": "Beginn der Arbeiten - Materialien vorbereitet",
                "hours_spent": 0.5
            }
            
            response = requests.post(f"{self.api_url}/orders/{order_id}/reports", 
                                   json=work_report_data, headers=headers, timeout=10)
            
            if response.status_code != 200:
                self.log_test("Automatic Status Transitions", False, "Failed to add work report")
                return False
            
            # Check final status
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=10)
            if response.status_code != 200:
                self.log_test("Automatic Status Transitions", False, "Failed to get final order data")
                return False
            
            orders = response.json()
            final_order_data = next((o for o in orders if o.get('id') == order_id), None)
            if not final_order_data:
                self.log_test("Automatic Status Transitions", False, "Order not found in final check")
                return False
            
            final_status = final_order_data.get('status')
            
            # Verify transitions
            success = (status_after_schedule == "terminiert" and final_status == "in_bearbeitung")
            details = f"Status progression: offen -> {status_after_schedule} -> {final_status}"
            details += f" (Future date: {future_date})"
            
            if success:
                details += " ✅ Correct automatic transitions"
            else:
                details += " ❌ Incorrect transitions"
                # Add debug info
                reports = final_order_data.get('reports', [])
                details += f" | Reports: {len(reports)}"
                for i, r in enumerate(reports):
                    details += f" | R{i}: date={r.get('date')}, work={bool(r.get('work_performed'))}"
            
            self.log_test("Automatic Status Transitions", success, details)
            return success
        except Exception as e:
            self.log_test("Automatic Status Transitions", False, str(e))
            return False

    def test_pdf_generation_with_rapport(self, order_id):
        """Test PDF generation for order with rapport data"""
        try:
            if not self.auth_token:
                self.log_test("PDF Generation with Rapport", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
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
                else:
                    success = False
                    details += ", Invalid PDF content"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("PDF Generation with Rapport", success, details)
            return success
        except Exception as e:
            self.log_test("PDF Generation with Rapport", False, str(e))
            return False

    def test_pdf_generation_without_rapport(self, order_id):
        """Test PDF generation for order without rapport data"""
        try:
            if not self.auth_token:
                self.log_test("PDF Generation without Rapport", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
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
                    details += ", Valid PDF content (empty template)"
                else:
                    success = False
                    details += ", Invalid PDF content"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("PDF Generation without Rapport", success, details)
            return success
        except Exception as e:
            self.log_test("PDF Generation without Rapport", False, str(e))
            return False

    def test_delete_report(self, order_id, report_id):
        """Test deleting a rapport entry"""
        try:
            if not self.auth_token:
                self.log_test("Delete Report", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.delete(f"{self.api_url}/orders/{order_id}/reports/{report_id}", 
                                     headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                result = response.json()
                details += f", Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Delete Report", success, details)
            return success
        except Exception as e:
            self.log_test("Delete Report", False, str(e))
            return False

    def test_delete_material(self, order_id, material_id):
        """Test deleting material"""
        try:
            if not self.auth_token:
                self.log_test("Delete Material", False, "No auth token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            response = requests.delete(f"{self.api_url}/orders/{order_id}/materials/{material_id}", 
                                     headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                result = response.json()
                details += f", Message: {result.get('message', 'N/A')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Delete Material", success, details)
            return success
        except Exception as e:
            self.log_test("Delete Material", False, str(e))
            return False

    def run_all_tests(self):
        """Run all API tests"""
        print(f"🚀 Starting API tests for {self.base_url}")
        print("=" * 60)
        
        # Test 1: API Root
        if not self.test_api_root():
            print("❌ API Root failed - stopping tests")
            return self.get_summary()
        
        # Test 2: Unauthorized access protection
        self.test_unauthorized_access()
        
        # Test 3: User registration
        if not self.test_user_registration():
            print("❌ User registration failed - stopping tests")
            return self.get_summary()
        
        # Test 4: Get current user info
        self.test_get_current_user()
        
        # Test 5: User login
        self.test_user_login()
        
        # Test 6: Password change
        self.test_password_change()
        
        # Test 7: Login with new password
        self.test_login_with_new_password()
        
        # Test 8: Get orders (empty)
        self.test_get_orders_empty()
        
        # Test 9: Invalid file upload
        self.test_extract_order_invalid_file()
        
        # Test 10: Valid PDF upload
        success, pdf_order_data = self.test_extract_order_valid_pdf()
        pdf_order_id = None
        if success and pdf_order_data:
            pdf_order_id = pdf_order_data.get('id')
        
        # Test 11: Valid EML upload
        success, eml_order_data = self.test_extract_order_valid_eml()
        eml_order_id = None
        if success and eml_order_data:
            eml_order_id = eml_order_data.get('id')
        
        # Test 12: Get orders (with data)
        if pdf_order_id or eml_order_id:
            self.test_get_orders_with_data()
        
        # ===== STATUS AND RAPPORT SYSTEM TESTS =====
        print("\n🔧 Testing Status and Rapport System...")
        
        # Use the first available order for rapport testing
        test_order_id = pdf_order_id or eml_order_id
        
        if test_order_id:
            # Test PDF generation without rapport data first
            self.test_pdf_generation_without_rapport(test_order_id)
            
            # Test adding reports
            success, report_id = self.test_add_report_to_order(test_order_id)
            
            # Test updating reports
            if success and report_id:
                self.test_update_report(test_order_id, report_id)
            
            # Test adding materials
            success, material_id = self.test_add_material_to_order(test_order_id)
            
            # Test updating materials
            if success and material_id:
                self.test_update_material(test_order_id, material_id)
            
            # Test status updates
            valid_statuses = ["offen", "terminiert", "in_bearbeitung", "erledigt"]
            for status in valid_statuses:
                self.test_update_order_status(test_order_id, status)
            
            # Test invalid status
            self.test_invalid_status_update(test_order_id)
            
            # Test automatic status transitions
            self.test_automatic_status_transitions(test_order_id)
            
            # Test PDF generation with rapport data
            self.test_pdf_generation_with_rapport(test_order_id)
            
            # Test deleting reports and materials
            if report_id:
                self.test_delete_report(test_order_id, report_id)
            if material_id:
                self.test_delete_material(test_order_id, material_id)
        else:
            print("⚠️  No orders available for Status and Rapport System testing")
        
        # Test 13: Delete PDF order
        if pdf_order_id:
            self.test_delete_order(pdf_order_id)
        
        # Test 14: Delete EML order
        if eml_order_id:
            self.test_delete_order(eml_order_id)
        
        # Test 15: Delete non-existent order
        self.test_delete_nonexistent_order()
        
        return self.get_summary()

    def get_summary(self):
        """Get test summary"""
        print("\n" + "=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("❌ Some tests failed")
            failed_tests = [r for r in self.test_results if not r['success']]
            print("\nFailed tests:")
            for test in failed_tests:
                print(f"  - {test['test']}: {test['details']}")
            return False

def main():
    """Main test function"""
    tester = OrderExtractionAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())