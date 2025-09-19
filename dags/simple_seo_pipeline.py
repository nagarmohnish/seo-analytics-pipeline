"""
Simplified SEO Pipeline DAG for Windows
"""

import os
import logging
import time
import hashlib
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor

from airflow import DAG
from airflow.decorators import task
from airflow.exceptions import AirflowException

# Configuration
DB_CONFIG = {
    'host': 'postgres',
    'port': 5432,
    'database': 'seo_analytics',
    'user': 'seo_user',
    'password': 'SecurePass123!'
}

logger = logging.getLogger(__name__)

def get_db_connection():
    """Get database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"Database connection failed: {str(e)}")
        raise AirflowException(f"Cannot connect to database: {str(e)}")

def simple_crawler(base_url, max_urls=50):
    """Simple web crawler for SEO analysis"""
    visited = set()
    to_visit = [base_url]
    results = []
    domain = urlparse(base_url).netloc
    
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'SEO-Pipeline-Bot/1.0 (SEO Analysis)'
    })
    
    logger.info(f"Starting crawl of {base_url}")
    
    while to_visit and len(visited) < max_urls:
        url = to_visit.pop(0)
        
        if url in visited:
            continue
            
        visited.add(url)
        
        try:
            logger.info(f"Crawling: {url}")
            start_time = time.time()
            response = session.get(url, timeout=10, allow_redirects=True)
            load_time = int((time.time() - start_time) * 1000)
            
            # Parse HTML
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract SEO data
            title = soup.find('title')
            title_text = title.get_text().strip() if title else ''
            
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            meta_desc_text = meta_desc.get('content', '').strip() if meta_desc else ''
            
            h1 = soup.find('h1')
            h1_text = h1.get_text().strip() if h1 else ''
            
            # Count elements
            all_text = soup.get_text()
            word_count = len(all_text.split())
            
            images = soup.find_all('img')
            images_count = len(images)
            images_without_alt = len([img for img in images if not img.get('alt')])
            
            # Count links
            internal_links = 0
            external_links = 0
            
            links = soup.find_all('a', href=True)
            for link in links:
                href = link['href']
                if href.startswith('http'):
                    if domain in href:
                        internal_links += 1
                        if href not in visited and href not in to_visit and len(to_visit) < 20:
                            to_visit.append(href)
                    else:
                        external_links += 1
                elif href.startswith('/'):
                    internal_links += 1
                    full_url = urljoin(base_url, href)
                    if full_url not in visited and full_url not in to_visit and len(to_visit) < 20:
                        to_visit.append(full_url)
            
            # Store result
            url_data = {
                'url': url,
                'status_code': response.status_code,
                'title': title_text,
                'meta_description': meta_desc_text,
                'h1_tag': h1_text,
                'word_count': word_count,
                'internal_links': internal_links,
                'external_links': external_links,
                'images': images_count,
                'images_without_alt': images_without_alt,
                'load_time_ms': load_time,
                'content_hash': hashlib.md5(all_text.encode()).hexdigest()
            }
            
            results.append(url_data)
            
            # Be respectful - add delay
            time.sleep(1)
            
        except Exception as e:
            logger.warning(f"Failed to crawl {url}: {str(e)}")
            continue
    
    logger.info(f"Crawl completed. Processed {len(results)} URLs")
    return results

def detect_seo_issues(url_data):
    """Detect SEO issues for a URL"""
    issues = []
    
    # Missing title
    if not url_data['title']:
        issues.append({
            'issue_type': 'missing_title',
            'severity': 'high',
            'description': 'Page is missing a title tag',
            'recommendation': 'Add a descriptive title tag (50-60 characters)'
        })
    elif len(url_data['title']) > 60:
        issues.append({
            'issue_type': 'long_title',
            'severity': 'medium',
            'description': f"Title is too long ({len(url_data['title'])} chars)",
            'recommendation': 'Shorten title to 50-60 characters'
        })
    
    # Missing meta description
    if not url_data['meta_description']:
        issues.append({
            'issue_type': 'missing_meta_description',
            'severity': 'medium',
            'description': 'Page is missing a meta description',
            'recommendation': 'Add a compelling meta description (150-160 characters)'
        })
    
    # Missing H1
    if not url_data['h1_tag']:
        issues.append({
            'issue_type': 'missing_h1',
            'severity': 'high',
            'description': 'Page is missing an H1 tag',
            'recommendation': 'Add a descriptive H1 tag'
        })
    
    # Images without alt text
    if url_data['images_without_alt'] > 0:
        issues.append({
            'issue_type': 'images_missing_alt',
            'severity': 'medium',
            'description': f"{url_data['images_without_alt']} images missing alt text",
            'recommendation': 'Add alt text to all images'
        })
    
    # Thin content
    if url_data['word_count'] < 200:
        issues.append({
            'issue_type': 'thin_content',
            'severity': 'medium',
            'description': f"Low word count: {url_data['word_count']} words",
            'recommendation': 'Add more valuable content (aim for 300+ words)'
        })
    
    # Slow loading
    if url_data['load_time_ms'] > 3000:
        issues.append({
            'issue_type': 'slow_loading',
            'severity': 'high' if url_data['load_time_ms'] > 5000 else 'medium',
            'description': f"Slow loading: {url_data['load_time_ms']}ms",
            'recommendation': 'Optimize page performance'
        })
    
    return issues

@task
def get_active_sites():
    """Fetch active sites from database"""
    logger.info("Fetching active sites")
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    try:
        cur.execute("SELECT * FROM sites WHERE active = true ORDER BY domain")
        sites = cur.fetchall()
        logger.info(f"Found {len(sites)} active sites")
        return [dict(site) for site in sites]
    finally:
        cur.close()
        conn.close()

@task
def crawl_and_analyze_site(site):
    """Crawl and analyze a single site"""
    logger.info(f"Processing site: {site['domain']}")
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    try:
        # Create crawl session
        cur.execute("""
            INSERT INTO crawl_sessions (site_id, status, started_at)
            VALUES (%s, 'running', %s)
            RETURNING id
        """, (site['id'], datetime.now()))
        
        session_id = cur.fetchone()[0]
        conn.commit()
        
        # Crawl the site
        crawl_results = simple_crawler(site['base_url'], site.get('max_crawl_urls', 50))
        
        urls_processed = 0
        total_issues = 0
        
        # Process each URL
        for url_data in crawl_results:
            # Insert URL analysis
            cur.execute("""
                INSERT INTO url_analysis (
                    session_id, url, status_code, title, meta_description, h1_tag,
                    word_count, internal_links, external_links, images, 
                    images_without_alt, load_time_ms
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                session_id, url_data['url'], str(url_data['status_code']),
                url_data['title'], url_data['meta_description'], url_data['h1_tag'],
                url_data['word_count'], url_data['internal_links'], 
                url_data['external_links'], url_data['images'],
                url_data['images_without_alt'], url_data['load_time_ms']
            ))
            
            url_analysis_id = cur.fetchone()[0]
            urls_processed += 1
            
            # Detect and insert SEO issues
            issues = detect_seo_issues(url_data)
            for issue in issues:
                cur.execute("""
                    INSERT INTO seo_issues (url_analysis_id, issue_type, severity, description, recommendation)
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    url_analysis_id, issue['issue_type'], issue['severity'],
                    issue['description'], issue['recommendation']
                ))
                total_issues += 1
        
        # Update session with results
        cur.execute("""
            UPDATE crawl_sessions 
            SET status = 'completed', completed_at = %s, total_urls = %s, successful_urls = %s
            WHERE id = %s
        """, (datetime.now(), len(crawl_results), urls_processed, session_id))
        
        # Insert summary metrics
        metrics = [
            ('total_urls', len(crawl_results)),
            ('successful_urls', urls_processed),
            ('total_issues', total_issues),
            ('avg_load_time', sum(r['load_time_ms'] for r in crawl_results) / len(crawl_results) if crawl_results else 0)
        ]
        
        for metric_name, metric_value in metrics:
            cur.execute("""
                INSERT INTO site_metrics (session_id, metric_name, metric_value)
                VALUES (%s, %s, %s)
            """, (session_id, metric_name, metric_value))
        
        conn.commit()
        
        logger.info(f"Completed analysis for {site['domain']}: {urls_processed} URLs, {total_issues} issues")
        
        return {
            'site': site['domain'],
            'session_id': str(session_id),
            'urls_processed': urls_processed,
            'issues_found': total_issues
        }
        
    except Exception as e:
        # Update session status to failed
        cur.execute("""
            UPDATE crawl_sessions 
            SET status = 'failed', error_message = %s 
            WHERE id = %s
        """, (str(e), session_id))
        conn.commit()
        
        logger.error(f"Failed to process {site['domain']}: {str(e)}")
        raise AirflowException(f"Site analysis failed: {str(e)}")
        
    finally:
        cur.close()
        conn.close()

# DAG Definition
default_args = {
    'owner': 'seo-team',
    'depends_on_past': False,
    'start_date': datetime(2025, 9, 16),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'simple_seo_pipeline',
    default_args=default_args,
    description='Simple SEO analysis pipeline',
    schedule_interval='@daily',
    catchup=False,
    tags=['seo', 'analytics', 'simple']
) as dag:
    
    # Get active sites
    sites = get_active_sites()
    
    # Process each site
    site_results = crawl_and_analyze_site.expand(site=sites)
    
    # Set dependencies
    sites >> site_results