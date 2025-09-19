-- SEO Analytics Database Schema - Simplified Version
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Sites table: Websites to monitor
CREATE TABLE sites (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    domain VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    base_url TEXT NOT NULL,
    active BOOLEAN DEFAULT true,
    max_crawl_urls INTEGER DEFAULT 1000,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Crawl sessions: Each crawl run
CREATE TABLE crawl_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    site_id UUID REFERENCES sites(id) ON DELETE CASCADE,
    status VARCHAR(20) DEFAULT 'pending',
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    total_urls INTEGER DEFAULT 0,
    successful_urls INTEGER DEFAULT 0,
    failed_urls INTEGER DEFAULT 0,
    error_message TEXT
);

-- URL analysis: Individual page data
CREATE TABLE url_analysis (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID REFERENCES crawl_sessions(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    status_code VARCHAR(10) NOT NULL,
    title TEXT,
    meta_description TEXT,
    h1_tag TEXT,
    word_count INTEGER DEFAULT 0,
    internal_links INTEGER DEFAULT 0,
    external_links INTEGER DEFAULT 0,
    images INTEGER DEFAULT 0,
    images_without_alt INTEGER DEFAULT 0,
    load_time_ms INTEGER DEFAULT 0,
    crawled_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- SEO issues: Detected problems
CREATE TABLE seo_issues (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url_analysis_id UUID REFERENCES url_analysis(id) ON DELETE CASCADE,
    issue_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) DEFAULT 'medium',
    description TEXT,
    recommendation TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Site metrics: Summary statistics
CREATE TABLE site_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID REFERENCES crawl_sessions(id) ON DELETE CASCADE,
    metric_name VARCHAR(100) NOT NULL,
    metric_value DECIMAL(12,4) NOT NULL,
    metric_date DATE DEFAULT CURRENT_DATE
);

-- Create indexes for performance
CREATE INDEX idx_sites_active ON sites(active);
CREATE INDEX idx_crawl_sessions_site_id ON crawl_sessions(site_id);
CREATE INDEX idx_url_analysis_session_id ON url_analysis(session_id);
CREATE INDEX idx_seo_issues_url_analysis_id ON seo_issues(url_analysis_id);

-- Insert sample data
INSERT INTO sites (domain, name, base_url, max_crawl_urls) VALUES
('example.com', 'Example Website', 'https://example.com', 500),
('httpbin.org', 'HTTPBin Test Site', 'https://httpbin.org', 100);

-- Create a simple view for dashboard
CREATE VIEW v_site_health AS
SELECT 
    s.domain,
    s.name,
    cs.started_at as last_crawl,
    cs.total_urls,
    cs.successful_urls,
    cs.status as crawl_status
FROM sites s
LEFT JOIN crawl_sessions cs ON s.id = cs.site_id
WHERE cs.started_at = (
    SELECT MAX(started_at) 
    FROM crawl_sessions 
    WHERE site_id = s.id
)
OR cs.started_at IS NULL;