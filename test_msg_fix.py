#!/usr/bin/env python3
"""
Test script for MSG file OLE closure fix
Tests both Order Extraction and Material Extraction APIs with MSG files
"""

import sys
sys.path.insert(0, '/app')

from backend_test import OrderExtractionAPITester

def main():
    print("=" * 80)
    print("🧪 MSG FILE OLE CLOSURE FIX - TESTING")
    print("=" * 80)
    print("\nThis test verifies that MSG files are properly closed after processing")
    print("to avoid 'Attempting to open a stream from a closed OLE File' errors.\n")
    
    tester = OrderExtractionAPITester()
    
    # Run comprehensive MSG file tests
    success = tester.test_msg_file_ole_closure_comprehensive()
    
    # Print summary
    print("\n" + "=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)
    tester.get_summary()
    
    if success:
        print("\n✅ MSG FILE FIX VERIFIED: All tests passed!")
        print("   - No 'closed OLE File' errors detected")
        print("   - MSG files are properly closed after processing")
        return 0
    else:
        print("\n❌ MSG FILE FIX FAILED: Some tests did not pass")
        print("   - Check test output above for details")
        return 1

if __name__ == "__main__":
    sys.exit(main())
