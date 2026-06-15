# System Architecture

The project utilizes a hybrid, decoupled architecture, separating the research layer from the production client layer.

## Architecture Diagram

```mermaid
graph TD
    subgraph Frontend Layer
        A[Streamlit Dashboard\nport: 8501]
        B[Compact HTML/JS Client\nServed via API]
    end

    subgraph API Layer
        C[FastAPI Server\nport: 8000]
    end

    subgraph Core Engine Layer
        D[ARIMA Modeling\nutils/research_models.py]
        E[Data Preprocessing & EDA\nutils/research_data.py]
        F[Map Renderer\nutils/city_map.py]
    end

    subgraph Storage Layer
        G[(CSV Files\nMaster Traffic Data)]
        H[(SQLite DB\nLive Snapshots)]
    end

    A --> D
    A --> E
    A --> F
    
    B -- REST API --> C
    C --> D
    C --> E
    C --> F

    D --> G
    E --> G
    F --> G
    F --> H
```

## Components Breakdown

1. **Frontend Layer:**
   - **Streamlit:** Python-based UI for deep research, running on port 8501.
   - **Compact Dashboard:** Static HTML/JS UI running completely within the browser, fetching JSON from FastAPI.
2. **API Layer:**
   - **FastAPI:** High-performance async Python framework routing HTTP requests and executing background tasks.
3. **Core Engine Layer:**
   - **ARIMA Module:** Leverages `statsmodels` for time-series forecasting.
   - **Map Module:** Uses `folium` to generate HTML strings containing interactive Leaflet.js maps.
4. **Storage Layer:**
   - Static `.csv` files for traffic history.
   - Local SQLite database `live_history.db` for automated live updates.
