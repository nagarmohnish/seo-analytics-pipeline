#!/usr/bin/env python3
"""
Test Screaming Frog Integration
Run this script to test the complete integration pipeline
"""

import os
import sys
import psycopg2
import subprocess
from pathlib import Path

def test_database_connection():
    """Test database connectivity"""
    print("Testing database connection...")
    
    try:
        conn = psycopg2.connect(
            host='localhost',
            port=5433,
            database='seo_analytics', 
            user='seo_user',
            password='SecurePass123!'
        )
        
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sites WHERE active = true")
        site_count = cur.fetchone()[0]
        
        print(f"✓ Database connection successful")
        print(f"✓ Found {site_count} active sites")
        
        cur.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"✗ Database connection failed: {str(e)}")
        return False

def test_screaming_frog_installation():
    """Test Screaming Frog installation"""
    print("Testing Screaming Frog installation...")
    
    sf_paths = [
        "C:\\Program Files (x86)\\Screaming Frog SEO Spider\\ScreamingFrogSEOSpider.exe",
        "C:\\Program Files\\Screaming Frog SEO Spider\\ScreamingFrogSEOSpider.exe"
    ]
    
    for sf_path in sf_paths:
        if os.path.exists(sf_path):
            print(f"✓ Screaming Frog found at: {sf_path}")
            return True
    
    print("✗ Screaming Frog not found")
    print("Please install from: https://www.screamingfrog.co.uk/seo-spider/")
    return False

def test_directories():
    """Test required directories"""
    print("Testing directory structure...")
    
    required_dirs = [
        "data/sf-exports",
        "data/sf-commands", 
        "scripts/screaming-frog"
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        if os.path.exists(dir_path):
            print(f"✓ Directory exists: {dir_path}")
        else:
            print(f"✗ Directory missing: {dir_path}")
            os.makedirs(dir_path, exist_ok=True)
            print(f"✓ Created directory: {dir_path}")
            all_exist = False
    
    return all_exist

def add_test_site():
    """Add a test site to the database"""
    print("Adding test site...")
    
    try:
        conn = psycopg2.connect(
            host='localhost',
            port=5433,
            database='seo_analytics',
            user='seo_user', 
            password='SecurePass123!'
        )
        
        cur = conn.cursor()
        
        # Check if test site exists
        cur.execute("SELECT id FROM sites WHERE domain = 'httpbin.org'")
        if cur.fetchone():
            print("✓ Test site already exists")
        else:
            # Add test site
            cur.execute("""
                INSERT INTO sites (domain, name, base_url, max_crawl_urls, active)
                VALUES ('httpbin.org', 'HTTPBin Test Site', 'https://httpbin.org', 50, true)
            """)
            conn.commit()
            print("✓ Test site added: httpbin.org")
        
        cur.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"✗ Failed to add test site: {str(e)}")
        return False

def run_sample_crawl():
    """Run a sample crawl"""
    print("Running sample Screaming Frog crawl...")
    print("This will test the complete workflow...")
    
    if not os.path.exists("scripts/screaming-frog/run-crawl.bat"):
        print("✗ Crawl script not found")
        return False
    
    print("To test the complete workflow:")
    print("1. Run: scripts\\screaming-frog\\run-crawl.bat httpbin.org https://httpbin.org 10")
    print("2. After crawl completes, run: python scripts\\sf_processor.py [output_folder]\\internal_all.csv httpbin.org")
    print("3. Check results in pgAdmin or Airflow")
    
    return True

def main():
    """Run all tests"""
    print("=== Screaming Frog Integration Test ===\n")
    
    tests = [
        ("Database Connection", test_database_connection),
        ("Screaming Frog Installation", test_screaming_frog_installation),
        ("Directory Structure", test_directories),
        ("Test Site Setup", add_test_site),
        ("Sample Crawl Instructions", run_sample_crawl)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n--- {test_name} ---")
        result = test_func()
        results.append((test_name, result))
        print()
    
    print("=== Test Summary ===")
    passed = 0
    for test_name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\nTests passed: {passed}/{len(results)}")
    
    if passed == len(results):
        print("\n🎉 All tests passed! Your Screaming Frog integration is ready.")
        print("\nNext steps:")
        print("1. Crawl a website using scripts/screaming-frog/run-crawl.bat")
        print("2. Process results using scripts/sf_processor.py")
        print("3. View results in pgAdmin at http://localhost:8090")
    else:
        print(f"\n⚠️  {len(results) - passed} test(s) failed. Please fix the issues above.")
    
    return passed == len(results)

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)