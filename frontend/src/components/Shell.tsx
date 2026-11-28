"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, BookOpenCheck, BrainCircuit, LayoutDashboard, Info, Menu, Upload, X, FileBarChart } from "lucide-react";
import { useState } from "react";

const links = [
  ["/", "Dashboard", LayoutDashboard],
  ["/upload", "Upload Dataset", Upload],
  ["/results", "Analysis Results", FileBarChart],
  ["/predict", "Predict Performance", BrainCircuit],
  ["/analytics", "Analytics", BarChart3],
  ["/model", "Model Insights", BookOpenCheck],
  ["/about", "About Project", Info],
] as const;

export default function Shell({children}: {children: React.ReactNode}) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  return <div className="shell">
    <aside className={`sidebar ${open ? "open" : ""}`}>
      <button className="close" onClick={() => setOpen(false)}><X size={20}/></button>
      <div className="brand"><div className="brandMark">EP</div><div><b>EduPredict</b><span>Academic Analytics</span></div></div>
      <nav>{links.map(([href,label,Icon]) => <Link key={href} href={href} onClick={()=>setOpen(false)} className={pathname===href?"active":""}><Icon size={18}/>{label}</Link>)}</nav>
      <div className="sideFoot"><span className="statusDot"/> API-ready student analytics</div>
    </aside>
    {open && <button className="backdrop" onClick={()=>setOpen(false)} aria-label="Close menu"/>}
    <main className="main"><header className="topbar"><button className="menu" onClick={()=>setOpen(true)}><Menu size={22}/></button><div><p>Student Performance Suite</p><span>UCI Portuguese Dataset</span></div></header>{children}</main>
  </div>
}
