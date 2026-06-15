# Research Context

## Research Background
According to the INRIX 2024 Global Traffic Scorecard, Jakarta ranks 7th globally in traffic congestion. The average driver loses 89 hours per year due to delays, a significant 37% increase from 2023. These delays cause massive economic losses (up to 100 trillion Rupiah annually), increase vehicle emissions, and severely disrupt daily mobility. Although the government has implemented policies like the odd-even rule and expanded public transit (MRT), traffic congestion remains a critical problem, especially on the outskirts of the city.

## Academic Context
Previous studies have tackled this issue using complex Machine Learning (e.g., SVR) and Deep Learning algorithms (e.g., RNN, LSTM, CNN). However, these approaches share limitations:
- They require massive, highly representative datasets.
- They have high complexity and demand extensive manual parameter tuning.
- They are often resource-intensive to deploy in real-time environments.

## Research Motivation
To overcome the limitations of complex AI models, this research focuses on the **ARIMA (Auto Regressive Integrated Moving Average)** model. ARIMA is a statistical time-series regression method that is relatively simple but highly capable of producing accurate and stable short-term forecasts under various traffic conditions with minimal computational resources.

## How the Project Supports the Research
The codebase completely operationalizes the research methodology by:
1.  Automating the data preprocessing and time-series aggregation.
2.  Implementing the statistical tests required by ARIMA (ADF Test, ACF/PACF, Ljung-Box).
3.  Bridging the gap between a pure mathematical model and a practical tool via an interactive Web API and Dashboard (Streamlit & Leaflet/Folium).
