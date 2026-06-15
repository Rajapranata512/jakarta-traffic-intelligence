# Project Overview

## Project Name
Real-Time Traffic Congestion Web Mapping Using Statistical Time-Series Regression Model

## Project Summary
This project is an academic research implementation aimed at mapping and predicting real-time traffic congestion in Jakarta. It utilizes a statistical time-series regression approach, specifically the ARIMA (Auto Regressive Integrated Moving Average) model, combined with an interactive web mapping interface to visualize current and future traffic conditions across various road segments.

## Main Objective
To provide an alternative, lightweight, and highly accurate real-time traffic prediction system that relies on robust statistical models rather than resource-heavy machine learning or deep learning architectures.

## System Purpose
The system is designed to process hourly traffic volume and speed data, perform Exploratory Data Analysis (EDA), automatically fit an ARIMA model to the selected road segment, evaluate its accuracy, and render the results on a live interactive map. This serves as a decision-support tool for road users and city authorities.

## Expected Final Output
A fully functional hybrid web application consisting of:
1.  **Research Dashboard (Streamlit):** For researchers to analyze datasets, tune models, and view detailed diagnostics.
2.  **Premium Web Client (FastAPI + HTML/JS):** A fast, compact, and aesthetic user interface built for public deployment, consuming RESTful APIs to display interactive maps, predictions, and real-time live overlays.
