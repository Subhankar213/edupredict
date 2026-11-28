"use client";
import { ChangeEvent, DragEvent, useRef, useState } from "react";
import { UploadCloud, FileText, Download, AlertTriangle, CheckCircle2, LoaderCircle, FileSpreadsheet, File, FileBarChart } from "lucide-react";
import { API_URL } from "@/lib/api";
import { useRouter } from "next/navigation";

const SUPPORTED = [".csv", ".xlsx", ".xls", ".pdf", ".json", ".txt"];
const MAX_SIZE = 10 * 1024 * 1024;

function getExt(name: string) {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot).toLowerCase() : "";
}

export default function UploadPage() {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<any[]>([]);
  const router = useRouter();

  function choose(f?: File) {
    setError("");
    setResult(null);
    setPreview([]);
    setProgress(0);
    if (!f) return;
    const ext = getExt(f.name);
    if (!SUPPORTED.includes(ext)) {
      setError(`Unsupported format '${ext}'. Supported: ${SUPPORTED.join(", ")}`);
      return;
    }
    if (f.size > MAX_SIZE) {
      setError("File must be 10 MB or smaller.");
      return;
    }
    setFile(f);
  }

  function drop(e: DragEvent) {
    e.preventDefault();
    choose(e.dataTransfer.files[0]);
  }

  async function analyse() {
    if (!file) return;
    setLoading(true);
    setProgress(15);
    setError("");
    const body = new FormData();
    body.append("file", file);
    try {
      setProgress(45);
      const r = await fetch(`${API_URL}/analyze-upload`, { method: "POST", body });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || "Analysis failed");
      setProgress(100);
      setResult(data);
      // Store in sessionStorage for Results page
      sessionStorage.setItem("edupredict_analysis", JSON.stringify(data));
    } catch (e: any) {
      setError(e.message);
      setProgress(0);
    } finally {
      setLoading(false);
    }
  }

  async function retryEmail() {
    if (!result?.analysis_id) return;
    try {
      const r = await fetch(`${API_URL}/analysis/${result.analysis_id}/retry-email`, { method: "POST" });
      const data = await r.json();
      const updated = { ...result, email: data };
      setResult(updated);
      sessionStorage.setItem("edupredict_analysis", JSON.stringify(updated));
    } catch (e: any) {
      setResult({ ...result, email: { sent: false, error: e.message } });
    }
  }

  const risks = result?.risk_distribution || null;
  const ext = file ? getExt(file.name) : "";

  return (
    <div className="content">
      <div className="pageHead">
        <div>
          <p className="eyebrow">UPLOAD DATASET</p>
          <h1>Multi-Format Student Analysis</h1>
        </div>
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <a className="template" href={`${API_URL}/sample-student-csv`}><Download size={16} /> CSV</a>
          <a className="template" href={`${API_URL}/sample-student-excel`}><Download size={16} /> Excel</a>
          <a className="template" href={`${API_URL}/sample-student-pdf`}><Download size={16} /> PDF</a>
        </div>
      </div>

      <div className="uploadGrid">
        <article className="card uploadCard">
          <div
            className="dropzone"
            onDragOver={(e) => e.preventDefault()}
            onDrop={drop}
            onClick={() => input.current?.click()}
          >
            <input
              ref={input}
              hidden
              type="file"
              accept=".csv,.xlsx,.xls,.pdf,.json,.txt"
              onChange={(e: ChangeEvent<HTMLInputElement>) => choose(e.target.files?.[0])}
            />
            <UploadCloud size={34} />
            <h3>{file ? file.name : "Drop a file here"}</h3>
            <p>
              {file
                ? `${(file.size / 1024 / 1024).toFixed(2)} MB · ${ext.replace(".", "").toUpperCase()}`
                : "CSV, Excel, PDF, JSON, TXT · Maximum 10 MB"}
            </p>
            <button type="button" onClick={(e) => { e.stopPropagation(); input.current?.click(); }}>
              Browse Files
            </button>
          </div>

          {file && (
            <div className="progress">
              <i style={{ width: `${progress}%` }} />
              <span>{progress}%</span>
            </div>
          )}

          <button className="primary" disabled={!file || loading} onClick={analyse}>
            {loading ? <LoaderCircle className="spin" size={18} /> : <CheckCircle2 size={18} />}
            {loading ? "Extracting and analysing…" : "Analyse Dataset"}
          </button>

          {error && (
            <div className="error">
              <AlertTriangle size={16} /> {error}
            </div>
          )}

          <div style={{ marginTop: 16, fontSize: 12, color: "#94A3B8" }}>
            <p style={{ margin: "4px 0" }}>
              <b>Supported formats:</b> CSV (.csv), Excel (.xlsx, .xls), PDF (.pdf), JSON (.json), TXT (.txt)
            </p>
            <p style={{ margin: "4px 0" }}>
              <b>Required columns:</b> studytime, failures, absences, G1, G2
            </p>
            <p style={{ margin: "4px 0" }}>
              <b>Optional:</b> student_id (identifier), G3 (actual grade for comparison)
            </p>
          </div>
        </article>

        {result && (
          <article className="card resultCard uploadResult">
            <p className="eyebrow">ANALYSIS STATUS</p>
            <h3>
              {result.successful_records} of {result.total_records} records analysed
            </h3>

            <div className="metricGrid uploadMetrics">
              <div>
                <span>Format</span>
                <b>{result.file_format}</b>
              </div>
              <div>
                <span>Invalid</span>
                <b>{result.invalid_records}</b>
              </div>
              <div>
                <span>Average</span>
                <b>{result.average_predicted_grade ?? "—"}</b>
              </div>
            </div>

            <div className="metricGrid uploadMetrics" style={{ marginTop: 8 }}>
              <div>
                <span>Highest</span>
                <b>{result.highest_predicted_grade ?? "—"}</b>
              </div>
              <div>
                <span>Lowest</span>
                <b>{result.lowest_predicted_grade ?? "—"}</b>
              </div>
              <div>
                <span>Avg %</span>
                <b>{result.average_predicted_percentage ?? "—"}%</b>
              </div>
            </div>

            {result.uploaded_actual_metrics && (
              <p className="actualMetrics">
                Actual vs Predicted — MAE: {result.uploaded_actual_metrics.MAE}, RMSE:{" "}
                {result.uploaded_actual_metrics.RMSE}
              </p>
            )}

            <div className="riskSummary">
              {risks &&
                Object.entries(risks).map(([name, count]) => (
                  <div key={name}>
                    <span>{name}</span>
                    <b>{String(count)}</b>
                  </div>
                ))}
            </div>

            {result.email && !result.email.sent && (
              <div className="error">
                Email: {result.email.error}
                <button className="retry" onClick={retryEmail}>
                  Retry
                </button>
              </div>
            )}
            {result.email?.sent && (
              <div className="success">
                <CheckCircle2 size={16} /> Email delivered
              </div>
            )}

            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14 }}>
              <a
                className="downloadReport"
                href={`${API_URL}/analysis/${result.analysis_id}/report`}
                target="_blank"
                style={{ flex: 1 }}
              >
                <FileText size={16} /> PDF Report
              </a>
              <a
                className="downloadReport"
                href={`${API_URL}/analysis/${result.analysis_id}/csv`}
                target="_blank"
                style={{ flex: 1 }}
              >
                <FileSpreadsheet size={16} /> CSV Results
              </a>
            </div>

            <button
              className="primary"
              style={{ marginTop: 10 }}
              onClick={() => router.push("/results")}
            >
              <FileBarChart size={18} /> View Full Analysis
            </button>
          </article>
        )}
      </div>

      {result && (
        <>
          {result.warnings?.length > 0 && (
            <section className="card" style={{ marginTop: 14 }}>
              <div className="cardHead">
                <div>
                  <p>Validation</p>
                  <h3>Warnings ({result.warnings.length})</h3>
                </div>
              </div>
              <div className="warningList">
                {result.warnings.slice(0, 12).map((w: string, i: number) => (
                  <p key={i}>
                    <AlertTriangle size={14} /> {w}
                  </p>
                ))}
                {result.warnings.length > 12 && (
                  <p style={{ color: "#94A3B8" }}>
                    ...and {result.warnings.length - 12} more warnings
                  </p>
                )}
              </div>
            </section>
          )}

          <section className="card preview">
            <div className="cardHead">
              <div>
                <p>Preview</p>
                <h3>Extracted predictions ({result.predictions?.length || 0} records)</h3>
              </div>
              <span className="selected">
                Duplicates: {result.duplicate_records || 0}
              </span>
            </div>
            <div className="table uploadTable">
              <div className="tr head">
                <b>Student</b>
                <b>G1</b>
                <b>G2</b>
                <b>Predicted</b>
                <b>Risk</b>
              </div>
              {result.predictions?.slice(0, 20).map((r: any) => (
                <div className="tr" key={r.row}>
                  <span>{r.student_id || `Row ${r.row}`}</span>
                  <span>{r.G1}</span>
                  <span>{r.G2}</span>
                  <span>{r.predicted_grade}</span>
                  <span
                    style={{
                      color:
                        r.risk_category === "High Risk"
                          ? "#FDA4AF"
                          : r.risk_category === "Moderate Risk"
                          ? "#FACC15"
                          : "#67E8C6",
                    }}
                  >
                    {r.risk_category}
                  </span>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
