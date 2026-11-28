# Viva Preparation Guide

## Project summary

EduPredict predicts G3, the final Portuguese-course grade from 0–20, using study time, failures, absences, G1 and G2. It is a complete ML and web application.

## Dataset

Use the official UCI dataset ID 320. It has 649 Portuguese subject records. The original CSV is preserved locally as a semicolon-separated file.

## Preprocessing

We select only the five required features and G3. We inspect missing values and duplicates, split 80:20 with `random_state=42`, and use a Scikit-learn Pipeline with scaling to prevent leakage.

## Algorithms

Linear Regression models a linear relationship; Decision Tree learns threshold-based partitions; Random Forest combines many trees. Our held-out test metrics selected Linear Regression.

## Metrics

MAE is average absolute error. RMSE emphasises larger errors. R² measures explained variance. These are not percentage accuracy and must not be presented as guarantees.

## Architecture

React/Next.js sends JSON to FastAPI. FastAPI loads the saved pipeline and returns the clipped grade, percentage, risk category and recommendation. Normal prediction requests do not retrain or fetch UCI data.

## Risk categories

Low >=12, Moderate >=10 and <12, High <10. These are project-defined thresholds for support—not institutional rules or probabilities.

## Limitations

The population and features are limited, individual results may differ, and the model could not account for unmeasured factors.
