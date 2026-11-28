"use client";
import { useEffect, useState, useMemo } from "react";
import { API_URL } from "@/lib/api";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, ScatterChart, Scatter, ZAxis, Legend,
} from "recharts";
import {
  FileText, FileSpreadsheet, Download, AlertTriangle, CheckCircle2,
  Search, ChevronDown, ChevronUp, Mail, RefreshCw, FileBarChart,
  Users, TrendingUp, TrendingDown, AlertCircle, Shield,
} from "lucide-react";

const RISK_COLORS: Record<string, string> = {
  "Low Risk": "#22c55e",
  "Moderate Risk": "#eab308",
  "High Risk": "#ef4444",
};

const PERF_COLORS = ["#22c55e", "#3b82f6", "#ef4444"];

export default function ResultsPage() {
  const [data, setData] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("All");
  const [sortField, setSortField] = useState("row");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const pageSize = 25;

  useEffect(() => {
    const stored = sessionStorage.getItem("edupredict_analysis");
    if (stored) {
      try {
        setData(JSON.parse(stored));
      } catch {}
    }
  }, []);

  const filtered = useMemo(() => {
    if (!data?.predictions) return [];
    let list = [...data.predictions];
    if (riskFilter !== "All") {
      list = list.filter((r: any) => r.risk_category === riskFilter);
    }
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        (r: any) =>
          String(r.student_id || "").toLowerCase().includes(q) ||
          String(r.row).includes(q) ||
          String(r.predicted_grade).includes(q)
      );
    }
    list.sort((a: any, b: any) => {
      const va = a[sortField] ?? 0;
      const vb = b[sortField] ?? 0;
      if (typeof va === "number" && typeof vb === "number")
        return sortDir === "asc" ? va - vb : vb - va;
      return sortDir === "asc"
        ? String(va).localeCompare(String(vb))
        : String(vb).localeCompare(String(va));
    });
    return list;
  }, [data, search, riskFilter, sortField, sortDir]);

  const totalPages = Math.ceil(filtered.length / pageSize);
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  function toggleSort(field: string) {
    if (sortField === field) setSortDir(sortDir === "asc" ? "desc" : "asc");
    else { setSortField(field); setSortDir("asc"); }
    setPage(1);
  }

  const SortIcon = ({ field }: { field: string }) =>
    sortField === field ? (sortDir === "asc" ? <ChevronUp size={12} /> : <ChevronDown size={12} />) : null;

  async function retryEmail() {
    if (!data?.analysis_id) return;
    try {
      const r = await fetch(`${API_URL}/analysis/${data.analysis_id}/retry-email`, { method: "POST" });
      const result = await r.json();
      const updated = { ...data, email: result };
      setData(updated);
      sessionStorage.setItem("edupredict_analysis", JSON.stringify(updated));
    } catch {}
  }

  if (!data) {
    return (
      <div className="content">
        <div className="pageHead">
          <div>
            <p className="eyebrow">ANALYSIS RESULTS</p>
            <h1>Upload Analysis Dashboard</h1>
          </div>
        </div>
        <article className="card" style={{ textAlign: "center", padding: 60 }}>
          <div className="brainIcon" style={{ margin: "0 auto 16px" }}>EP</div>
          <h3>No analysis results available</h3>
          <p className="muted">Upload a dataset file first to view analysis results.</p>
          <a href="/upload" className="primary" style={{ display: "inline-flex", maxWidth: 240, marginTop: 16, textDecoration: "none" }}>
            Go to Upload Dataset
          </a>
        </article>
      </div>
    );
  }

  const riskData = data.risk_distribution
    ? Object.entries(data.risk_distribution).map(([name, value]) => ({ name, value }))
    : [];

  const perfData = data.performance_distribution
    ? Object.entries(data.performance_distribution).map(([name, value]) => ({ name, value }))
    : [];

  const gradeDistData = (() => {
    if (!data.predictions) return [];
    const counts: Record<number, number> = {};
    data.predictions.forEach((p: any) => {
      const g = Math.round(p.predicted_grade);
      counts[g] = (counts[g] || 0) + 1;
    });
    return Object.entries(counts)
      .map(([grade, count]) => ({ grade: Number(grade), count }))
      .sort((a, b) => a.grade - b.grade);
  })();

  const actualVsPredicted = data.predictions
    ?.filter((p: any) => p.actual_G3 != null)
    ?.map((p: any) => ({ actual: p.actual_G3, predicted: p.predicted_grade })) || [];

  const tip = { background: "#111F32", border: "1px solid #26384f" };

  return (
    <div className="content">
      <div className="pageHead">
        <div>
          <p className="eyebrow">ANALYSIS RESULTS</p>
          <h1>Upload Analysis Dashboard</h1>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <a className="template" href={`${API_URL}/analysis/${data.analysis_id}/report`} target="_blank"><FileText size={16} /> PDF</a>
          <a className="template" href={`${API_URL}/analysis/${data.analysis_id}/csv`} target="_blank"><FileSpreadsheet size={16} /> CSV</a>
          <a className="template" href={`${API_URL}/analysis/${data.analysis_id}/validation-report`} target="_blank"><Download size={16} /> Validation</a>
        </div>
      </div>

      {/* Dataset overview */}
      <section className="cards" style={{ gridTemplateColumns: "repeat(4, 1fr)" }}>
        <article className="card stat">
          <div className="statIcon"><FileBarChart size={20} /></div>
          <div>
            <p>Uploaded File</p>
            <h2 style={{ fontSize: 15, wordBreak: "break-all" }}>{data.filename}</h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon"><Users size={20} /></div>
          <div>
            <p>Total Records</p>
            <h2>{data.total_records}</h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon" style={{ background: "#12372F" }}><CheckCircle2 size={20} style={{ color: "#67E8C6" }} /></div>
          <div>
            <p>Analysed</p>
            <h2>{data.successful_records}</h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon" style={{ background: "#4A1D2A" }}><AlertCircle size={20} style={{ color: "#FDA4AF" }} /></div>
          <div>
            <p>Invalid</p>
            <h2>{data.invalid_records}</h2>
          </div>
        </article>
      </section>

      {/* Performance cards */}
      <section className="cards" style={{ gridTemplateColumns: "repeat(4, 1fr)", marginTop: 14 }}>
        <article className="card stat">
          <div className="statIcon"><TrendingUp size={20} /></div>
          <div>
            <p>Avg Predicted Grade</p>
            <h2>{data.average_predicted_grade ?? "—"}<span style={{ fontSize: 14, color: "#94A3B8" }}>/20</span></h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon" style={{ background: "#12372F" }}><TrendingUp size={20} style={{ color: "#67E8C6" }} /></div>
          <div>
            <p>Highest Grade</p>
            <h2>{data.highest_predicted_grade ?? "—"}</h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon" style={{ background: "#4A1D2A" }}><TrendingDown size={20} style={{ color: "#FDA4AF" }} /></div>
          <div>
            <p>Lowest Grade</p>
            <h2>{data.lowest_predicted_grade ?? "—"}</h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon"><Shield size={20} /></div>
          <div>
            <p>High Risk Students</p>
            <h2 style={{ color: "#FDA4AF" }}>{data.risk_distribution?.["High Risk"] ?? 0}</h2>
          </div>
        </article>
      </section>

      {/* Additional info row */}
      <section className="cards" style={{ gridTemplateColumns: "repeat(3, 1fr)", marginTop: 14 }}>
        <article className="card stat">
          <div className="statIcon"><FileText size={20} /></div>
          <div>
            <p>File Format</p>
            <h2>{data.file_format || "N/A"}</h2>
          </div>
        </article>
        <article className="card stat">
          <div className="statIcon"><FileSpreadsheet size={20} /></div>
          <div>
            <p>Columns Detected</p>
            <h2>{data.total_columns || "N/A"}</h2>
          </div>
        </article>
        <article className="card stat">
          <div>
            <p>Email Notification</p>
            {data.email?.sent ? (
              <div className="success" style={{ marginTop: 4 }}>
                <CheckCircle2 size={14} /> Delivered
              </div>
            ) : (
              <div style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 4 }}>
                <span style={{ color: "#FDA4AF", fontSize: 12 }}>
                  {data.email?.error || "Failed"}
                </span>
                <button className="retry" onClick={retryEmail} style={{ fontSize: 11, padding: "4px 8px" }}>
                  <RefreshCw size={12} /> Retry
                </button>
              </div>
            )}
          </div>
        </article>
      </section>

      {/* Actual vs predicted metrics */}
      {data.uploaded_actual_metrics && (
        <section className="card" style={{ marginTop: 14, padding: 20 }}>
          <h3 style={{ margin: 0 }}>Actual vs Predicted Evaluation</h3>
          <p className="muted">Comparison of actual G3 grades from the uploaded dataset against model predictions.</p>
          <div className="metricGrid" style={{ marginTop: 12 }}>
            <div>
              <span>MAE</span>
              <b>{data.uploaded_actual_metrics.MAE}</b>
            </div>
            <div>
              <span>RMSE</span>
              <b>{data.uploaded_actual_metrics.RMSE}</b>
            </div>
            <div>
              <span>Records Compared</span>
              <b>{data.uploaded_actual_metrics.record_count}</b>
            </div>
          </div>
          <p className="note" style={{ marginTop: 10 }}>
            These metrics evaluate the model on the uploaded dataset only. They are separate from the original training/test metrics.
          </p>
        </section>
      )}

      {/* Charts */}
      <section className="analyticsGrid" style={{ marginTop: 14 }}>
        <article className="card chartCard">
          <div className="cardHead">
            <div>
              <p>Distribution</p>
              <h3>Predicted Grade Distribution</h3>
            </div>
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={gradeDistData}>
                <XAxis dataKey="grade" stroke="#64748b" />
                <YAxis stroke="#64748b" />
                <Tooltip contentStyle={tip} />
                <Bar dataKey="count" fill="#3B82F6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="card chartCard">
          <div className="cardHead">
            <div>
              <p>Risk</p>
              <h3>Academic Risk Distribution</h3>
            </div>
          </div>
          <div className="chart" style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={riskData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label={(e) => `${e.name}: ${e.value}`}>
                  {riskData.map((entry: any, i: number) => (
                    <Cell key={i} fill={RISK_COLORS[entry.name] || "#64748b"} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tip} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="card chartCard">
          <div className="cardHead">
            <div>
              <p>Performance</p>
              <h3>Performance Distribution</h3>
            </div>
          </div>
          <div className="chart" style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={perfData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label={(e) => `${e.name}: ${e.value}`}>
                  {perfData.map((_: any, i: number) => (
                    <Cell key={i} fill={PERF_COLORS[i % PERF_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tip} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </article>

        {actualVsPredicted.length > 0 && (
          <article className="card chartCard">
            <div className="cardHead">
              <div>
                <p>Comparison</p>
                <h3>Actual vs Predicted G3</h3>
              </div>
            </div>
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart>
                  <XAxis dataKey="actual" name="Actual G3" stroke="#64748b" />
                  <YAxis dataKey="predicted" name="Predicted G3" stroke="#64748b" />
                  <ZAxis range={[40, 100]} />
                  <Tooltip contentStyle={tip} />
                  <Scatter data={actualVsPredicted} fill="#2DD4BF" />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </article>
        )}
      </section>

      {/* Warnings */}
      {data.warnings?.length > 0 && (
        <section className="card" style={{ marginTop: 14 }}>
          <div className="cardHead">
            <div>
              <p>Validation</p>
              <h3>Data Warnings ({data.warnings.length})</h3>
            </div>
          </div>
          <div className="warningList">
            {data.warnings.slice(0, 20).map((w: string, i: number) => (
              <p key={i}><AlertTriangle size={14} /> {w}</p>
            ))}
            {data.warnings.length > 20 && (
              <p style={{ color: "#94A3B8" }}>...and {data.warnings.length - 20} more</p>
            )}
          </div>
        </section>
      )}

      {/* Student prediction table */}
      <section className="card" style={{ marginTop: 14 }}>
        <div className="cardHead">
          <div>
            <p>Student-Level</p>
            <h3>Prediction Results ({filtered.length} students)</h3>
          </div>
        </div>

        <div style={{ display: "flex", gap: 10, marginTop: 14, flexWrap: "wrap" }}>
          <div style={{ position: "relative", flex: 1, minWidth: 200 }}>
            <Search size={16} style={{ position: "absolute", left: 10, top: 14, color: "#64748b" }} />
            <input
              type="text"
              placeholder="Search by student ID, row, or grade…"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              style={{
                width: "100%", height: 44, paddingLeft: 34, background: "#0A1728",
                border: "1px solid #21324a", borderRadius: 8, color: "#fff", outline: "none",
              }}
            />
          </div>
          <select
            value={riskFilter}
            onChange={(e) => { setRiskFilter(e.target.value); setPage(1); }}
            style={{
              height: 44, background: "#0A1728", border: "1px solid #21324a",
              borderRadius: 8, color: "#fff", padding: "0 12px", outline: "none",
            }}
          >
            <option value="All">All Risk Levels</option>
            <option value="Low Risk">Low Risk</option>
            <option value="Moderate Risk">Moderate Risk</option>
            <option value="High Risk">High Risk</option>
          </select>
        </div>

        <div style={{ overflowX: "auto", marginTop: 14 }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid #21324a", color: "#94A3B8", fontSize: 11 }}>
                {[
                  ["Student", "student_id"],
                  ["Studytime", "studytime"],
                  ["Failures", "failures"],
                  ["Absences", "absences"],
                  ["G1", "G1"],
                  ["G2", "G2"],
                  ["Actual G3", "actual_G3"],
                  ["Predicted G3", "predicted_grade"],
                  ["Percentage", "predicted_percentage"],
                  ["Risk", "risk_category"],
                  ["Suggestion", "improvement_suggestion"],
                ].map(([label, field]) => (
                  <th
                    key={field}
                    onClick={() => toggleSort(field)}
                    style={{ padding: "12px 6px", textAlign: "left", cursor: "pointer", whiteSpace: "nowrap" }}
                  >
                    {label} <SortIcon field={field} />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {paged.map((r: any, i: number) => (
                <tr key={i} style={{ borderBottom: "1px solid #21324a" }}>
                  <td style={{ padding: "10px 6px" }}>{r.student_id || `Row ${r.row}`}</td>
                  <td style={{ padding: "10px 6px" }}>{r.studytime}</td>
                  <td style={{ padding: "10px 6px" }}>{r.failures}</td>
                  <td style={{ padding: "10px 6px" }}>{r.absences}</td>
                  <td style={{ padding: "10px 6px" }}>{r.G1}</td>
                  <td style={{ padding: "10px 6px" }}>{r.G2}</td>
                  <td style={{ padding: "10px 6px" }}>{r.actual_G3 ?? "—"}</td>
                  <td style={{ padding: "10px 6px", fontWeight: 700 }}>{r.predicted_grade}</td>
                  <td style={{ padding: "10px 6px", color: "#67A6F8" }}>{r.predicted_percentage}%</td>
                  <td style={{ padding: "10px 6px" }}>
                    <span
                      style={{
                        display: "inline-block",
                        padding: "4px 8px",
                        borderRadius: 12,
                        fontSize: 11,
                        fontWeight: 700,
                        background:
                          r.risk_category === "High Risk" ? "#4A1D2A"
                            : r.risk_category === "Moderate Risk" ? "#493814"
                            : "#12372F",
                        color:
                          r.risk_category === "High Risk" ? "#FDA4AF"
                            : r.risk_category === "Moderate Risk" ? "#FACC15"
                            : "#67E8C6",
                      }}
                    >
                      {r.risk_category}
                    </span>
                  </td>
                  <td style={{ padding: "10px 6px", fontSize: 11, color: "#94A3B8", maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis" }}>
                    {r.improvement_suggestion}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div style={{ display: "flex", justifyContent: "center", alignItems: "center", gap: 8, marginTop: 16 }}>
            <button
              onClick={() => setPage(Math.max(1, page - 1))}
              disabled={page === 1}
              style={{ padding: "6px 12px", background: "#13243a", border: "1px solid #315480", borderRadius: 6, color: "#fff", cursor: "pointer" }}
            >
              Previous
            </button>
            <span style={{ fontSize: 13, color: "#94A3B8" }}>
              Page {page} of {totalPages}
            </span>
            <button
              onClick={() => setPage(Math.min(totalPages, page + 1))}
              disabled={page === totalPages}
              style={{ padding: "6px 12px", background: "#13243a", border: "1px solid #315480", borderRadius: 6, color: "#fff", cursor: "pointer" }}
            >
              Next
            </button>
          </div>
        )}
      </section>

      {/* Invalid records */}
      {data.invalid_rows?.length > 0 && (
        <section className="card" style={{ marginTop: 14 }}>
          <div className="cardHead">
            <div>
              <p>Validation</p>
              <h3>Invalid Records ({data.invalid_rows.length})</h3>
            </div>
          </div>
          <div style={{ overflowX: "auto", marginTop: 12 }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: "1px solid #21324a", color: "#94A3B8", fontSize: 11 }}>
                  <th style={{ padding: "10px 6px", textAlign: "left" }}>Row</th>
                  <th style={{ padding: "10px 6px", textAlign: "left" }}>Errors</th>
                  <th style={{ padding: "10px 6px", textAlign: "left" }}>Data</th>
                </tr>
              </thead>
              <tbody>
                {data.invalid_rows.slice(0, 50).map((row: any, i: number) => (
                  <tr key={i} style={{ borderBottom: "1px solid #21324a" }}>
                    <td style={{ padding: "8px 6px", color: "#FDA4AF" }}>{row.row}</td>
                    <td style={{ padding: "8px 6px" }}>
                      {row.errors.map((e: string, j: number) => (
                        <div key={j} style={{ color: "#FACC15", fontSize: 11, marginBottom: 2 }}>
                          <AlertTriangle size={11} /> {e}
                        </div>
                      ))}
                    </td>
                    <td style={{ padding: "8px 6px", fontSize: 11, color: "#94A3B8", fontFamily: "monospace" }}>
                      {JSON.stringify(row.data || {})}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
