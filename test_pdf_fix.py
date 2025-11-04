#!/usr/bin/env python3
"""
Focused test for PDF generation fix in Craftman application.
Tests the fix for internal_notes variable scope error.
"""

import requests
import sys
import os
from pathlib import Path

# Add the current directory to Python path to import backend_test
sys.path.append(str(Path(__file__).parent))

from backend_test import OrderExtractionAPITester

def main():
    """Run focused PDF generation fix test"""
    print("🔧 Testing PDF Generation Fix for Craftman Application")
    print("=" * 60)
    
    # Get backend URL from environment
    backend_url = "https://invoice-craft-14.preview.emergentagent.com"
    
    # Initialize tester
    tester = OrderExtractionAPITester(base_url=backend_url)
    
    print(f"Backend URL: {backend_url}")
    print(f"API URL: {tester.api_url}")
    print()
    
    # Run the focused PDF generation fix test
    success = tester.test_pdf_generation_fix_internal_notes()
    
    print()
    print("=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    if success:
        print("✅ PDF Generation Fix Test: PASSED")
        print("   - Admin login successful")
        print("   - Orders retrieved successfully") 
        print("   - PDF generation working for all tested orders")
        print("   - No internal_notes variable scope errors")
        print("   - Both orders with and without internal_notes work correctly")
    else:
        print("❌ PDF Generation Fix Test: FAILED")
        print("   - Check the detailed test output above for specific failures")
    
    print()
    print(f"Total tests run: {tester.tests_run}")
    print(f"Tests passed: {tester.tests_passed}")
    print(f"Success rate: {(tester.tests_passed/tester.tests_run*100):.1f}%" if tester.tests_run > 0 else "No tests run")
    
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)