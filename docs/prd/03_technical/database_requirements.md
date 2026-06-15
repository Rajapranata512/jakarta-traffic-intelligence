# Database Requirements

The project uses a lightweight file-based storage mechanism rather than a traditional RDBMS (like PostgreSQL or MySQL).

## 1. Historical Data Storage (CSVs)
- **Format:** Comma-Separated Values (`.csv`).
- **Location:** `data/` directory.
- **Purpose:** Stores the massive baseline historical traffic data provided by transportation authorities. Loaded into memory via Pandas.
- **Primary Fields:** `datetime`, `road_name`, `direction`, `vehicle_total`, `vol_smp`, `avg_speed`, `latitude`, `longitude`.

## 2. Live History Database (SQLite)
- **Format:** SQLite (`live_history.db`).
- **Purpose:** Stores live snapshots pulled from external APIs (TomTom/HERE) via background scheduled tasks.
- **Tables:**
  1. `snapshots`
     - `id` (Primary Key)
     - `fetched_at` (Timestamp)
     - `provider` (Text)
     - `road_match_count` (Integer)
  2. `snapshot_roads`
     - `id` (Primary Key)
     - `snapshot_id` (Foreign Key -> snapshots.id)
     - `road_name` (Text)
     - `live_speed` (Float)
     - `live_status` (Text)

## 3. Local Cache Storage
- **`data/road_centerlines.json`**: Stores geographic polylines for roads to dramatically speed up map rendering (eliminating the need for live geocoding).

## 4. Recommendations for Future Scaling
*(Assumption: If the project scales beyond Jakarta or requires long-term multi-year data retention)*
- **Database Schema:** Migrate to PostgreSQL. Use TimescaleDB extension for efficient time-series queries.
- **ORM:** Introduce SQLAlchemy or SQLModel in the FastAPI layer to manage relationships between road metadata and time-series metrics.
