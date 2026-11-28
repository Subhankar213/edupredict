from pathlib import Path
import json
import csv as csv_mod
import joblib
import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from io import BytesIO, StringIO
from datetime import datetime, timezone
from os import getenv
import re
import uuid
import httpx
import pdfplumber
from fastapi import File, UploadFile
from starlette.responses import Response
from importlib import import_module

try:
    colors = import_module("reportlab.lib.colors")
    A4 = import_module("reportlab.lib.pagesizes").A4
    getSampleStyleSheet = import_module("reportlab.lib.styles").getSampleStyleSheet
    ParagraphStyle = import_module("reportlab.lib.styles").ParagraphStyle
    platypus = import_module("reportlab.platypus")
    SimpleDocTemplate = platypus.SimpleDocTemplate
    Paragraph = platypus.Paragraph
    Spacer = platypus.Spacer
    Table = platypus.Table
    TableStyle = platypus.TableStyle
    PageBreak = platypus.PageBreak
except ModuleNotFoundError:
    raise RuntimeError("The 'reportlab' package is required. Install it with 'pip install reportlab'.")

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "backend" / "model" / "student_pipeline.joblib"
METRICS_PATH = ROOT / "backend" / "model" / "model_metrics.json"
DATA_PATH = ROOT / "data" / "student-por.csv"
FEATURES = ["studytime", "failures", "absences", "G1", "G2"]

FRONTEND_ORIGIN = getenv("FRONTEND_ORIGIN", "http://localhost:3000")
allowed_origins = ["http://localhost:3000", FRONTEND_ORIGIN]
allowed_origins = [origin for origin in dict.fromkeys(allowed_origins) if origin]

app = FastAPI(title="EduPredict API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PredictionInput(BaseModel):
    studytime: int = Field(ge=1, le=4)
    failures: int = Field(ge=0, le=4)
    absences: int = Field(ge=0, le=93)
    G1: int = Field(ge=0, le=20)
    G2: int = Field(ge=0, le=20)

try:
    model = joblib.load(MODEL_PATH) if MODEL_PATH.exists() else None
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else None
except Exception:
    model = None
    metrics = None

try:
    data = pd.read_csv(DATA_PATH, sep=";") if DATA_PATH.exists() else None
except Exception:
    data = None

# ---------------------------------------------------------------------------
# Risk & suggestion helpers (preserved from original)
# ---------------------------------------------------------------------------
def risk_and_suggestion(grade: float, payload):
    absences_val = payload.absences if hasattr(payload, "absences") else payload.get("absences", 0)
    failures_val = payload.failures if hasattr(payload, "failures") else payload.get("failures", 0)
    if grade >= 12:
        risk = "Low Risk"
        suggestion = "Maintain your study routine and continue reviewing previous-period strengths."
    elif grade >= 10:
        risk = "Moderate Risk"
        suggestion = "Use a regular study schedule, seek support on difficult topics, and monitor upcoming grades."
    else:
        risk = "High Risk"
        suggestion = "Create a focused weekly study plan, attend support sessions, reduce absences, and consult a teacher early."
    if absences_val >= 10:
        suggestion += " Prioritise improving attendance."
    if failures_val > 0:
        suggestion += " Address previous course gaps with targeted revision."
    return risk, suggestion

# ---------------------------------------------------------------------------
# Existing endpoints (PRESERVED)
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "healthy", "model_loaded": model is not None, "dataset_loaded": data is not None}

@app.post("/predict")
def predict(payload: PredictionInput):
    if model is None:
        raise HTTPException(status_code=503, detail="Model artifact is unavailable. Train the model first.")
    frame = pd.DataFrame([payload.model_dump()])[FEATURES]
    raw = float(model.predict(frame)[0])
    grade = round(max(0.0, min(20.0, raw)), 2)
    risk, suggestion = risk_and_suggestion(grade, payload)
    return {
        "predicted_grade": grade,
        "predicted_percentage": round(grade * 5, 2),
        "risk_category": risk,
        "improvement_suggestion": suggestion,
    }

@app.get("/model-info")
def model_info():
    if metrics is None:
        raise HTTPException(status_code=503, detail="Model metrics are unavailable.")
    selected = metrics["selected_model"]
    current = metrics["metrics"][selected]
    return {
        "selected_model": selected,
        "MAE": current["MAE"],
        "RMSE": current["RMSE"],
        "R2": current["R2"],
        "metrics": metrics["metrics"],
        "feature_importance": metrics["feature_importance"],
        "dataset": metrics["dataset"],
        "features": metrics["features"],
    }

@app.get("/analytics")
def analytics():
    if data is None:
        raise HTTPException(status_code=503, detail="Dataset is unavailable.")
    df = data
    grade_distribution = df["G3"].value_counts().sort_index()
    study = df.groupby("studytime")["G3"].mean().sort_index()
    failures = df.groupby("failures")["G3"].agg(["mean", "count"]).reset_index()
    absences_bins = pd.cut(df["absences"], bins=[-1, 4, 9, 20, 93], labels=["0–4", "5–9", "10–20", "21+"])
    attendance = df.assign(absence_band=absences_bins).groupby("absence_band", observed=True)["G3"].agg(["mean", "count"]).reset_index()

    return {
        "record_count": int(len(df)),
        "average_g3": round(float(df["G3"].mean()), 2),
        "average_studytime": round(float(df["studytime"].mean()), 2),
        "grade_distribution": [{"grade": int(k), "count": int(v)} for k, v in grade_distribution.items()],
        "studytime_analysis": [{"studytime": int(k), "average_g3": round(float(v), 2)} for k, v in study.items()],
        "failures_analysis": [{"failures": int(r.failures), "average_g3": round(float(r.mean), 2), "count": int(r.count)} for r in failures.itertuples()],
        "attendance_analysis": [{"band": str(r.absence_band), "average_g3": round(float(r.mean), 2), "count": int(r.count)} for r in attendance.itertuples()],
        "g1_relationship": [{"G1": int(r.G1), "G3": int(r.G3)} for r in df[["G1", "G3"]].drop_duplicates().itertuples(index=False)],
        "g2_relationship": [{"G2": int(r.G2), "G3": int(r.G3)} for r in df[["G2", "G3"]].drop_duplicates().itertuples(index=False)],
    }

# ---------------------------------------------------------------------------
# Constants & storage
# ---------------------------------------------------------------------------
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_PDF_SIZE = MAX_UPLOAD_SIZE
UPLOAD_ANALYSES: dict = {}
EMAIL_DELIVERED: set = set()

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".pdf", ".json", ".txt"}
SUPPORTED_MIME_TYPES = {
    "text/csv", "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/pdf", "application/json", "text/plain",
    "text/tab-separated-values",
}

COLUMN_ALIASES = {
    "studytime": ["studytime", "study_time", "weekly study time", "study time"],
    "failures": ["failures", "previous failures", "failure"],
    "absences": ["absences", "attendance", "absence", "days absent"],
    "G1": ["g1", "first period", "first-period grade", "period 1 grade"],
    "G2": ["g2", "second period", "second-period grade", "period 2 grade"],
    "G3": ["g3", "final grade", "final_grade", "period 3 grade"],
    "student_id": ["student_id", "student id", "id", "roll number", "roll_no"],
}

# ---------------------------------------------------------------------------
# Parsing helpers (preserved + extended)
# ---------------------------------------------------------------------------
def normalise_header(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).strip().lower()).strip()

def map_columns(headers):
    mapping = {}
    for column in headers:
        normal = normalise_header(column)
        for canonical, aliases in COLUMN_ALIASES.items():
            if normal in aliases or normal.replace(" ", "_") in aliases:
                mapping[str(column)] = canonical
                break
    return mapping

def parse_number(value):
    if value is None:
        return None
    text = re.sub(r"[^0-9.-]", "", str(value).replace(",", ""))
    if text in ("", "-", "."):
        return None
    try:
        return float(text)
    except ValueError:
        return None

def validate_row(row, index):
    errors = []
    limits = {"studytime": (1, 4), "failures": (0, 4), "absences": (0, 93), "G1": (0, 20), "G2": (0, 20)}
    result = {"row": index}
    for field, (minimum, maximum) in limits.items():
        value = parse_number(row.get(field))
        if value is None:
            errors.append(f"{field} is missing or non-numeric")
        elif not minimum <= value <= maximum:
            errors.append(f"{field} is outside {minimum}–{maximum}")
        else:
            result[field] = int(value) if value == int(value) else value
    if "G3" in row:
        actual = parse_number(row.get("G3"))
        if actual is not None:
            if 0 <= actual <= 20:
                result["actual_G3"] = round(actual, 2)
            else:
                errors.append("G3 is outside 0–20")
    if "student_id" in row:
        result["student_id"] = str(row["student_id"]).strip() if row["student_id"] is not None else None
    return result, errors

# ---------------------------------------------------------------------------
# Multi-format file extractors
# ---------------------------------------------------------------------------
def extract_csv(content: bytes) -> tuple[list[dict], list[str]]:
    """Extract records from CSV file."""
    warnings = []
    text = content.decode("utf-8-sig", errors="replace")
    # Detect delimiter
    sample = text[:2048]
    delimiter = ","
    if sample.count(";") > sample.count(","):
        delimiter = ";"
    elif sample.count("\t") > sample.count(","):
        delimiter = "\t"
    try:
        df = pd.read_csv(StringIO(text), sep=delimiter, dtype=str)
    except Exception as e:
        raise ValueError(f"CSV parsing failed: {e}")
    if df.empty:
        raise ValueError("CSV file contains no data rows")
    mapping = map_columns(df.columns.tolist())
    df = df.rename(columns=mapping)
    records = df.to_dict(orient="records")
    unmapped = [c for c in df.columns if c not in COLUMN_ALIASES and c not in mapping.values()]
    if unmapped:
        warnings.append(f"Unmapped columns ignored: {', '.join(unmapped[:10])}")
    return records, warnings

def extract_excel(content: bytes) -> tuple[list[dict], list[str]]:
    """Extract records from Excel (.xlsx / .xls)."""
    warnings = []
    try:
        df = pd.read_excel(BytesIO(content), dtype=str, engine="openpyxl")
    except Exception:
        try:
            df = pd.read_excel(BytesIO(content), dtype=str, engine="xlrd")
        except Exception as e:
            raise ValueError(f"Excel parsing failed: {e}")
    if df.empty:
        raise ValueError("Excel file contains no data rows")
    mapping = map_columns(df.columns.tolist())
    df = df.rename(columns=mapping)
    records = df.to_dict(orient="records")
    unmapped = [c for c in df.columns if c not in COLUMN_ALIASES and c not in mapping.values()]
    if unmapped:
        warnings.append(f"Unmapped columns ignored: {', '.join(unmapped[:10])}")
    return records, warnings

def extract_json_file(content: bytes) -> tuple[list[dict], list[str]]:
    """Extract records from JSON file (array of objects or {students: [...]})."""
    warnings = []
    try:
        raw = json.loads(content.decode("utf-8-sig", errors="replace"))
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON parsing failed: {e}")
    if isinstance(raw, dict):
        # Try common wrapper keys
        for key in ("students", "data", "records", "results"):
            if key in raw and isinstance(raw[key], list):
                raw = raw[key]
                break
        if isinstance(raw, dict):
            raise ValueError("JSON must be an array of student objects or {students: [...]}")
    if not isinstance(raw, list) or len(raw) == 0:
        raise ValueError("JSON contains no student records")
    df = pd.DataFrame(raw).astype(str)
    mapping = map_columns(df.columns.tolist())
    df = df.rename(columns=mapping)
    records = df.to_dict(orient="records")
    return records, warnings

def extract_txt(content: bytes) -> tuple[list[dict], list[str]]:
    """Extract records from TXT (tab or comma separated)."""
    warnings = []
    text = content.decode("utf-8-sig", errors="replace")
    # Detect delimiter
    sample = text[:2048]
    if sample.count("\t") >= sample.count(","):
        delimiter = "\t"
    elif sample.count(";") > sample.count(","):
        delimiter = ";"
    else:
        delimiter = ","
    try:
        df = pd.read_csv(StringIO(text), sep=delimiter, dtype=str)
    except Exception as e:
        raise ValueError(f"TXT parsing failed: {e}")
    if df.empty:
        raise ValueError("TXT file contains no data rows")
    mapping = map_columns(df.columns.tolist())
    df = df.rename(columns=mapping)
    records = df.to_dict(orient="records")
    return records, warnings

def extract_pdf(content: bytes) -> tuple[list[dict], list[str]]:
    """Extract structured tables from selectable-text PDF."""
    warnings = []
    extracted = []
    selectable_text = False
    try:
        with pdfplumber.open(BytesIO(content)) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    selectable_text = True
                tables = page.extract_tables()
                for table in tables:
                    if not table or len(table) < 2:
                        continue
                    headers = [normalise_header(v) if v else "" for v in table[0]]
                    mapping = map_columns(headers)
                    for values in table[1:]:
                        if not values or all(v is None or str(v).strip() == "" for v in values):
                            continue
                        row = {}
                        for index, value in enumerate(values):
                            if index < len(headers):
                                canonical = mapping.get(headers[index])
                                if canonical:
                                    row[canonical] = value
                        extracted.append(row)
    except Exception as exc:
        raise ValueError(f"PDF extraction failed: {exc}")

    if not selectable_text:
        raise ValueError("Scanned or image-only PDFs are not supported in this MVP. Please upload a selectable-text PDF.")
    if not extracted:
        raise ValueError("No structured student table was detected. Add a PDF table with studytime, failures, absences, G1 and G2 headers.")
    return extracted, warnings

# ---------------------------------------------------------------------------
# Batch analysis core
# ---------------------------------------------------------------------------
def run_batch_analysis(records: list[dict], filename: str, file_format: str, file_size: int, warnings: list[str]) -> dict:
    """Run validation + ML prediction on extracted records. Returns full analysis summary."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model artifact is unavailable")

    # Detect columns present
    all_keys: set = set()
    for row in records:
        all_keys.update(row.keys())

    missing_features = [f for f in FEATURES if f not in all_keys]
    if missing_features:
        warnings.append("Missing required columns: " + ", ".join(missing_features))

    # Detect duplicates by content
    seen_rows = []
    duplicate_indices = []
    for i, row in enumerate(records):
        feature_tuple = tuple(str(row.get(f, "")) for f in FEATURES)
        if feature_tuple in seen_rows:
            duplicate_indices.append(i + 1)
        seen_rows.append(feature_tuple)

    # Detect duplicate student IDs
    duplicate_ids = []
    if "student_id" in all_keys:
        seen_ids: dict = {}
        for i, row in enumerate(records):
            sid = str(row.get("student_id", "")).strip()
            if sid and sid != "None" and sid != "nan":
                if sid in seen_ids:
                    duplicate_ids.append({"row": i + 1, "student_id": sid})
                else:
                    seen_ids[sid] = i + 1

    # Validate & predict
    predictions = []
    invalid = []
    actual_values = []
    predicted_values = []
    missing_value_count = 0
    invalid_numeric_count = 0

    for index, row in enumerate(records, start=1):
        validated, errors = validate_row(row, index)
        if errors:
            invalid.append({"row": index, "errors": errors, "data": {k: str(v) for k, v in row.items()}})
            warnings.extend([f"Row {index}: {error}" for error in errors])
            for err in errors:
                if "missing" in err.lower():
                    missing_value_count += 1
                if "non-numeric" in err.lower() or "outside" in err.lower():
                    invalid_numeric_count += 1
            continue
        frame = pd.DataFrame([{field: validated[field] for field in FEATURES}])
        grade = round(max(0.0, min(20.0, float(model.predict(frame)[0]))), 2)
        payload_dict = {field: validated[field] for field in FEATURES}
        risk, suggestion = risk_and_suggestion(grade, type("obj", (), payload_dict)())
        item = {
            **validated,
            "predicted_grade": grade,
            "predicted_percentage": round(grade * 5, 2),
            "risk_category": risk,
            "improvement_suggestion": suggestion,
        }
        predictions.append(item)
        predicted_values.append(grade)
        if "actual_G3" in validated:
            actual_values.append(validated["actual_G3"])

    risk_distribution = {"Low Risk": 0, "Moderate Risk": 0, "High Risk": 0}
    for item in predictions:
        risk_distribution[item["risk_category"]] += 1

    average = round(sum(predicted_values) / len(predicted_values), 2) if predicted_values else None
    avg_pct = round(average * 5, 2) if average is not None else None

    # Performance distribution
    perf_dist = {"High (14-20)": 0, "Medium (10-13)": 0, "Low (0-9)": 0}
    for g in predicted_values:
        if g >= 14:
            perf_dist["High (14-20)"] += 1
        elif g >= 10:
            perf_dist["Medium (10-13)"] += 1
        else:
            perf_dist["Low (0-9)"] += 1

    upload_id = str(uuid.uuid4())
    analysis_timestamp = datetime.now(timezone.utc).isoformat()

    summary = {
        "analysis_id": upload_id,
        "filename": filename,
        "file_format": file_format,
        "file_size": file_size,
        "analysis_timestamp": analysis_timestamp,
        "total_records": len(records),
        "total_columns": len(all_keys),
        "successful_records": len(predictions),
        "invalid_records": len(invalid),
        "missing_value_count": missing_value_count,
        "invalid_numeric_count": invalid_numeric_count,
        "duplicate_records": len(duplicate_indices),
        "duplicate_ids": duplicate_ids,
        "average_predicted_grade": average,
        "highest_predicted_grade": max(predicted_values) if predicted_values else None,
        "lowest_predicted_grade": min(predicted_values) if predicted_values else None,
        "average_predicted_percentage": avg_pct,
        "risk_distribution": risk_distribution,
        "performance_distribution": perf_dist,
        "predictions": predictions,
        "invalid_rows": invalid,
        "missing_headers": missing_features,
        "warnings": warnings,
        "extraction_status": "success",
        "validation_status": "valid" if not invalid else "has_issues",
    }

    # Actual vs predicted
    if actual_values:
        pairs = [(item["actual_G3"], item["predicted_grade"]) for item in predictions if "actual_G3" in item]
        if pairs:
            actual_arr = np.array([p[0] for p in pairs])
            predicted_arr = np.array([p[1] for p in pairs])
            summary["uploaded_actual_metrics"] = {
                "MAE": round(float(np.mean(np.abs(actual_arr - predicted_arr))), 4),
                "RMSE": round(float(np.sqrt(np.mean((actual_arr - predicted_arr) ** 2))), 4),
                "record_count": len(pairs),
            }

    # Send email
    report_url = f"/reports/{upload_id}"
    email_status = send_resend_email(summary, report_url)
    if email_status["sent"]:
        EMAIL_DELIVERED.add(upload_id)
    summary["email"] = email_status

    UPLOAD_ANALYSES[upload_id] = summary
    return summary

# ---------------------------------------------------------------------------
# Email (preserved + enhanced HTML template)
# ---------------------------------------------------------------------------
def send_resend_email(summary, report_url):
    api_key = getenv("RESEND_API_KEY")
    recipient = getenv("NOTIFICATION_EMAIL", "subhankarmatia334@gmail.com")
    sender = getenv("EMAIL_FROM")
    if not api_key:
        return {"sent": False, "error": "RESEND_API_KEY is not configured"}
    if not sender:
        return {"sent": False, "error": "EMAIL_FROM is not configured"}
    counts = summary["risk_distribution"]

    # Build HTML email
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; background: #f8fafc; padding: 24px;">
      <div style="background: #1F4E78; color: white; padding: 20px 24px; border-radius: 8px 8px 0 0;">
        <h1 style="margin: 0; font-size: 22px;">📊 EduPredict</h1>
        <p style="margin: 6px 0 0; opacity: 0.85; font-size: 13px;">Student Dataset Analysis Report</p>
      </div>
      <div style="background: white; padding: 24px; border: 1px solid #e2e8f0; border-top: 0; border-radius: 0 0 8px 8px;">
        <h2 style="font-size: 16px; color: #1e293b; margin: 0 0 16px;">Analysis Summary</h2>
        <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
          <tr><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #64748b;">Uploaded File</td><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; font-weight: 600;">{summary['filename']}</td></tr>
          <tr><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #64748b;">Analysis Date</td><td style="padding: 8px; border-bottom: 1px solid #f1f5f9;">{summary['analysis_timestamp']}</td></tr>
          <tr><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #64748b;">Total Records</td><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; font-weight: 600;">{summary['total_records']}</td></tr>
          <tr><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #64748b;">Successfully Analysed</td><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #16a34a; font-weight: 600;">{summary['successful_records']}</td></tr>
          <tr><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #64748b;">Invalid Records</td><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #dc2626;">{summary['invalid_records']}</td></tr>
          <tr><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #64748b;">Average Predicted Grade</td><td style="padding: 8px; border-bottom: 1px solid #f1f5f9; font-weight: 700; font-size: 15px;">{summary['average_predicted_grade']}/20</td></tr>
        </table>
        <h3 style="font-size: 14px; color: #1e293b; margin: 20px 0 10px;">Academic Risk Distribution</h3>
        <div style="display: flex; gap: 12px;">
          <div style="flex: 1; background: #f0fdf4; border-radius: 6px; padding: 12px; text-align: center;">
            <div style="font-size: 20px; font-weight: 700; color: #16a34a;">{counts['Low Risk']}</div>
            <div style="font-size: 11px; color: #64748b; margin-top: 4px;">Low Risk</div>
          </div>
          <div style="flex: 1; background: #fefce8; border-radius: 6px; padding: 12px; text-align: center;">
            <div style="font-size: 20px; font-weight: 700; color: #ca8a04;">{counts['Moderate Risk']}</div>
            <div style="font-size: 11px; color: #64748b; margin-top: 4px;">Moderate Risk</div>
          </div>
          <div style="flex: 1; background: #fef2f2; border-radius: 6px; padding: 12px; text-align: center;">
            <div style="font-size: 20px; font-weight: 700; color: #dc2626;">{counts['High Risk']}</div>
            <div style="font-size: 11px; color: #64748b; margin-top: 4px;">High Risk</div>
          </div>
        </div>
        {"<p style='font-size:12px;color:#0f766e;margin-top:16px;'>Actual vs Predicted — MAE: " + str(summary['uploaded_actual_metrics']['MAE']) + ", RMSE: " + str(summary['uploaded_actual_metrics']['RMSE']) + "</p>" if 'uploaded_actual_metrics' in summary else ""}
        <p style="font-size: 12px; color: #64748b; margin-top: 20px; border-top: 1px solid #f1f5f9; padding-top: 16px;">
          This is an automated notification from <strong>EduPredict</strong>. Please do not reply to this email.
        </p>
      </div>
    </div>
    """

    text = (
        f"Uploaded file: {summary['filename']}\n"
        f"Analysis timestamp: {summary['analysis_timestamp']}\n"
        f"Total extracted records: {summary['total_records']}\n"
        f"Successfully analysed: {summary['successful_records']}\n"
        f"Invalid records: {summary['invalid_records']}\n"
        f"Average predicted grade: {summary['average_predicted_grade']}\n"
        f"Low-risk: {counts['Low Risk']}\nModerate-risk: {counts['Moderate Risk']}\nHigh-risk: {counts['High Risk']}\n"
        f"Summary: EduPredict completed the uploaded dataset analysis."
    )
    payload = {
        "from": sender,
        "to": [recipient],
        "subject": "EduPredict - Student Dataset Analysis Completed",
        "html": html,
        "text": text + (f"\nReport: {report_url}" if report_url else ""),
    }
    try:
        response = httpx.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, json=payload, timeout=15)
        if response.is_success:
            return {"sent": True, "error": None}
        return {"sent": False, "error": f"Resend delivery failed ({response.status_code})"}
    except Exception as e:
        return {"sent": False, "error": str(e)}

# ---------------------------------------------------------------------------
# PDF report generator (enhanced)
# ---------------------------------------------------------------------------
def generate_report_pdf(summary):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=50)
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = styles["Title"]
    h2_style = styles["Heading2"]
    normal = styles["Normal"]
    small_style = ParagraphStyle("Small", parent=normal, fontSize=8, leading=10)

    story = [
        Paragraph("EduPredict — Student Dataset Analysis Report", title_style),
        Spacer(1, 6),
        Paragraph(f"<b>Uploaded file:</b> {summary['filename']}  |  <b>Format:</b> {summary.get('file_format', 'N/A')}", normal),
        Paragraph(f"<b>Analysis date:</b> {summary['analysis_timestamp']}", normal),
        Spacer(1, 14),
    ]

    # Dataset overview
    story.append(Paragraph("Dataset Overview", h2_style))
    overview_data = [
        ["Metric", "Value"],
        ["Extracted records", str(summary["total_records"])],
        ["Analysed records", str(summary["successful_records"])],
        ["Invalid records", str(summary["invalid_records"])],
        ["Columns detected", str(summary.get("total_columns", "N/A"))],
        ["Duplicate records", str(summary.get("duplicate_records", 0))],
        ["Missing values detected", str(summary.get("missing_value_count", 0))],
        ["Average predicted grade", f"{summary['average_predicted_grade']}/20" if summary['average_predicted_grade'] else "N/A"],
        ["Highest predicted grade", str(summary["highest_predicted_grade"]) if summary["highest_predicted_grade"] else "N/A"],
        ["Lowest predicted grade", str(summary["lowest_predicted_grade"]) if summary["lowest_predicted_grade"] else "N/A"],
        ["Average percentage", f"{summary.get('average_predicted_percentage', 'N/A')}%"],
    ]
    table = Table(overview_data, repeatRows=1, colWidths=[200, 200])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f4f8")]),
    ]))
    story.extend([table, Spacer(1, 14)])

    # Risk distribution
    story.append(Paragraph("Academic Risk Distribution", h2_style))
    risk = summary["risk_distribution"]
    risk_data = [["Category", "Count"], ["Low Risk", str(risk["Low Risk"])], ["Moderate Risk", str(risk["Moderate Risk"])], ["High Risk", str(risk["High Risk"])]]
    rt = Table(risk_data, colWidths=[150, 100])
    rt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.extend([rt, Spacer(1, 14)])

    # Actual vs predicted
    if "uploaded_actual_metrics" in summary:
        story.append(Paragraph("Actual vs Predicted Evaluation", h2_style))
        m = summary["uploaded_actual_metrics"]
        story.append(Paragraph(f"MAE: {m['MAE']}  |  RMSE: {m['RMSE']}  |  Records compared: {m['record_count']}", normal))
        story.append(Paragraph("These metrics compare the actual G3 values provided in the uploaded dataset against predicted values.", small_style))
        story.append(Spacer(1, 14))

    # Student predictions table
    story.append(Paragraph("Student-Level Predictions", h2_style))
    rows = [["#", "Student", "Study", "Fail", "Abs", "G1", "G2", "Act G3", "Pred G3", "Pct", "Risk"]]
    for i, item in enumerate(summary["predictions"][:200], 1):
        rows.append([
            str(i),
            str(item.get("student_id") or item["row"]),
            str(item.get("studytime", "")),
            str(item.get("failures", "")),
            str(item.get("absences", "")),
            str(item.get("G1", "")),
            str(item.get("G2", "")),
            str(item.get("actual_G3", "")),
            str(item["predicted_grade"]),
            f"{item['predicted_percentage']}%",
            item["risk_category"],
        ])
    pt = Table(rows, repeatRows=1, colWidths=[22, 50, 32, 28, 28, 28, 28, 40, 44, 38, 65])
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    story.extend([pt, Spacer(1, 14)])

    # Validation warnings
    story.append(Paragraph("Data Validation Warnings", h2_style))
    if summary["warnings"]:
        for w in summary["warnings"][:30]:
            story.append(Paragraph(f"⚠ {w}", small_style))
    else:
        story.append(Paragraph("No warnings.", normal))
    story.append(Spacer(1, 14))

    # Methodology
    story.append(Paragraph("Methodology & Limitations", h2_style))
    story.append(Paragraph(
        "Predictions use the existing UCI-trained EduPredict pipeline with Linear Regression on features: "
        "studytime, failures, absences, G1 and G2. G3 is the target and is never used as an input feature. "
        "Risk thresholds (High Risk < 10, Moderate Risk 10–11, Low Risk ≥ 12) are project-defined academic-support "
        "categories. Predictions are indicative and should not be treated as guaranteed results. "
        "The model is trained on the UCI Portuguese Student Performance dataset (649 records).",
        normal
    ))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"<i>Report generated by EduPredict v2.0 — {summary['analysis_timestamp']}</i>",
        small_style
    ))

    # Build with page numbers
    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawCentredString(A4[0] / 2, 25, f"EduPredict Report — Page {doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    buffer.seek(0)
    return buffer.read()

# ---------------------------------------------------------------------------
# Generate CSV results
# ---------------------------------------------------------------------------
def generate_csv_results(summary) -> str:
    output = StringIO()
    fields = ["row", "student_id", "studytime", "failures", "absences", "G1", "G2", "actual_G3", "predicted_grade", "predicted_percentage", "risk_category", "improvement_suggestion"]
    writer = csv_mod.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for item in summary["predictions"]:
        writer.writerow(item)
    return output.getvalue()

# ---------------------------------------------------------------------------
# Generate validation report CSV
# ---------------------------------------------------------------------------
def generate_validation_report(summary) -> str:
    output = StringIO()
    writer = csv_mod.writer(output)
    writer.writerow(["Validation Report for: " + summary["filename"]])
    writer.writerow(["Analysis Date", summary["analysis_timestamp"]])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    writer.writerow(["Total Records", summary["total_records"]])
    writer.writerow(["Valid Records", summary["successful_records"]])
    writer.writerow(["Invalid Records", summary["invalid_records"]])
    writer.writerow(["Missing Values", summary.get("missing_value_count", 0)])
    writer.writerow(["Duplicate Records", summary.get("duplicate_records", 0)])
    writer.writerow(["Invalid Numeric Values", summary.get("invalid_numeric_count", 0)])
    writer.writerow(["Missing Columns", ", ".join(summary.get("missing_headers", []))])
    writer.writerow([])
    writer.writerow(["Invalid Records Detail"])
    writer.writerow(["Row", "Errors", "Data"])
    for item in summary.get("invalid_rows", []):
        writer.writerow([item["row"], "; ".join(item["errors"]), json.dumps(item.get("data", {}))])
    writer.writerow([])
    writer.writerow(["Warnings"])
    for w in summary.get("warnings", []):
        writer.writerow([w])
    return output.getvalue()

# ---------------------------------------------------------------------------
# PRIMARY ENDPOINT: POST /analyze-upload (multi-format)
# ---------------------------------------------------------------------------
@app.post("/analyze-upload")
async def analyze_upload(file: UploadFile = File(...)):
    name = file.filename or "upload"
    ext = Path(name).suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file format '{ext}'. Supported: CSV, XLSX, XLS, PDF, JSON, TXT"
        )

    content = await file.read(MAX_UPLOAD_SIZE + 1)
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="File must be 10 MB or smaller")

    file_size = len(content)

    # Validate magic bytes for PDF
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        raise HTTPException(status_code=415, detail="The selected file is not a valid PDF")

    # Validate magic bytes for Excel
    if ext in (".xlsx", ".xls"):
        if not (content[:4] == b"PK\x03\x04" or content[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            raise HTTPException(status_code=415, detail="The selected file is not a valid Excel file")

    # Extract records
    try:
        if ext == ".csv":
            records, warnings = extract_csv(content)
            file_format = "CSV"
        elif ext in (".xlsx", ".xls"):
            records, warnings = extract_excel(content)
            file_format = "Excel"
        elif ext == ".pdf":
            records, warnings = extract_pdf(content)
            file_format = "PDF"
        elif ext == ".json":
            records, warnings = extract_json_file(content)
            file_format = "JSON"
        elif ext == ".txt":
            records, warnings = extract_txt(content)
            file_format = "TXT"
        else:
            raise HTTPException(status_code=415, detail=f"Unsupported format: {ext}")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"File extraction failed: {e}")

    # Run analysis
    return run_batch_analysis(records, name, file_format, file_size, warnings)

# ---------------------------------------------------------------------------
# LEGACY: POST /upload-pdf (preserved for backward compatibility)
# ---------------------------------------------------------------------------
@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    name = file.filename or "upload.pdf"
    if not name.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Only PDF files are accepted")
    content = await file.read(MAX_PDF_SIZE + 1)
    if len(content) > MAX_PDF_SIZE:
        raise HTTPException(status_code=413, detail="PDF must be 10 MB or smaller")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=415, detail="The selected file is not a valid PDF")

    try:
        records, warnings = extract_pdf(content)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return run_batch_analysis(records, name, "PDF", len(content), warnings)

# ---------------------------------------------------------------------------
# Analysis result endpoints
# ---------------------------------------------------------------------------
@app.get("/analysis/{analysis_id}")
def get_analysis(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return summary

@app.get("/analysis/{analysis_id}/report")
def get_analysis_report(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Report not found")
    pdf = generate_report_pdf(summary)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=edupredict-report-{analysis_id}.pdf"},
    )

@app.get("/analysis/{analysis_id}/csv")
def get_analysis_csv(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Analysis not found")
    csv_content = generate_csv_results(summary)
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=edupredict-results-{analysis_id}.csv"},
    )

@app.get("/analysis/{analysis_id}/validation-report")
def get_validation_report(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Analysis not found")
    csv_content = generate_validation_report(summary)
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=edupredict-validation-{analysis_id}.csv"},
    )

@app.get("/analysis/{analysis_id}/email-status")
def get_email_status(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return {
        "analysis_id": analysis_id,
        "email": summary.get("email", {"sent": False, "error": "Not attempted"}),
        "delivered": analysis_id in EMAIL_DELIVERED,
    }

@app.post("/analysis/{analysis_id}/retry-email")
def retry_analysis_email(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Analysis not found")
    if analysis_id in EMAIL_DELIVERED:
        return {"sent": True, "error": None, "message": "Email was already delivered; no duplicate sent"}
    status = send_resend_email(summary, f"/reports/{analysis_id}")
    if status["sent"]:
        EMAIL_DELIVERED.add(analysis_id)
        summary["email"] = status
    return status

# Legacy retry endpoint (preserved)
@app.post("/retry-email/{analysis_id}")
def retry_email(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Analysis was not found")
    if analysis_id in EMAIL_DELIVERED:
        return {"sent": True, "error": None, "message": "Email was already delivered; no duplicate sent"}
    status = send_resend_email(summary, f"/reports/{analysis_id}")
    if status["sent"]:
        EMAIL_DELIVERED.add(analysis_id)
        summary["email"] = status
    return status

# Legacy report endpoint (preserved)
@app.get("/reports/{analysis_id}")
def report(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Report was not found")
    pdf = generate_report_pdf(summary)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=edupredict-report-{analysis_id}.pdf"})

# ---------------------------------------------------------------------------
# Sample templates
# ---------------------------------------------------------------------------
@app.get("/sample-student-pdf")
def sample_pdf():
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    table_data = [
        ["student_id", "studytime", "failures", "absences", "G1", "G2", "G3"],
        ["S001", 3, 0, 4, 14, 15, 16],
        ["S002", 2, 1, 12, 10, 11, 10],
        ["S003", 4, 0, 2, 17, 18, ""],
    ]
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    doc.build([
        Paragraph("EduPredict Student Dataset Template", styles["Title"]),
        Spacer(1, 12),
        table,
        Spacer(1, 12),
        Paragraph(
            "Required columns: studytime, failures, absences, G1 and G2. G3 is optional. "
            "Upload this PDF through the EduPredict Upload Dataset page.",
            styles["Normal"],
        ),
    ])
    buffer.seek(0)
    return Response(
        content=buffer.read(),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=edupredict-student-template.pdf"},
    )

@app.get("/sample-student-csv")
def sample_csv():
    content = "student_id,studytime,failures,absences,G1,G2,G3\nS001,3,0,4,14,15,16\nS002,2,1,12,10,11,10\nS003,4,0,2,17,18,\n"
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=edupredict-student-template.csv"},
    )

@app.get("/sample-student-excel")
def sample_excel():
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Students"
    headers = ["student_id", "studytime", "failures", "absences", "G1", "G2", "G3"]
    ws.append(headers)
    ws.append(["S001", 3, 0, 4, 14, 15, 16])
    ws.append(["S002", 2, 1, 12, 10, 11, 10])
    ws.append(["S003", 4, 0, 2, 17, 18, ""])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return Response(
        content=buf.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=edupredict-student-template.xlsx"},
    )
