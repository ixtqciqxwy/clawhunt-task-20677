CREATE TABLE IF NOT EXISTS buoys (
    id text PRIMARY KEY,
    payload jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS work_orders (
    id text PRIMARY KEY,
    payload jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS reservations (
    id text PRIMARY KEY,
    payload jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS inventory_items (
    id text PRIMARY KEY,
    payload jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS telemetry_readings (
    id text PRIMARY KEY,
    payload jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS audit_events (
    id text PRIMARY KEY,
    payload jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS buoys_region_idx ON buoys ((payload ->> 'region'));
CREATE INDEX IF NOT EXISTS buoys_status_idx ON buoys ((payload ->> 'status'));
CREATE INDEX IF NOT EXISTS work_orders_crew_idx ON work_orders ((payload ->> 'crew_id'));
CREATE INDEX IF NOT EXISTS reservations_order_idx ON reservations ((payload ->> 'order_id'));

INSERT INTO buoys (id, payload) VALUES ('BY-001', '{"battery_pct": 51, "depth_m": "8.375", "id": "BY-001", "inspected_at": "2025-02-15T09:00:00Z", "lamp_intensity_cd": 925, "last_seen_at": "2026-01-02T08:00:00Z", "latitude": 30.817, "longitude": 121.221, "mooring_type": "chain", "name": "North Channel Buoy 01", "region": "north", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-002', '{"battery_pct": 64, "depth_m": "8.750", "id": "BY-002", "inspected_at": "2025-03-15T09:00:00Z", "lamp_intensity_cd": 950, "last_seen_at": "2026-01-03T08:00:00Z", "latitude": 30.834, "longitude": 121.242, "mooring_type": "elastic", "name": "East Channel Buoy 02", "region": "east", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-003', '{"battery_pct": 77, "depth_m": "9.125", "id": "BY-003", "inspected_at": "2025-04-15T09:00:00Z", "lamp_intensity_cd": 975, "last_seen_at": "2026-01-04T08:00:00Z", "latitude": 30.851, "longitude": 121.263, "mooring_type": "chain", "name": "South Channel Buoy 03", "region": "south", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-004', '{"battery_pct": 90, "depth_m": "9.500", "id": "BY-004", "inspected_at": "2025-05-15T09:00:00Z", "lamp_intensity_cd": 1000, "last_seen_at": "2026-01-05T08:00:00Z", "latitude": 30.868, "longitude": 121.284, "mooring_type": "elastic", "name": "West Channel Buoy 04", "region": "west", "status": "maintenance", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-005', '{"battery_pct": 42, "depth_m": "9.875", "id": "BY-005", "inspected_at": "2025-06-15T09:00:00Z", "lamp_intensity_cd": 1025, "last_seen_at": "2026-01-06T08:00:00Z", "latitude": 30.885, "longitude": 121.305, "mooring_type": "chain", "name": "North Channel Buoy 05", "region": "north", "status": "offline", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-006', '{"battery_pct": 55, "depth_m": "10.250", "id": "BY-006", "inspected_at": "2025-07-15T09:00:00Z", "lamp_intensity_cd": 1050, "last_seen_at": "2026-01-07T08:00:00Z", "latitude": 30.902, "longitude": 121.326, "mooring_type": "elastic", "name": "East Channel Buoy 06", "region": "east", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-007', '{"battery_pct": 68, "depth_m": "10.625", "id": "BY-007", "inspected_at": "2025-08-15T09:00:00Z", "lamp_intensity_cd": 1075, "last_seen_at": "2026-01-08T08:00:00Z", "latitude": 30.919, "longitude": 121.347, "mooring_type": "chain", "name": "South Channel Buoy 07", "region": "south", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-008', '{"battery_pct": 81, "depth_m": "11.000", "id": "BY-008", "inspected_at": "2025-09-15T09:00:00Z", "lamp_intensity_cd": 1100, "last_seen_at": "2026-01-09T08:00:00Z", "latitude": 30.936, "longitude": 121.368, "mooring_type": "elastic", "name": "West Channel Buoy 08", "region": "west", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-009', '{"battery_pct": 94, "depth_m": "11.375", "id": "BY-009", "inspected_at": "2025-10-15T09:00:00Z", "lamp_intensity_cd": 1125, "last_seen_at": "2026-01-01T08:00:00Z", "latitude": 30.953, "longitude": 121.389, "mooring_type": "chain", "name": "North Channel Buoy 09", "region": "north", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-010', '{"battery_pct": 46, "depth_m": "11.750", "id": "BY-010", "inspected_at": "2025-11-15T09:00:00Z", "lamp_intensity_cd": 1150, "last_seen_at": "2026-01-02T08:00:00Z", "latitude": 30.97, "longitude": 121.41, "mooring_type": "elastic", "name": "East Channel Buoy 10", "region": "east", "status": "maintenance", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-011', '{"battery_pct": 59, "depth_m": "12.125", "id": "BY-011", "inspected_at": "2025-12-15T09:00:00Z", "lamp_intensity_cd": 1175, "last_seen_at": "2026-01-03T08:00:00Z", "latitude": 30.987, "longitude": 121.431, "mooring_type": "chain", "name": "South Channel Buoy 11", "region": "south", "status": "offline", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-012', '{"battery_pct": 72, "depth_m": "12.500", "id": "BY-012", "inspected_at": "2025-01-15T09:00:00Z", "lamp_intensity_cd": 1200, "last_seen_at": "2026-01-04T08:00:00Z", "latitude": 31.004, "longitude": 121.452, "mooring_type": "elastic", "name": "West Channel Buoy 12", "region": "west", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-013', '{"battery_pct": 85, "depth_m": "12.875", "id": "BY-013", "inspected_at": "2025-02-15T09:00:00Z", "lamp_intensity_cd": 1225, "last_seen_at": "2026-01-05T08:00:00Z", "latitude": 31.021, "longitude": 121.473, "mooring_type": "chain", "name": "North Channel Buoy 13", "region": "north", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-014', '{"battery_pct": 98, "depth_m": "13.250", "id": "BY-014", "inspected_at": "2025-03-15T09:00:00Z", "lamp_intensity_cd": 1250, "last_seen_at": "2026-01-06T08:00:00Z", "latitude": 31.038, "longitude": 121.494, "mooring_type": "elastic", "name": "East Channel Buoy 14", "region": "east", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-015', '{"battery_pct": 50, "depth_m": "13.625", "id": "BY-015", "inspected_at": "2025-04-15T09:00:00Z", "lamp_intensity_cd": 1275, "last_seen_at": "2026-01-07T08:00:00Z", "latitude": 31.055, "longitude": 121.515, "mooring_type": "chain", "name": "South Channel Buoy 15", "region": "south", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-016', '{"battery_pct": 63, "depth_m": "14.000", "id": "BY-016", "inspected_at": "2025-05-15T09:00:00Z", "lamp_intensity_cd": 1300, "last_seen_at": "2026-01-08T08:00:00Z", "latitude": 31.072, "longitude": 121.536, "mooring_type": "elastic", "name": "West Channel Buoy 16", "region": "west", "status": "maintenance", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-017', '{"battery_pct": 76, "depth_m": "14.375", "id": "BY-017", "inspected_at": "2025-06-15T09:00:00Z", "lamp_intensity_cd": 1325, "last_seen_at": "2026-01-09T08:00:00Z", "latitude": 31.089, "longitude": 121.557, "mooring_type": "chain", "name": "North Channel Buoy 17", "region": "north", "status": "offline", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-018', '{"battery_pct": 89, "depth_m": "14.750", "id": "BY-018", "inspected_at": "2025-07-15T09:00:00Z", "lamp_intensity_cd": 1350, "last_seen_at": "2026-01-01T08:00:00Z", "latitude": 31.106, "longitude": 121.578, "mooring_type": "elastic", "name": "East Channel Buoy 18", "region": "east", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-019', '{"battery_pct": 41, "depth_m": "15.125", "id": "BY-019", "inspected_at": "2025-08-15T09:00:00Z", "lamp_intensity_cd": 1375, "last_seen_at": "2026-01-02T08:00:00Z", "latitude": 31.123, "longitude": 121.599, "mooring_type": "chain", "name": "South Channel Buoy 19", "region": "south", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-020', '{"battery_pct": 54, "depth_m": "15.500", "id": "BY-020", "inspected_at": "2025-09-15T09:00:00Z", "lamp_intensity_cd": 1400, "last_seen_at": "2026-01-03T08:00:00Z", "latitude": 31.14, "longitude": 121.62, "mooring_type": "elastic", "name": "West Channel Buoy 20", "region": "west", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-021', '{"battery_pct": 67, "depth_m": "15.875", "id": "BY-021", "inspected_at": "2025-10-15T09:00:00Z", "lamp_intensity_cd": 1425, "last_seen_at": "2026-01-04T08:00:00Z", "latitude": 31.157, "longitude": 121.641, "mooring_type": "chain", "name": "North Channel Buoy 21", "region": "north", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-022', '{"battery_pct": 80, "depth_m": "16.250", "id": "BY-022", "inspected_at": "2025-11-15T09:00:00Z", "lamp_intensity_cd": 1450, "last_seen_at": "2026-01-05T08:00:00Z", "latitude": 31.174, "longitude": 121.662, "mooring_type": "elastic", "name": "East Channel Buoy 22", "region": "east", "status": "maintenance", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-023', '{"battery_pct": 93, "depth_m": "16.625", "id": "BY-023", "inspected_at": "2025-12-15T09:00:00Z", "lamp_intensity_cd": 1475, "last_seen_at": "2026-01-06T08:00:00Z", "latitude": 31.191, "longitude": 121.683, "mooring_type": "chain", "name": "South Channel Buoy 23", "region": "south", "status": "offline", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO buoys (id, payload) VALUES ('BY-024', '{"battery_pct": 45, "depth_m": "17.000", "id": "BY-024", "inspected_at": "2025-01-15T09:00:00Z", "lamp_intensity_cd": 1500, "last_seen_at": "2026-01-07T08:00:00Z", "latitude": 31.208, "longitude": 121.704, "mooring_type": "elastic", "name": "West Channel Buoy 24", "region": "west", "status": "active", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('LAMP-LED-01', '{"name": "LED lamp module", "quantity_on_hand": 18, "reorder_point": 4, "reserved": 2, "sku": "LAMP-LED-01", "unit": "each"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('BAT-LIPO-02', '{"name": "Lithium battery pack", "quantity_on_hand": 12, "reorder_point": 3, "reserved": 1, "sku": "BAT-LIPO-02", "unit": "each"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('CHAIN-GALV-03', '{"name": "Galvanized mooring chain", "quantity_on_hand": 40, "reorder_point": 8, "reserved": 5, "sku": "CHAIN-GALV-03", "unit": "metre"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('SENSOR-TILT-04', '{"name": "Tilt sensor", "quantity_on_hand": 9, "reorder_point": 2, "reserved": 0, "sku": "SENSOR-TILT-04", "unit": "each"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('SOLAR-PANEL-05', '{"name": "Solar panel", "quantity_on_hand": 7, "reorder_point": 2, "reserved": 1, "sku": "SOLAR-PANEL-05", "unit": "each"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('SEAL-KIT-06', '{"name": "Watertight seal kit", "quantity_on_hand": 25, "reorder_point": 5, "reserved": 3, "sku": "SEAL-KIT-06", "unit": "kit"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('ANTENNA-07', '{"name": "Telemetry antenna", "quantity_on_hand": 11, "reorder_point": 2, "reserved": 0, "sku": "ANTENNA-07", "unit": "each"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO inventory_items (id, payload) VALUES ('SHACKLE-08', '{"name": "Mooring shackle", "quantity_on_hand": 60, "reorder_point": 10, "reserved": 6, "sku": "SHACKLE-08", "unit": "each"}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO work_orders (id, payload) VALUES ('WO-SEED-001', '{"buoy_id": "BY-004", "crew_id": "CREW-A", "id": "WO-SEED-001", "notes": "Seed maintenance window", "priority": "high", "scheduled_end": "2026-01-12T10:00:00Z", "scheduled_start": "2026-01-12T08:00:00Z", "status": "scheduled", "title": "Inspect lamp and battery", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
INSERT INTO work_orders (id, payload) VALUES ('WO-SEED-002', '{"buoy_id": "BY-005", "crew_id": "CREW-B", "id": "WO-SEED-002", "notes": "Seed maintenance window", "priority": "critical", "scheduled_end": "2026-01-12T13:00:00Z", "scheduled_start": "2026-01-12T11:00:00Z", "status": "open", "title": "Restore telemetry link", "version": 1}'::jsonb) ON CONFLICT (id) DO NOTHING;
