import requests
import time
import json
from datetime import datetime

class PerformanceTestRunner:
    def __init__(self, base_url="https://craftman-portal.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.auth_token = None
        self.owner_token = None
        
        # Test credentials
        self.admin_username = "admin_test"
        self.admin_password = "Admin@123"
        self.owner_username = "craftman_owner_2025"
        self.owner_password = "Cm@2025!Sys#Secure$789"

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
        """Login as admin user"""
        try:
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.admin_username,
                    "password": self.admin_password
                }, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.auth_token = data.get('access_token')
                self.log_test("Admin Login", True, f"Token received for {self.admin_username}")
                return True
            else:
                self.log_test("Admin Login", False, f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log_test("Admin Login", False, str(e))
            return False

    def login_owner(self):
        """Login as owner user"""
        try:
            response = requests.post(f"{self.api_url}/login", 
                json={
                    "username": self.owner_username,
                    "password": self.owner_password
                }, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.owner_token = data.get('access_token')
                self.log_test("Owner Login", True, f"Token received for {self.owner_username}")
                return True
            else:
                self.log_test("Owner Login", False, f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log_test("Owner Login", False, str(e))
            return False

    def test_tenant_statistics_performance(self):
        """Test GET /api/owner/tenants performance (should use aggregation pipeline)"""
        try:
            if not self.owner_token:
                self.log_test("Tenant Statistics Performance", False, "No owner token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/owner/tenants", headers=headers, timeout=30)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                data = response.json()
                tenant_count = len(data)
                details += f", Tenants: {tenant_count}"
                
                # Check if data includes aggregated fields (user_count, order_count)
                if tenant_count > 0:
                    first_tenant = data[0]
                    has_user_count = 'user_count' in first_tenant
                    has_order_count = 'order_count' in first_tenant
                    has_admins = 'admins' in first_tenant
                    
                    details += f", Has user_count: {has_user_count}, Has order_count: {has_order_count}, Has admins: {has_admins}"
                    
                    if not (has_user_count and has_order_count):
                        success = False
                        details += " - Missing aggregated fields!"
                
                # Performance check: should be reasonably fast (< 5 seconds for aggregation)
                if response_time > 5000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Tenant Statistics Performance", success, details)
            return success
        except Exception as e:
            self.log_test("Tenant Statistics Performance", False, str(e))
            return False

    def test_csv_export_performance(self):
        """Test GET /api/reports/export/csv performance (should use batch queries)"""
        try:
            if not self.auth_token:
                self.log_test("CSV Export Performance", False, "No auth token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/reports/export/csv", headers=headers, timeout=60)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                content_type = response.headers.get('content-type', '')
                content_length = len(response.content)
                details += f", Content-Type: {content_type}, Size: {content_length} bytes"
                
                # Check if it's CSV
                if 'text/csv' in content_type or 'application/csv' in content_type:
                    details += ", Valid CSV content"
                    
                    # Count rows (rough estimate)
                    csv_lines = response.text.count('\n')
                    details += f", Rows: ~{csv_lines}"
                else:
                    details += ", WARNING: Not CSV content type"
                
                # Performance check: should be reasonably fast (< 10 seconds for batch queries)
                if response_time > 10000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("CSV Export Performance", success, details)
            return success
        except Exception as e:
            self.log_test("CSV Export Performance", False, str(e))
            return False

    def test_excel_export_performance(self):
        """Test GET /api/reports/export/excel performance (should use batch queries)"""
        try:
            if not self.auth_token:
                self.log_test("Excel Export Performance", False, "No auth token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/reports/export/excel", headers=headers, timeout=60)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                content_type = response.headers.get('content-type', '')
                content_length = len(response.content)
                details += f", Content-Type: {content_type}, Size: {content_length} bytes"
                
                # Check if it's Excel
                if 'spreadsheet' in content_type or 'excel' in content_type:
                    details += ", Valid Excel content"
                else:
                    details += ", WARNING: Not Excel content type"
                
                # Performance check: should be reasonably fast (< 15 seconds for batch queries)
                if response_time > 15000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Excel Export Performance", success, details)
            return success
        except Exception as e:
            self.log_test("Excel Export Performance", False, str(e))
            return False

    def test_orders_api_performance(self):
        """Test GET /api/orders performance (should use indexes and limits)"""
        try:
            if not self.auth_token:
                self.log_test("Orders API Performance", False, "No auth token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/orders", headers=headers, timeout=30)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                data = response.json()
                order_count = len(data)
                details += f", Orders: {order_count}"
                
                # Check if limit is applied (should not return more than 1000)
                if order_count > 1000:
                    details += f" - WARNING: No limit applied! Returned {order_count} orders"
                
                # Performance check: should be fast with indexes (< 2 seconds)
                if response_time > 2000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Orders API Performance", success, details)
            return success
        except Exception as e:
            self.log_test("Orders API Performance", False, str(e))
            return False

    def test_users_api_performance(self):
        """Test GET /api/users performance (should use indexes and limits)"""
        try:
            if not self.auth_token:
                self.log_test("Users API Performance", False, "No auth token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/users", headers=headers, timeout=30)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                data = response.json()
                user_count = len(data)
                details += f", Users: {user_count}"
                
                # Check if limit is applied (should not return more than 1000)
                if user_count > 1000:
                    details += f" - WARNING: No limit applied! Returned {user_count} users"
                
                # Performance check: should be fast with indexes (< 1 second)
                if response_time > 1000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Users API Performance", success, details)
            return success
        except Exception as e:
            self.log_test("Users API Performance", False, str(e))
            return False

    def test_material_pool_performance(self):
        """Test GET /api/materials/pool performance (should use indexes and limits)"""
        try:
            if not self.auth_token:
                self.log_test("Material Pool Performance", False, "No auth token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/materials/pool", headers=headers, timeout=30)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                data = response.json()
                material_count = len(data)
                details += f", Materials: {material_count}"
                
                # Check if limit is applied (should not return more than 10000)
                if material_count > 10000:
                    details += f" - WARNING: No limit applied! Returned {material_count} materials"
                
                # Performance check: should be fast with indexes (< 2 seconds)
                if response_time > 2000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Material Pool Performance", success, details)
            return success
        except Exception as e:
            self.log_test("Material Pool Performance", False, str(e))
            return False

    def test_tenant_statistics_detail_performance(self):
        """Test GET /api/owner/tenants/{id}/stats performance"""
        try:
            if not self.owner_token:
                self.log_test("Tenant Statistics Detail Performance", False, "No owner token available")
                return False
            
            headers = {'Authorization': f'Bearer {self.owner_token}'}
            
            # First get list of tenants
            response = requests.get(f"{self.api_url}/owner/tenants", headers=headers, timeout=10)
            if response.status_code != 200:
                self.log_test("Tenant Statistics Detail Performance", False, "Failed to get tenants list")
                return False
            
            tenants = response.json()
            if not tenants:
                self.log_test("Tenant Statistics Detail Performance", False, "No tenants available")
                return False
            
            # Test first tenant
            tenant_id = tenants[0].get('id')
            
            # Measure response time
            start_time = time.time()
            response = requests.get(f"{self.api_url}/owner/tenants/{tenant_id}/stats", headers=headers, timeout=30)
            end_time = time.time()
            
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Response time: {response_time:.2f}ms"
            
            if success:
                data = response.json()
                details += f", Stats keys: {list(data.keys())}"
                
                # Check for expected fields
                expected_fields = ['users', 'orders', 'material_pool_items', 'suppliers', 'customers']
                has_all_fields = all(field in data for field in expected_fields)
                details += f", Has all fields: {has_all_fields}"
                
                # Performance check: should be reasonably fast (< 3 seconds)
                if response_time > 3000:
                    details += f" - WARNING: Slow response time (>{response_time:.0f}ms)"
            else:
                try:
                    error_detail = response.json().get('detail', 'No detail')
                    details += f", Error: {error_detail}"
                except:
                    details += f", Raw response: {response.text[:200]}"
            
            self.log_test("Tenant Statistics Detail Performance", success, details)
            return success
        except Exception as e:
            self.log_test("Tenant Statistics Detail Performance", False, str(e))
            return False

    def print_summary(self):
        """Print test summary"""
        print("\n" + "="*80)
        print("PERFORMANCE TEST SUMMARY")
        print("="*80)
        print(f"Total Tests: {self.tests_run}")
        print(f"Passed: {self.tests_passed}")
        print(f"Failed: {self.tests_run - self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%" if self.tests_run > 0 else "N/A")
        print("="*80)
        
        # Print failed tests
        failed_tests = [t for t in self.test_results if not t['success']]
        if failed_tests:
            print("\nFAILED TESTS:")
            for test in failed_tests:
                print(f"  ❌ {test['test']}: {test['details']}")
        
        return self.tests_passed == self.tests_run

def main():
    print("="*80)
    print("PERFORMANCE TESTING - Database Optimization Verification")
    print("="*80)
    print()
    
    tester = PerformanceTestRunner()
    
    # Login
    print("🔐 Authentication Tests")
    print("-" * 80)
    if not tester.login_admin():
        print("❌ Admin login failed. Cannot continue with admin tests.")
    
    if not tester.login_owner():
        print("❌ Owner login failed. Cannot continue with owner tests.")
    
    print()
    
    # Performance Tests
    print("⚡ Performance Tests")
    print("-" * 80)
    
    # Test 1: Tenant Statistics (aggregation pipeline)
    if tester.owner_token:
        tester.test_tenant_statistics_performance()
        tester.test_tenant_statistics_detail_performance()
    else:
        print("⚠️  Skipping tenant statistics tests (no owner token)")
    
    # Test 2: Export Performance (batch queries)
    if tester.auth_token:
        tester.test_csv_export_performance()
        tester.test_excel_export_performance()
    else:
        print("⚠️  Skipping export tests (no auth token)")
    
    # Test 3: General API Performance (indexes and limits)
    if tester.auth_token:
        tester.test_orders_api_performance()
        tester.test_users_api_performance()
        tester.test_material_pool_performance()
    else:
        print("⚠️  Skipping general API tests (no auth token)")
    
    print()
    
    # Print summary
    all_passed = tester.print_summary()
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    exit(main())
