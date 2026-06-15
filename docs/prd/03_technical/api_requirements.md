# API Requirements

The backend utilizes FastAPI to provide RESTful endpoints for the frontend.

## 1. Summary Endpoint
- **Path:** `/v1/summary`
- **Method:** `GET`
- **Purpose:** Return general dataset statistics.
- **Response:** JSON containing `rows`, `roads`, `directions`, `date_start`, `date_end`.

## 2. Roads Endpoint
- **Path:** `/v1/roads`
- **Method:** `GET`
- **Purpose:** Return a list of available roads for the dropdown menu.
- **Response:** JSON containing a list of strings (`roads`).

## 3. Snapshot Compact
- **Path:** `/v1/snapshot/compact`
- **Method:** `GET`
- **Parameters:** `direction` (str), `source` (AUTO, LIVE, RESEARCH), `at` (str).
- **Purpose:** Retrieve citywide congestion data at a specific timestamp.
- **Response:** JSON containing summary and sorted rows of road metrics.

## 4. EDA Compact
- **Path:** `/v1/eda/compact`
- **Method:** `GET`
- **Parameters:** `road_name`, `direction`, `target`, `city_limit`.
- **Purpose:** Return correlations, peak hours, and citywide trends for the EDA panel.
- **Response:** Nested JSON with `quality_metrics`, `correlation`, `citywide_trend`, `hourly_distribution`.

## 5. Road Study Compact
- **Path:** `/v1/road/{road_name}/study/compact`
- **Method:** `GET`
- **Parameters:** `direction`, `target`, `horizon`, `pmax`, `dmax`.
- **Purpose:** Execute the ARIMA model and return forecast metrics.
- **Response:** JSON containing `order`, `train_size`, `test_size`, `metrics` (RMSE, MAE, MAPE), and `forecast` array.
- **Error:** `400 Bad Request` if data is insufficient for modeling.

## 6. Map Renderer
- **Path:** `/client/map`
- **Method:** `GET`
- **Purpose:** Renders the Folium HTML map.
- **Response:** Pure `text/html`.
