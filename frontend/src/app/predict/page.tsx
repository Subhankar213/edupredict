"use client";
import { FormEvent, useState } from "react";
import { api } from "@/lib/api";
import { LoaderCircle, Sparkles } from "lucide-react";

export default function PredictPage(){
 const [form,setForm]=useState({studytime:2,failures:0,absences:4,G1:12,G2:12}); const [result,setResult]=useState<any>(null); const [loading,setLoading]=useState(false); const [error,setError]=useState("");
 const update=(key:string,value:string)=>setForm({...form,[key]:Number(value)});
 async function submit(e:FormEvent){e.preventDefault();setLoading(true);setError("");setResult(null);try{setResult(await api<any>("/predict",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(form)}))}catch(e:any){setError(e.message)}finally{setLoading(false)}}
 return <div className="content"><div className="pageHead"><div><p className="eyebrow">PREDICT</p><h1>Performance Estimator</h1></div></div><div className="predictGrid"><form className="card formCard" onSubmit={submit}><h3>Student information</h3><p className="muted">Enter the five model inputs below.</p><div className="fields">
  {[["studytime","Weekly study time","1–4",1,4],["failures","Previous failures","0–4",0,4],["absences","Absences","0–93",0,93],["G1","First-period grade","0–20",0,20],["G2","Second-period grade","0–20",0,20]].map(([key,label,hint,min,max])=><label key={String(key)}><span>{String(label)} <small>{String(hint)}</small></span><input type="number" required min={Number(min)} max={Number(max)} value={(form as any)[key]} onChange={e=>update(String(key),e.target.value)}/></label>)}</div>
  <button className="primary" disabled={loading}>{loading?<LoaderCircle className="spin" size={18}/>:<Sparkles size={18}/>} {loading?"Analyzing…":"Predict final grade"}</button>{error&&<div className="error">{error}</div>}</form>
  <article className="card resultCard"><p className="eyebrow">MODEL RESULT</p>{result?<><div className="score"><b>{result.predicted_grade}</b><span>/20</span></div><div className="percent">{result.predicted_percentage}% estimated score</div><div className={`risk ${result.risk_category.toLowerCase().replace(" ","-")}`}>{result.risk_category}</div><h3>Recommended action</h3><p>{result.improvement_suggestion}</p><small>Indicative support threshold, not a guaranteed academic result or institutional rule.</small></>:<><div className="emptyResult"><BrainIcon/><h3>Awaiting student details</h3><p>Submit the form to generate a prediction.</p></div></>}</article></div></div>
}
function BrainIcon(){return <div className="brainIcon">EP</div>}
