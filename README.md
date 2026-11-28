# EduPredict

EduPredict is a full-stack student performance prediction and academic-risk analysis project built with Next.js, FastAPI, and Scikit-learn.

## Dataset

The application uses the official UCI Student Performance dataset (Dataset ID 320), Portuguese subject, 649 records. Source: https://archive.ics.uci.edu/dataset/320/student-performance

The preserved file is `data/student-por.csv`.

## Actual model results

The 80:20 test split with `random_state=42` produced:

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Linear Regression | 0.7462 | 1.1547 | 0.8633 |
| Decision Tree | 0.8146 | 1.4323 | 0.7896 |
| Random Forest | 0.7988 | 1.3098 | 0.8241 |

Selected model: Linear Regression.

## Local setup

### Python environment

```powershell
cd C:\Users\user\Desktop\project
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

### Download official dataset

```powershell
python -c "from ucimlrepo import fetch_ucirepo; import pandas as pd; d=fetch_ucirepo(id=320); z=pd.concat([d.data.features,d.data.targets],axis=1); z.to_csv('data/student-por.csv',sep=';',index=False)"
```

### Train model

```powershell
python ml/train.py
python ml/eda.py
```

### Start backend

```powershell
cd C:\Users\user\Desktop\project
python -m uvicorn backend.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### Start frontend

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

Frontend: http://localhost:3000

## API

- `GET /health`
- `POST /predict`
- `GET /model-info`
- `GET /analytics`

## Prediction risk thresholds

- Low: predicted grade >= 12
- Moderate: predicted grade >= 10 and < 12
- High: predicted grade < 10

These are project-defined academic-support thresholds, not official institutional rules or ML probabilities.

## PDF dataset workflow

1. Open `http://localhost:3000/upload`.
2. Download the sample PDF template or provide a selectable-text PDF table.
3. Required columns: `studytime`, `failures`, `absences`, `G1`, `G2`. Optional columns: `student_id`, `G3`.
4. Only PDF files up to 10 MB are accepted. OCR/image-only PDFs are not supported.
5. The backend extracts the table, validates each record, predicts G3, preserves invalid rows, generates a PDF report and attempts one summary email.

## Resend configuration

Set these backend environment variables before deployment:

```text
RESEND_API_KEY=re_...
NOTIFICATION_EMAIL=subhankarmatia334@gmail.com
EMAIL_FROM=EduPredict <onboarding@your-resend-domain>
NEXT_PUBLIC_API_URL=https://your-api-domain
```

Never place `RESEND_API_KEY` in Next.js frontend code or `NEXT_PUBLIC_*` variables. For local testing, configure the variables in the backend process environment. Email failures preserve the completed analysis and expose a retry action; retry will not resend after successful delivery.

## PDF API

- `POST /upload-pdf`
- `GET /reports/{analysis_id}`
- `GET /sample-student-pdf`
- `POST /retry-email/{analysis_id}`
