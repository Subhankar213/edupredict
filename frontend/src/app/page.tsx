"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { Database, GraduationCap, Clock3, Activity } from "lucide-react";

export default function Dashboard() {
  const [analytics, setAnalytics] = useState<any>(null);
  const [model, setModel] = useState<any>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([api<any>("/analytics"), api<any>("/model-info")])
      .then(([a, m]) => {
        setAnalytics(a);
        setModel(m);
      })
      .catch((e) => setError(e.message));
  }, []);

  const cards = [
    {
      label: "Dataset Records",
      value: analytics?.record_count,
      icon: Database,
    },
    {
      label: "Average Final Grade",
      value:
        analytics?.average_g3 != null
          ? `${analytics.average_g3}/20`
          : undefined,
      icon: GraduationCap,
    },
    {
      label: "Average Study Time",
      value: analytics?.average_studytime,
      icon: Clock3,
    },
    {
      label: "Selected Model",
      value: model?.selected_model,
      icon: Activity,
    },
  ];

  return (
    <div className="content">
      <div className="pageHead">
        <div>
          <p className="eyebrow">OVERVIEW</p>
          <h1>Academic Performance Dashboard</h1>
        </div>
        <span className="live">
          <i /> Live dataset
        </span>
      </div>

      {error && <div className="error">{error}</div>}
      <section className="cards">
        {cards.map(({ label, value, icon: Icon }, i) => (
          <article className="card stat" key={label}>
            <div className="statIcon">
              <Icon size={20} />
            </div>
            <div>
              <p>{label}</p>
              <h2>{value ?? "—"}</h2>
            </div>
            <span>0{i + 1}</span>
          </article>
        ))}
      </section>
      <section className="grid2">
        <article className="card chartCard">
          <div className="cardHead">
            <div>
              <p>Dataset</p>
              <h3>Final grade distribution</h3>
            </div>
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics?.grade_distribution || []}>
                <XAxis dataKey="grade" stroke="#64748b" />
                <YAxis stroke="#64748b" />
                <Tooltip
                  contentStyle={{
                    background: "#111F32",
                    border: "1px solid #26384f",
                  }}
                />
                <Bar
                  dataKey="count"
                  fill="#3B82F6"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
        <article className="card chartCard">
          <div className="cardHead">
            <div>
              <p>Model</p>
              <h3>Test performance</h3>
            </div>
          </div>
          {model && (
            <div className="metricGrid">
              <div>
                <span>MAE</span>
                <b>{model.MAE.toFixed(3)}</b>
              </div>
              <div>
                <span>RMSE</span>
                <b>{model.RMSE.toFixed(3)}</b>
              </div>
              <div>
                <span>R²</span>
                <b>{model.R2.toFixed(3)}</b>
              </div>
            </div>
          )}
          <p className="note">
            Metrics are calculated on the held-out 20% test set. R² indicates
            variance explained, not accuracy.
          </p>
        </article>
      </section>
    </div>
  );
}
