-- 1. Ob'ektlar (Proyektlar) jadvali
CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    region VARCHAR(100),
    target_deadline TIMESTAMP NOT NULL,
    budget DECIMAL(15, 2)
);

-- 2. Ierarxik Hududlar (Zonalar) jadvali
CREATE TABLE zones (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    parent_id INTEGER REFERENCES zones(id), -- Blok -> Qavat -> Zona daraxti
    zone_name VARCHAR(100) NOT NULL,
    zone_tag VARCHAR(100) UNIQUE NOT NULL -- Masalan: YUN-A-04-BETON
);

-- 3. Ishchilar jadvali
CREATE TABLE workers (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(100),
    daily_norm DECIMAL(10, 2), -- Kunlik ish normasi (m3 yoki m2)
    current_zone_id INTEGER REFERENCES zones(id)
);

-- 4. Davomat va Telemetriya Loglari (AI Kamera & Beacon ma'lumotlari)
CREATE TABLE telemetry_logs (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES projects(id),
    zone_tag VARCHAR(100) REFERENCES zones(zone_tag),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    active_workers_count INTEGER,
    safety_violations INTEGER,
    progress_percentage DECIMAL(5, 2)
);
