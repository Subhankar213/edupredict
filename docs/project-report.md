# EduPredict – Project Report

## Cover Page

**Project Title:** EduPredict – A Machine Learning-Based Student Performance Prediction and Academic Risk Analysis System

**Student Name:** ____________________  
**College:** ____________________  
**Course:** B.Tech Computer Science  
**Internship Topic:** Python and Machine Learning  
**Supervisor:** ____________________  
**Academic Year:** ____________________

## Abstract

EduPredict is a full-stack academic analytics application that predicts a student's final grade using the UCI Portuguese Student Performance dataset. It compares Linear Regression, Decision Tree Regression and Random Forest Regression, selects the best test-set model, and presents the prediction with a project-defined academic-support risk category.

## 1. Introduction

Early academic-risk identification can help students and educators plan support. EduPredict provides a transparent, data-driven estimation interface using previous academic records and study behavior.

## 2. Problem Statement

Traditional academic review may identify risk late. This project predicts G3 using five inputs and communicates uncertainty as indicative support information rather than a guarantee.

## 3. Objectives

- Retrieve and inspect the official UCI dataset.
- Build a leakage-safe Scikit-learn pipeline.
- Compare three regression algorithms.
- Provide real metrics and dataset-derived analytics.
- Offer a responsive FastAPI and Next.js application.

## 4. Dataset

UCI Machine Learning Repository, Student Performance Dataset, ID 320. The Portuguese subject dataset contains 649 records. The local source is `data/student-por.csv`; it is preserved with semicolon separators.

### Selected features

`studytime`, `failures`, `absences`, `G1`, `G2`

### Target

`G3`, final grade on a 0–20 scale.

## 5. Technologies

Next.js, React, TypeScript, Tailwind CSS, Recharts, Lucide React, FastAPI, Pydantic, Pandas, NumPy, Scikit-learn, Matplotlib, Seaborn and Joblib.

## 6. System Architecture

The Next.js frontend calls the FastAPI REST API. FastAPI loads a saved Joblib pipeline and the local CSV for analytics. The pipeline is created from a training script, not retrained during prediction requests.

## 7. Preprocessing and Training

Five features were selected and G3 was used as the target. Missing values and duplicate records were inspected. An 80:20 train/test split was used with `random_state=42`. A Scikit-learn Pipeline applied StandardScaler before each model.

## 8. Evaluation Results

Actual test-set results:

- Linear Regression: MAE 0.7462, RMSE 1.1547, R² 0.8633
- Decision Tree: MAE 0.8146, RMSE 1.4323, R² 0.7896
- Random Forest: MAE 0.7988, RMSE 1.3098, R² 0.8241

Linear Regression was selected because it achieved the highest test R² and lowest MAE and RMSE.

## 9. Application Modules

Dashboard, Prediction, Analytics, Model Insights and About Project.

## 10. Screenshots

Add application screenshots here after local visual verification:

- Dashboard screenshot
- Prediction form and result
- Analytics charts
- Model comparison
- FastAPI Swagger documentation

## 11. Testing

Test dataset loading, model training, health endpoint, valid prediction, invalid input, frontend navigation and Next.js production build.

## 12. Deployment

Use separate Vercel projects: `edupredict-frontend` with root `frontend`, and `edupredict-api` with root `backend`. Set `NEXT_PUBLIC_API_URL` to the deployed API URL. Configure backend CORS for the deployed frontend origin.

## 13. Limitations

The dataset is limited to a Portuguese student population and does not capture every personal or institutional factor. Predictions can be wrong. R² and error metrics describe test performance, not guaranteed individual outcomes.

## 14. Future Scope

Possible extensions include broader datasets, longitudinal records, explainability visualisations and institutional analytics. Authentication and databases should only be added when required.

## 15. Conclusion

EduPredict demonstrates a complete ML workflow from official data retrieval to model comparison, API serving and a professional analytical frontend.

## References

- UCI Machine Learning Repository: https://archive.ics.uci.edu/dataset/320/student-performance
- Cortez and Silva, 2008, *Using Data Mining to Predict Secondary School Student Performance*
- Scikit-learn, FastAPI and Next.js official documentation
