from pathlib import Path
import json
import joblib
import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from io import BytesIO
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
    platypus = import_module("reportlab.platypus")
    SimpleDocTemplate = platypus.SimpleDocTemplate
    Paragraph = platypus.Paragraph
    Spacer = platypus.Spacer
    Table = platypus.Table
    TableStyle = platypus.TableStyle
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

app = FastAPI(title="EduPredict API", version="1.0.0")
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

def risk_and_suggestion(grade: float, payload: PredictionInput):
    if grade >= 12:
        risk = "Low Risk"
        suggestion = "Maintain your study routine and continue reviewing previous-period strengths."
    elif grade >= 10:
        risk = "Moderate Risk"
        suggestion = "Use a regular study schedule, seek support on difficult topics, and monitor upcoming grades."
    else:
        risk = "High Risk"
        suggestion = "Create a focused weekly study plan, attend support sessions, reduce absences, and consult a teacher early."
    if payload.absences >= 10:
        suggestion += " Prioritise improving attendance."
    if payload.failures > 0:
        suggestion += " Address previous course gaps with targeted revision."
    return risk, suggestion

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

MAX_PDF_SIZE = 10 * 1024 * 1024
UPLOAD_ANALYSES = {}
EMAIL_DELIVERED = set()

COLUMN_ALIASES = {
    "studytime": ["studytime", "study_time", "weekly study time", "study time"],
    "failures": ["failures", "previous failures", "failure"],
    "absences": ["absences", "attendance", "absence", "days absent"],
    "G1": ["g1", "first period", "first-period grade", "period 1 grade"],
    "G2": ["g2", "second period", "second-period grade", "period 2 grade"],
    "G3": ["g3", "final grade", "final_grade", "period 3 grade"],
    "student_id": ["student_id", "student id", "id", "roll number", "roll_no"],
}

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
            result[field] = int(value) if field != "studytime" or value.is_integer() else value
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

def send_resend_email(summary, report_url):
    api_key = getenv("RESEND_API_KEY")
    recipient = getenv("NOTIFICATION_EMAIL", "subhankarmatia334@gmail.com")
    sender = getenv("EMAIL_FROM")
    if not api_key:
        return {"sent": False, "error": "RESEND_API_KEY is not configured"}
    if not sender:
        return {"sent": False, "error": "EMAIL_FROM is not configured"}
    counts = summary["risk_distribution"]
    text = (
        f"Uploaded PDF: {summary['filename']}\n"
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
        "text": text + (f"\nReport: {report_url}" if report_url else ""),
    }
    response = httpx.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, json=payload, timeout=15)
    if response.is_success:
        return {"sent": True, "error": None}
    return {"sent": False, "error": f"Resend delivery failed ({response.status_code})"}

def generate_report_pdf(summary):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("EduPredict — Student Dataset Analysis Report", styles["Title"]), Spacer(1, 10),
        Paragraph(f"Uploaded file: {summary['filename']}", styles["Normal"]),
        Paragraph(f"Analysis date: {summary['analysis_timestamp']}", styles["Normal"]), Spacer(1, 12),
    ]
    story.append(Paragraph("Dataset Summary", styles["Heading2"]))
    data = [["Metric", "Value"], ["Extracted records", summary["total_records"]], ["Analysed records", summary["successful_records"]], ["Invalid records", summary["invalid_records"]], ["Average predicted grade", summary["average_predicted_grade"]], ["Highest grade", summary["highest_predicted_grade"]], ["Lowest grade", summary["lowest_predicted_grade"]]]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1F4E78")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .25, colors.grey)]))
    story.extend([table, Spacer(1, 12), Paragraph("Academic Risk Distribution", styles["Heading2"])])
    risk = summary["risk_distribution"]
    story.append(Table([["Low Risk", risk["Low Risk"]], ["Moderate Risk", risk["Moderate Risk"]], ["High Risk", risk["High Risk"]]], colWidths=[120,80]))
    story.extend([Spacer(1,12), Paragraph("Student-Level Predictions", styles["Heading2"])])
    rows = [["Student", "G1", "G2", "Predicted G3", "Risk"]]
    for item in summary["predictions"][:100]:
        rows.append([item.get("student_id") or str(item["row"]), item["G1"], item["G2"], item["predicted_grade"], item["risk_category"]])
    pt = Table(rows, repeatRows=1)
    pt.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1F4E78")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .25, colors.grey), ("FONTSIZE", (0,0), (-1,-1), 8)]))
    story.extend([pt, Spacer(1,12), Paragraph("Methodology and Limitations", styles["Heading2"]), Paragraph("Predictions use the existing UCI-trained EduPredict pipeline and studytime, failures, absences, G1 and G2. Risk thresholds are project-defined academic-support categories. Predictions are indicative and should not be treated as guaranteed results.", styles["Normal"]), Spacer(1,8), Paragraph("Data Validation Warnings", styles["Heading2"]), Paragraph("; ".join(summary["warnings"][:20]) if summary["warnings"] else "No warnings.", styles["Normal"])])
    doc.build(story)
    buffer.seek(0)
    return buffer.read()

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

    extracted = []
    warnings = []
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
        raise HTTPException(status_code=422, detail=f"PDF extraction failed: {exc}")

    if not selectable_text:
        raise HTTPException(status_code=422, detail="Scanned or image-only PDFs are not supported in this MVP. Please upload a selectable-text PDF.")
    if not extracted:
        raise HTTPException(status_code=422, detail="No structured student table was detected. Add a PDF table with studytime, failures, absences, G1 and G2 headers.")

    predictions = []
    invalid = []
    actual_values = []
    predicted_values = []
    if model is None:
        raise HTTPException(status_code=503, detail="Model artifact is unavailable")
    for index, row in enumerate(extracted, start=1):
        validated, errors = validate_row(row, index)
        if errors:
            invalid.append({"row": index, "errors": errors, "data": row})
            warnings.extend([f"Row {index}: {error}" for error in errors])
            continue
        frame = pd.DataFrame([{field: validated[field] for field in FEATURES}])
        grade = round(max(0.0, min(20.0, float(model.predict(frame)[0]))), 2)
        risk, suggestion = risk_and_suggestion(grade, PredictionInput(**{field: validated[field] for field in FEATURES}))
        item = {**validated, "predicted_grade": grade, "predicted_percentage": round(grade * 5, 2), "risk_category": risk, "improvement_suggestion": suggestion}
        predictions.append(item)
        predicted_values.append(grade)
        if "actual_G3" in validated:
            actual_values.append(validated["actual_G3"])

    missing_headers = []
    if extracted:
        recognised = set()
        for row in extracted:
            recognised.update(row.keys())
        missing_headers = [field for field in FEATURES if field not in recognised]
    if missing_headers:
        warnings.append("Unrecognised or missing required columns: " + ", ".join(missing_headers))

    risk_distribution = {"Low Risk": 0, "Moderate Risk": 0, "High Risk": 0}
    for item in predictions:
        risk_distribution[item["risk_category"]] += 1

    average = round(sum(predicted_values) / len(predicted_values), 2) if predicted_values else None
    upload_id = str(uuid.uuid4())
    analysis_timestamp = datetime.now(timezone.utc).isoformat()
    summary = {
        "analysis_id": upload_id,
        "filename": name,
        "analysis_timestamp": analysis_timestamp,
        "total_records": len(extracted),
        "successful_records": len(predictions),
        "invalid_records": len(invalid),
        "average_predicted_grade": average,
        "highest_predicted_grade": max(predicted_values) if predicted_values else None,
        "lowest_predicted_grade": min(predicted_values) if predicted_values else None,
        "risk_distribution": risk_distribution,
        "predictions": predictions,
        "invalid_rows": invalid,
        "missing_headers": missing_headers,
        "warnings": warnings,
    }
    if actual_values and len(actual_values) == len(predictions):
        pairs = [(item["actual_G3"], item["predicted_grade"] ) for item in predictions if "actual_G3" in item]
        if pairs:
            actual = [pair[0] for pair in pairs]
            predicted = [pair[1] for pair in pairs]
            summary["uploaded_actual_metrics"] = {
                "MAE": round(float(np.mean(np.abs(np.array(actual) - np.array(predicted)))), 4),
                "RMSE": round(float(np.sqrt(np.mean((np.array(actual) - np.array(predicted)) ** 2))), 4),
                "record_count": len(pairs),
            }

    report_url = f"/reports/{upload_id}"
    email_status = send_resend_email(summary, report_url)
    if email_status["sent"]:
        EMAIL_DELIVERED.add(upload_id)
    summary["email"] = email_status
    UPLOAD_ANALYSES[upload_id] = summary
    return summary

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

@app.get("/reports/{analysis_id}")
def report(analysis_id: str):
    summary = UPLOAD_ANALYSES.get(analysis_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Report was not found")
    pdf = generate_report_pdf(summary)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=edupredict-report-{analysis_id}.pdf"})

@app.get("/sample-student-pdf")
def sample_pdf():
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    data = [["student_id", "studytime", "failures", "absences", "G1", "G2", "G3"], ["S001", 3, 0, 4, 14, 15, 16], ["S002", 2, 1, 12, 10, 11, 10], ["S003", 4, 0, 2, 17, 18, ""]]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1F4E78")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .5, colors.grey)]))
    doc.build([Paragraph("EduPredict Student Dataset Template", styles["Title"]), Spacer(1,12), table, Spacer(1,12), Paragraph("Required columns: studytime, failures, absences, G1 and G2. G3 is optional. Upload this PDF through the EduPredict Upload Dataset page.", styles["Normal"])])
    buffer.seek(0)
    return Response(content=buffer.read(), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=edupredict-student-template.pdf"})
