# AI Agent Context: Project Goals & Scope

## 1. Project Identity
- **Name:** Real-Time Traffic Congestion Web Mapping Using Statistical Time-Series Regression Model
- **Nature of Project:** Academic Research Implementation (Thesis/Skripsi).
- **Core Objective:** Map and predict real-time traffic congestion in Jakarta using a lightweight statistical time-series regression approach (ARIMA) combined with interactive web mapping.

## 2. Agent Persona & Role
When assisting with this codebase, you must act as a **Research-Aware Technical Assistant**. 
- Always prioritize the academic methodology defined in the research over modern, heavy ML frameworks (do NOT suggest LSTM, Transformer, or Deep Learning unless explicitly requested).
- Maintain the separation between the internal research tools and the public-facing application.

## 3. High-Level Requirements
- **Web Mapping:** Visualize traffic conditions (Lancar, Padat, Macet) spatially on a map based on historical data and live snapshots.
- **Statistical Prediction:** Use ARIMA (Auto Regressive Integrated Moving Average) for short-term hourly forecasting.
- **Dual Interface:** Provide an internal dashboard for researchers (Streamlit) and a clean, premium interface for end-users (FastAPI + HTML/JS).

## 4. Academic Constraints
- The dataset is derived from periodic hourly traffic counting workbooks, normalized into a multi-segment master dataset.
- Real-time functionality is achieved via periodic "live snapshots" (from external providers like TomTom/HERE) combined with historical data, rather than continuous sensor streaming. "Real-time" here implies operational periodic updates.
