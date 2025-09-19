#!/usr/bin/env python3
"""
Screaming Frog CSV Processor for SEO Analytics Pipeline
Processes Screaming Frog exports and stores in PostgreSQL

Usage:
    python sf_processor.py <csv_file_path> <domain>
    python sf_processor.py data/sf-exports/hothardware_20250919/internal_all.csv www.hothardware.com
"""

import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
import sys
import os
import logging
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ScreamingFrogProcessor:
    def __init__(self, db_config):
        self.db_config = db_config
    
    def get_db_connection(self):
        """Get database connection"""
        try:
            return psycopg2.connect(**self.db_config)
        except Exception as e:
            logger.error(f"Database connection failed: {str(e)}")
            raise
    
    def get_or_create_site(self, domain, base_url=None):
        """Get existing site or create new one"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        
        try:
            # Try to find existing site
            cur.execute("SELECT id FROM sites WHERE domain = %s", (domain,))
            result = cur.fetchone()
            
            if result:
                site_id = result[0]
                logger.info(f"Found existing site: {domain}")
            else:
                # Create new site
                if not base_url:
                    base_url = f"https://{domain}"
                
                cur.execute("""
                    INSERT INTO sites (domain, name, base_url, active, max_crawl_urls)
                    VALUES (%s, %s, %s, true, 1000)
                    RETURNING id
                """, (domain, domain.replace('www.', '').title(), base_url))
                
                site_id = cur.fetchone()[0]
                conn.commit()
                logger.info(f"Created new site: {domain}")
            
            return site_id
            
        finally:
            cur.close()
            conn.close()
    
    def create_crawl_session(self, site_id):
        """Create new crawl session"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        
        try:
            cur.execute("""
                INSERT INTO crawl_sessions (site_id, status, started_at, completed_at)
                VALUES (%s, 'completed', %s, %s)
                RETURNING id
            """, (site_id, datetime.now(), datetime.now()))
            
            session_id = cur.fetchone()[0]
            conn.commit()
            logger.info(f"Created crawl session: {session_id}")
            return session_id
            
        finally:
            cur.close()
            conn.close()
    
    def process_internal_csv(self, csv_path, domain):
        """Process Screaming Frog internal_all.csv file"""
        logger.info(f"Processing Screaming Frog CSV: {csv_path}")
        
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"CSV file not found: {csv_path}")
        
        # Load CSV
        try:
            df = pd.read_csv(csv_path)
            logger.info(f"Loaded {len(df)} URLs from CSV")
        except Exception as e:
            logger.error(f"Failed to load CSV: {str(e)}")
            raise
        
        # Get or create site
        site_id = self.get_or_create_site(domain)
        
        # Create session
        session_id = self.create_crawl_session(site_id)
        
        # Process URLs
        conn = self.get_db_connection()
        cur = conn.cursor()
        
        urls_processed = 0
        issues_found = 0
        
        try:
            for _, row in df.iterrows():
                try:
                    # Clean and prepare data
                    url_data = self.clean_row_data(row)
                    
                    # Insert URL analysis
                    cur.execute("""
                        INSERT INTO url_analysis (
                            session_id, url, status_code, title, meta_description, h1_tag,
                            word_count, internal_links, external_links, images, 
                            images_without_alt, load_time_ms
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, (
                        session_id,
                        url_data['url'],
                        url_data['status_code'],
                        url_data['title'],
                        url_data['meta_description'],
                        url_data['h1_tag'],
                        url_data['word_count'],
                        url_data['internal_links'],
                        url_data['external_links'],
                        url_data['images'],
                        url_data['images_without_alt'],
                        url_data['load_time_ms']
                    ))
                    
                    url_analysis_id = cur.fetchone()[0]
                    urls_processed += 1
                    
                    # Detect and insert SEO issues
                    issues = self.detect_seo_issues(row)
                    for issue in issues:
                        cur.execute("""
                            INSERT INTO seo_issues (url_analysis_id, issue_type, severity, description, recommendation)
                            VALUES (%s, %s, %s, %s, %s)
                        """, (
                            url_analysis_id, issue['type'], issue['severity'],
                            issue['description'], issue['recommendation']
                        ))
                        issues_found += 1
                    
                except Exception as e:
                    logger.warning(f"Failed to process row for URL {row.get('Address', 'unknown')}: {str(e)}")
                    continue
            
            # Update session stats
            cur.execute("""
                UPDATE crawl_sessions 
                SET total_urls = %s, successful_urls = %s
                WHERE id = %s
            """, (len(df), urls_processed, session_id))
            
            conn.commit()
            
            logger.info(f"Processing completed: {urls_processed} URLs, {issues_found} issues")
            
            return {
                'session_id': session_id,
                'urls_processed': urls_processed,
                'issues_found': issues_found,
                'total_urls': len(df)
            }
            
        finally:
            cur.close()
            conn.close()
    
    def clean_row_data(self, row):
        """Clean and validate row data from Screaming Frog"""
        def safe_str(value, max_length=None):
            if pd.isna(value):
                return ''
            result = str(value).strip()
            if max_length and len(result) > max_length:
                result = result[:max_length]
            return result
        
        def safe_int(value):
            if pd.isna(value):
                return 0
            try:
                return int(float(value))
            except (ValueError, TypeError):
                return 0
        
        return {
            'url': safe_str(row.get('Address', ''), 2000),
            'status_code': safe_str(row.get('Status Code', '')),
            'title': safe_str(row.get('Title 1', ''), 500),
            'meta_description': safe_str(row.get('Meta Description 1', ''), 1000),
            'h1_tag': safe_str(row.get('H1-1', ''), 500),
            'word_count': safe_int(row.get('Word Count')),
            'internal_links': safe_int(row.get('Outlinks')),
            'external_links': safe_int(row.get('External Outlinks')),
            'images': safe_int(row.get('Images')),
            'images_without_alt': safe_int(row.get('Images Missing Alt Text')),
            'load_time_ms': safe_int(row.get('Response Time'))
        }
    
    def detect_seo_issues(self, row):
        """Detect SEO issues from Screaming Frog row data"""
        issues = []
        
        # Title analysis
        title = str(row.get('Title 1', ''))
        if pd.isna(row.get('Title 1')) or not title.strip():
            issues.append({
                'type': 'missing_title',
                'severity': 'high',
                'description': 'Missing title tag',
                'recommendation': 'Add descriptive title (50-60 characters)'
            })
        elif len(title) > 60:
            issues.append({
                'type': 'long_title',
                'severity': 'medium',
                'description': f'Title too long ({len(title)} characters)',
                'recommendation': 'Shorten title to 50-60 characters'
            })
        elif len(title) < 30:
            issues.append({
                'type': 'short_title',
                'severity': 'low',
                'description': f'Title too short ({len(title)} characters)',
                'recommendation': 'Expand title to 30-60 characters'
            })
        
        # Meta description analysis
        meta_desc = str(row.get('Meta Description 1', ''))
        if pd.isna(row.get('Meta Description 1')) or not meta_desc.strip():
            issues.append({
                'type': 'missing_meta_description',
                'severity': 'medium',
                'description': 'Missing meta description',
                'recommendation': 'Add compelling meta description (150-160 characters)'
            })
        elif len(meta_desc) > 160:
            issues.append({
                'type': 'long_meta_description',
                'severity': 'low',
                'description': f'Meta description too long ({len(meta_desc)} characters)',
                'recommendation': 'Shorten to 150-160 characters'
            })
        
        # H1 analysis
        h1 = str(row.get('H1-1', ''))
        if pd.isna(row.get('H1-1')) or not h1.strip():
            issues.append({
                'type': 'missing_h1',
                'severity': 'high',
                'description': 'Missing H1 tag',
                'recommendation': 'Add descriptive H1 tag'
            })
        
        # Images without alt text
        images_no_alt = row.get('Images Missing Alt Text', 0)
        if not pd.isna(images_no_alt) and int(images_no_alt) > 0:
            issues.append({
                'type': 'images_missing_alt',
                'severity': 'medium',
                'description': f'{int(images_no_alt)} images missing alt text',
                'recommendation': 'Add descriptive alt text to all images'
            })
        
        # Thin content
        word_count = row.get('Word Count', 0)
        if not pd.isna(word_count) and int(word_count) < 300:
            issues.append({
                'type': 'thin_content',
                'severity': 'medium',
                'description': f'Low word count: {int(word_count)} words',
                'recommendation': 'Add more valuable content (300+ words recommended)'
            })
        
        # Slow loading
        response_time = row.get('Response Time', 0)
        if not pd.isna(response_time) and int(response_time) > 3000:
            issues.append({
                'type': 'slow_loading',
                'severity': 'high' if int(response_time) > 5000 else 'medium',
                'description': f'Slow loading: {int(response_time)}ms',
                'recommendation': 'Optimize page performance (aim for <3 seconds)'
            })
        
        # HTTP errors
        status_code = str(row.get('Status Code', ''))
        if status_code.startswith('4'):
            issues.append({
                'type': 'client_error',
                'severity': 'high',
                'description': f'Client error: HTTP {status_code}',
                'recommendation': 'Fix broken link or implement redirect'
            })
        elif status_code.startswith('5'):
            issues.append({
                'type': 'server_error',
                'severity': 'critical',
                'description': f'Server error: HTTP {status_code}',
                'recommendation': 'Fix server configuration or application error'
            })
        
        return issues

def main():
    """Main function for command line usage"""
    if len(sys.argv) < 3:
        print("Usage: python sf_processor.py <csv_file> <domain>")
        print("Example: python sf_processor.py data/sf-exports/hothardware_internal_all.csv www.hothardware.com")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    domain = sys.argv[2]
    
    # Database configuration - adjust for your setup
    db_config = {
        'host': 'localhost',
        'port': 5433,  # External Docker port
        'database': 'seo_analytics',
        'user': 'seo_user',
        'password': 'SecurePass123!'
    }
    
    try:
        processor = ScreamingFrogProcessor(db_config)
        results = processor.process_internal_csv(csv_file, domain)
        
        print("✅ Processing completed successfully!")
        print(f"📊 Session ID: {results['session_id']}")
        print(f"🔗 URLs processed: {results['urls_processed']}")
        print(f"⚠️  Issues found: {results['issues_found']}")
        print(f"📄 Total URLs in CSV: {results['total_urls']}")
        
        # Display summary
        if results['urls_processed'] > 0:
            success_rate = (results['urls_processed'] / results['total_urls']) * 100
            avg_issues_per_url = results['issues_found'] / results['urls_processed']
            print(f"✨ Success rate: {success_rate:.1f}%")
            print(f"📈 Average issues per URL: {avg_issues_per_url:.1f}")
        
    except Exception as e:
        print(f"❌ Processing failed: {str(e)}")
        logger.error(f"Processing failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()