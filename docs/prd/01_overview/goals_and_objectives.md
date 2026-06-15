# Goals and Objectives

The project goals are divided into three distinct categories: Product, Technical, and Research.

| Category | Goal / Objective |
| :--- | :--- |
| **Product Goals** | 1. Deliver an intuitive, interactive traffic map for end-users.<br>2. Provide real-time alerts and traffic status (Lancar, Padat, Macet).<br>3. Serve a compact, aesthetic dashboard suitable for public access (Vercel deployment). |
| **Technical Goals** | 1. Develop a hybrid architecture separating the research tool (Streamlit) from the API provider (FastAPI).<br>2. Automate background data collection (Live Snapshots) using PowerShell schedulers.<br>3. Ensure the ARIMA implementation is robust, handling missing data gracefully through interpolation. |
| **Research Objectives** | 1. Validate the performance of the ARIMA model on Jakarta traffic data using an 80:20 Train/Test split.<br>2. Achieve acceptable error rates evaluated through RMSE, MAE, and MAPE.<br>3. Prove that a statistical regression approach can offer competitive short-term forecasting capabilities with fewer computational requirements than Deep Learning. |
