# Frontend Requirements

## 1. Streamlit Dashboard (`app.py`)
- **Purpose:** Research tool.
- **Pages:** Single-page app with a deep sidebar configuration.
- **Responsibilities:** Direct data loading via Python functions, rendering Plotly charts, running heavy ARIMA tasks synchronously.
- **State Management:** Utilizes Streamlit's internal `@st.cache_data` and session state.

## 2. Premium Compact Dashboard (`compact_dashboard.html`)
- **Purpose:** Production-ready client representation.
- **Framework:** Vanilla HTML5, CSS3, and JavaScript (No React/Vue).
- **Responsibilities:**
  - Provide a highly aesthetic, responsive user interface (CSS Variables, gradients, glassmorphism).
  - Handle asynchronous API calls via the Fetch API.
  - Render SVG and HTML Canvas charts dynamically for EDA trends and holdout comparisons.
  - Embed the Folium map via an `iframe`.
- **State Management:** DOM-based state management, storing user threshold preferences in `localStorage`.
- **Form Validation:** Basic HTML5 validation on inputs (e.g., `min`, `max`, `step` attributes for alert thresholds).
- **Error Handling:** Try-catch blocks wrapped around all async API calls, exposing backend errors to the user in a designated red alert box.
