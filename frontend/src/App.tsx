import { Link, Route, Routes, useLocation } from "react-router-dom";

import Dashboard from "./pages/Dashboard";
import IncidentPage from "./pages/IncidentPage";
import KnowledgePage from "./pages/KnowledgePage";

export default function App() {
  const location = useLocation();

  const navLink = (to: string, label: string) => {
    const active = location.pathname === to;
    return (
      <Link
        to={to}
        className={`rounded-md px-3 py-1.5 text-sm font-medium transition-all ${active ? "bg-slate-800 text-cyan-300" : "text-slate-400 hover:text-slate-200"
          }`}
      >
        {label}
      </Link>
    );
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-50 border-b border-slate-800/80 bg-slate-900/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3">
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-cyan-500 to-blue-600 text-sm font-bold shadow-lg shadow-cyan-500/20">
              S
            </div>
            <span className="text-lg font-bold bg-gradient-to-r from-cyan-300 to-blue-400 bg-clip-text text-transparent">
              Synapse
            </span>
          </Link>
          <nav className="flex gap-1">
            {navLink("/", "Dashboard")}
            {navLink("/knowledge", "Knowledge")}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-8">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/incidents/:incidentId" element={<IncidentPage />} />
          <Route path="/knowledge" element={<KnowledgePage />} />
        </Routes>
      </main>
    </div>
  );
}
