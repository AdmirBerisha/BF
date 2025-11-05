import requests
import sys
import json
from datetime import datetime

class OwnerDashboardTester:
    def __init__(self, base_url="https://invoice-craft-14.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.owner_token = None
        self.admin_token = None
        
        # Owner credentials from review request
        self.owner_username = "craftman_owner_2025"
        self.owner_password = "Cm@2025!Sys#Secure$789"
        
        # Admin credentials for access control test
        self.admin_username = "admin_test"
        self.admin_password = "Admin@123"
        
        # Store created tenant ID for cleanup
        self.created_tenant_id = None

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

    def test_owner_login(self):
        """Test Owner Login with provided credentials"""
        try:
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.owner_username,
                    "password": self.owner_password
                }, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                self.owner_token = data.get('access_token')
                details += f", Token received: {'Yes' if self.owner_token else 'No'}"
                
                # Decode JWT to verify owner claims (basic check without full JWT library)
                if self.owner_token:
                    try:
                        import base64
                        # Split JWT and decode payload (basic check)
                        parts = self.owner_token.split('.')
                        if len(parts) >= 2:
                            # Add padding if needed
                            payload = parts[1]
                            payload += '=' * (4 - len(payload) % 4)
                            decoded = base64.b64decode(payload)
                            token_data = json.loads(decoded)
                            
                            is_owner = token_data.get('is_owner', False)
                            role = token_data.get('role', '')
                            tenant_id = token_data.get('tenant_id')
                            
                            details += f", is_owner: {is_owner}, role: {role}, tenant_id: {tenant_id}"
                            
                            # Verify owner claims
                            if not is_owner or role != 'owner' or tenant_id is not None:
                                success = False
                                details += " - Invalid owner claims in JWT"
                    except Exception as e:
                        details += f" - JWT decode error: {str(e)}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Owner Login Test", success, details)
            return success
        except Exception as e:
            self.log_test("Owner Login Test", False, str(e))
            return False

    def test_dashboard_overview(self):
        """Test Dashboard Overview endpoint"""
        try:
            if not self.owner_token:
                self.log_test("Dashboard Overview Test", False, "No owner token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            response = requests.get(f"{self.api_url}/owner/dashboard/overview", 
                                  headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                # Verify expected fields
                expected_fields = ['total_tenants', 'active_tenants', 'total_users', 'total_orders', 
                                 'subscription_stats', 'status_stats']
                
                missing_fields = [field for field in expected_fields if field not in data]
                if missing_fields:
                    success = False
                    details += f", Missing fields: {missing_fields}"
                else:
                    details += f", total_tenants: {data.get('total_tenants')}"
                    details += f", active_tenants: {data.get('active_tenants')}"
                    details += f", total_users: {data.get('total_users')}"
                    details += f", total_orders: {data.get('total_orders')}"
                    
                    # Check subscription_stats and status_stats are objects
                    if not isinstance(data.get('subscription_stats'), dict):
                        success = False
                        details += ", subscription_stats not an object"
                    if not isinstance(data.get('status_stats'), dict):
                        success = False
                        details += ", status_stats not an object"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Dashboard Overview Test", success, details)
            return success
        except Exception as e:
            self.log_test("Dashboard Overview Test", False, str(e))
            return False

    def test_get_all_tenants(self):
        """Test Get All Tenants endpoint"""
        try:
            if not self.owner_token:
                self.log_test("Get All Tenants Test", False, "No owner token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            response = requests.get(f"{self.api_url}/owner/tenants", 
                                  headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                tenants = response.json()
                details += f", Tenants count: {len(tenants)}"
                
                # Check if "Test Firma GmbH" exists
                test_firma_found = any(tenant.get('name') == 'Test Firma GmbH' for tenant in tenants)
                if test_firma_found:
                    details += ", 'Test Firma GmbH' found"
                else:
                    details += ", 'Test Firma GmbH' not found"
                
                # Verify enriched data fields
                if tenants:
                    first_tenant = tenants[0]
                    enriched_fields = ['user_count', 'order_count', 'admins']
                    missing_enriched = [field for field in enriched_fields if field not in first_tenant]
                    if missing_enriched:
                        details += f", Missing enriched fields: {missing_enriched}"
                    else:
                        details += f", Enriched data present"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Get All Tenants Test", success, details)
            return success
        except Exception as e:
            self.log_test("Get All Tenants Test", False, str(e))
            return False

    def test_create_new_tenant(self):
        """Test Create New Tenant endpoint"""
        try:
            if not self.owner_token:
                self.log_test("Create New Tenant Test", False, "No owner token available")
                return False
                
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            tenant_data = {
                "name": "Demo Firma AG",
                "contact_email": "demo@example.com",
                "subscription_plan": "trial"
            }
            
            response = requests.post(f"{self.api_url}/owner/tenants", 
                                   json=tenant_data, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                self.created_tenant_id = data.get('id')
                details += f", Tenant ID: {self.created_tenant_id}"
                details += f", Name: {data.get('name')}"
                details += f", Email: {data.get('contact_email')}"
                details += f", Plan: {data.get('subscription_plan')}"
                
                # Verify all fields are present
                if (data.get('name') == tenant_data['name'] and 
                    data.get('contact_email') == tenant_data['contact_email'] and
                    data.get('subscription_plan') == tenant_data['subscription_plan']):
                    details += ", All fields correct"
                else:
                    success = False
                    details += ", Field mismatch"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Create New Tenant Test", success, details)
            return success
        except Exception as e:
            self.log_test("Create New Tenant Test", False, str(e))
            return False

    def test_update_tenant(self):
        """Test Update Tenant endpoint"""
        try:
            if not self.owner_token or not self.created_tenant_id:
                self.log_test("Update Tenant Test", False, "No owner token or tenant ID available")
                return False
                
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            update_data = {
                "subscription_plan": "professional",
                "subscription_status": "active"
            }
            
            response = requests.put(f"{self.api_url}/owner/tenants/{self.created_tenant_id}", 
                                  json=update_data, headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                details += f", Updated plan: {data.get('subscription_plan')}"
                details += f", Updated status: {data.get('subscription_status')}"
                
                # Verify updates were applied
                if (data.get('subscription_plan') == update_data['subscription_plan'] and
                    data.get('subscription_status') == update_data['subscription_status']):
                    details += ", Update successful"
                else:
                    success = False
                    details += ", Update failed"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Update Tenant Test", success, details)
            return success
        except Exception as e:
            self.log_test("Update Tenant Test", False, str(e))
            return False

    def test_get_tenant_statistics(self):
        """Test Get Tenant Statistics endpoint"""
        try:
            if not self.owner_token or not self.created_tenant_id:
                self.log_test("Get Tenant Statistics Test", False, "No owner token or tenant ID available")
                return False
                
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            response = requests.get(f"{self.api_url}/owner/tenants/{self.created_tenant_id}/stats", 
                                  headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                stats = response.json()
                # Verify expected statistics fields
                expected_stats = ['users', 'orders', 'material_pool_items', 'suppliers', 'customers']
                
                missing_stats = [stat for stat in expected_stats if stat not in stats]
                if missing_stats:
                    success = False
                    details += f", Missing stats: {missing_stats}"
                else:
                    details += f", users: {stats.get('users')}"
                    details += f", orders: {stats.get('orders')}"
                    details += f", material_pool_items: {stats.get('material_pool_items')}"
                    details += f", suppliers: {stats.get('suppliers')}"
                    details += f", customers: {stats.get('customers')}"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Get Tenant Statistics Test", success, details)
            return success
        except Exception as e:
            self.log_test("Get Tenant Statistics Test", False, str(e))
            return False

    def test_deactivate_tenant(self):
        """Test Deactivate Tenant endpoint"""
        try:
            if not self.owner_token or not self.created_tenant_id:
                self.log_test("Deactivate Tenant Test", False, "No owner token or tenant ID available")
                return False
                
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            response = requests.delete(f"{self.api_url}/owner/tenants/{self.created_tenant_id}", 
                                     headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                details += f", Message: {data.get('message', 'N/A')}"
                
                # Verify tenant is deactivated
                if 'deactivated' in data.get('message', '').lower():
                    details += ", Tenant deactivated"
                    
                    # Check if tenant is actually deactivated by getting tenant details
                    get_response = requests.get(f"{self.api_url}/owner/tenants", headers=headers, timeout=10)
                    if get_response.status_code == 200:
                        tenants = get_response.json()
                        deactivated_tenant = next((t for t in tenants if t.get('id') == self.created_tenant_id), None)
                        if deactivated_tenant:
                            is_active = deactivated_tenant.get('is_active', True)
                            subscription_status = deactivated_tenant.get('subscription_status', '')
                            details += f", is_active: {is_active}, subscription_status: {subscription_status}"
                            
                            if not is_active and subscription_status == 'cancelled':
                                details += ", Correctly deactivated"
                            else:
                                success = False
                                details += ", Deactivation not complete"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Deactivate Tenant Test", success, details)
            return success
        except Exception as e:
            self.log_test("Deactivate Tenant Test", False, str(e))
            return False

    def test_access_control(self):
        """Test Access Control - non-owner should get 403"""
        try:
            # First login as admin_test (non-owner)
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.admin_username,
                    "password": self.admin_password
                }, timeout=10)
            
            if response.status_code != 200:
                self.log_test("Access Control Test", False, f"Admin login failed: {response.status_code}")
                return False
            
            data = response.json()
            self.admin_token = data.get('access_token')
            if not self.admin_token:
                self.log_test("Access Control Test", False, "No admin token received")
                return False
            
            # Try to access owner endpoint with admin token
            headers = {'Authorization': f'Bearer {self.admin_token}'}
            response = requests.get(f"{self.api_url}/owner/tenants", 
                                  headers=headers, timeout=10)
            
            success = response.status_code == 403
            details = f"Status: {response.status_code}"
            
            if success:
                details += ", Correctly returned 403 Forbidden for non-owner"
            else:
                details += ", Should have returned 403 for non-owner access"
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Access Control Test", success, details)
            return success
        except Exception as e:
            self.log_test("Access Control Test", False, str(e))
            return False

    def run_all_tests(self):
        """Run all Owner Dashboard tests"""
        print("🚀 Starting Owner Dashboard API Tests...")
        print("=" * 60)
        
        # Test sequence
        tests = [
            self.test_owner_login,
            self.test_dashboard_overview,
            self.test_get_all_tenants,
            self.test_create_new_tenant,
            self.test_update_tenant,
            self.test_get_tenant_statistics,
            self.test_deactivate_tenant,
            self.test_access_control
        ]
        
        for test in tests:
            test()
            print()  # Add spacing between tests
        
        # Summary
        print("=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All Owner Dashboard API tests PASSED!")
            return True
        else:
            print("❌ Some tests FAILED. Check details above.")
            return False

if __name__ == "__main__":
    tester = OwnerDashboardTester()
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)