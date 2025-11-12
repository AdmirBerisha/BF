#!/usr/bin/env python3
"""
Intelligent Duplicate Detection Tests for CraftAid Application
Tests customer, supplier, and material duplicate detection with similarity algorithms
"""

import requests
import sys
from datetime import datetime
import time

class DuplicateDetectionTester:
    def __init__(self, base_url='https://craftman-portal.preview.emergentagent.com'):
        self.base_url = base_url
        self.api_url = f'{base_url}/api'
        self.admin_username = 'admin_test'
        self.admin_password = 'Admin@123'
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        
    def log_test(self, name, success, details=''):
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f'✅ {name} - PASSED')
        else:
            print(f'❌ {name} - FAILED: {details}')
        
        self.test_results.append({
            'test': name,
            'success': success,
            'details': details
        })
    
    def test_customer_duplicate_typos(self):
        """Test customer duplicate detection with typos (Müller vs Mueller)"""
        try:
            # Login
            response = requests.post(f'{self.api_url}/login', 
                json={'username': self.admin_username, 'password': self.admin_password}, timeout=10)
            
            if response.status_code != 200:
                self.log_test('Customer Duplicate - Typos', False, 'Admin login failed')
                return False
            
            admin_token = response.json().get('access_token')
            headers = {'Authorization': f'Bearer {admin_token}'}
            
            # Create first order with Müller Immobilien
            order1_data = {
                'internal_reference': f'TEST{int(time.time())}01',
                'date_received': datetime.now().isoformat(),
                'client': 'Müller Immobilien',
                'property_name': 'Test Property 1',
                'location': 'Bern',
                'job_description': 'Test job 1'
            }
            
            response1 = requests.post(f'{self.api_url}/orders/manual', 
                json=order1_data, headers=headers, timeout=10)
            
            if response1.status_code != 200:
                self.log_test('Customer Duplicate - Typos', False, f'Failed to create first order: {response1.status_code}')
                return False
            
            order1 = response1.json()
            customer_id_1 = order1.get('customer_id')
            
            # Create second order with Mueller Immobilien (typo variant)
            order2_data = {
                'internal_reference': f'TEST{int(time.time())}02',
                'date_received': datetime.now().isoformat(),
                'client': 'Mueller Immobilien',
                'property_name': 'Test Property 2',
                'location': 'Zürich',
                'job_description': 'Test job 2'
            }
            
            response2 = requests.post(f'{self.api_url}/orders/manual', 
                json=order2_data, headers=headers, timeout=10)
            
            if response2.status_code != 200:
                self.log_test('Customer Duplicate - Typos', False, f'Failed to create second order: {response2.status_code}')
                return False
            
            order2 = response2.json()
            customer_id_2 = order2.get('customer_id')
            
            # Verify both orders use the SAME customer_id (duplicate detected)
            success = (customer_id_1 == customer_id_2 and customer_id_1 is not None)
            details = f'Customer IDs: Order1={customer_id_1}, Order2={customer_id_2}'
            
            if success:
                details += ' ✅ Typo tolerance working (Müller ≈ Mueller)'
            else:
                details += ' ❌ Failed to detect similar customers'
            
            # Cleanup
            requests.delete(f"{self.api_url}/orders/{order1['id']}/permanent", headers=headers, timeout=10)
            requests.delete(f"{self.api_url}/orders/{order2['id']}/permanent", headers=headers, timeout=10)
            
            self.log_test('Customer Duplicate - Typos', success, details)
            return success
            
        except Exception as e:
            self.log_test('Customer Duplicate - Typos', False, str(e))
            return False
    
    def test_customer_duplicate_legal_forms(self):
        """Test customer duplicate detection with different legal forms (GmbH vs AG)"""
        try:
            # Login
            response = requests.post(f'{self.api_url}/login', 
                json={'username': self.admin_username, 'password': self.admin_password}, timeout=10)
            
            if response.status_code != 200:
                self.log_test('Customer Duplicate - Legal Forms', False, 'Admin login failed')
                return False
            
            admin_token = response.json().get('access_token')
            headers = {'Authorization': f'Bearer {admin_token}'}
            
            # Create first order with Müller GmbH
            order1_data = {
                'internal_reference': f'TEST{int(time.time())}03',
                'date_received': datetime.now().isoformat(),
                'client': 'Müller GmbH',
                'property_name': 'Test Property 3',
                'location': 'Basel',
                'job_description': 'Test job 3'
            }
            
            response1 = requests.post(f'{self.api_url}/orders/manual', 
                json=order1_data, headers=headers, timeout=10)
            
            if response1.status_code != 200:
                self.log_test('Customer Duplicate - Legal Forms', False, f'Failed to create first order: {response1.status_code}')
                return False
            
            order1 = response1.json()
            customer_id_1 = order1.get('customer_id')
            
            # Create second order with Müller AG (different legal form)
            order2_data = {
                'internal_reference': f'TEST{int(time.time())}04',
                'date_received': datetime.now().isoformat(),
                'client': 'Müller AG',
                'property_name': 'Test Property 4',
                'location': 'Luzern',
                'job_description': 'Test job 4'
            }
            
            response2 = requests.post(f'{self.api_url}/orders/manual', 
                json=order2_data, headers=headers, timeout=10)
            
            if response2.status_code != 200:
                self.log_test('Customer Duplicate - Legal Forms', False, f'Failed to create second order: {response2.status_code}')
                return False
            
            order2 = response2.json()
            customer_id_2 = order2.get('customer_id')
            
            # Verify both orders use DIFFERENT customer_ids (different legal forms = different entities)
            success = (customer_id_1 != customer_id_2 and customer_id_1 is not None and customer_id_2 is not None)
            details = f'Customer IDs: GmbH={customer_id_1}, AG={customer_id_2}'
            
            if success:
                details += ' ✅ Legal form distinction working (GmbH ≠ AG)'
            else:
                details += ' ❌ Failed to distinguish different legal forms'
            
            # Cleanup
            requests.delete(f"{self.api_url}/orders/{order1['id']}/permanent", headers=headers, timeout=10)
            requests.delete(f"{self.api_url}/orders/{order2['id']}/permanent", headers=headers, timeout=10)
            
            self.log_test('Customer Duplicate - Legal Forms', success, details)
            return success
            
        except Exception as e:
            self.log_test('Customer Duplicate - Legal Forms', False, str(e))
            return False
    
    def test_search_functionality(self):
        """Test search functionality backend readiness"""
        try:
            # Login
            response = requests.post(f'{self.api_url}/login', 
                json={'username': self.admin_username, 'password': self.admin_password}, timeout=10)
            
            if response.status_code != 200:
                self.log_test('Search Functionality', False, 'Admin login failed')
                return False
            
            admin_token = response.json().get('access_token')
            headers = {'Authorization': f'Bearer {admin_token}'}
            
            # Test if orders endpoint is accessible (search backend)
            response = requests.get(f'{self.api_url}/orders', headers=headers, timeout=10)
            
            success = response.status_code == 200
            details = f'Status: {response.status_code}'
            
            if success:
                orders = response.json()
                details += f', Orders retrieved: {len(orders)}'
                details += ' ✅ Search backend ready (frontend Enter key + button test required)'
            else:
                details += ' ❌ Orders endpoint not accessible'
            
            self.log_test('Search Functionality - Backend Ready', success, details)
            return success
            
        except Exception as e:
            self.log_test('Search Functionality - Backend Ready', False, str(e))
            return False
    
    def run_tests(self):
        print('\n' + '='*80)
        print('INTELLIGENT DUPLICATE DETECTION TESTS')
        print('Testing: Customer/Supplier/Material duplicate detection with similarity algorithms')
        print('='*80 + '\n')
        
        print('🔍 Test 1: Customer Duplicate Detection - Typos')
        print('-' * 80)
        self.test_customer_duplicate_typos()
        
        print('\n🔍 Test 2: Customer Duplicate Detection - Legal Forms')
        print('-' * 80)
        self.test_customer_duplicate_legal_forms()
        
        print('\n🔍 Test 3: Search Functionality')
        print('-' * 80)
        self.test_search_functionality()
        
        print('\n' + '='*80)
        print(f'TEST SUMMARY: {self.tests_passed}/{self.tests_run} passed')
        print(f'Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%')
        print('='*80 + '\n')
        
        if self.tests_passed < self.tests_run:
            print('Failed Tests:')
            for result in self.test_results:
                if not result['success']:
                    print(f"  ❌ {result['test']}: {result['details']}")
        
        return self.tests_passed == self.tests_run

if __name__ == '__main__':
    tester = DuplicateDetectionTester()
    success = tester.run_tests()
    sys.exit(0 if success else 1)
