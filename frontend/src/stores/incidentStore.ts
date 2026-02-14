import { create } from "zustand";
import type { Incident, Investigation, TraceStep } from "../api/types";

type IncidentStore = {
  incidents: Incident[];
  selectedIncident: Incident | null;
  activeInvestigation: Investigation | null;
  liveTraceSteps: TraceStep[];
  setIncidents: (incidents: Incident[]) => void;
  addIncident: (incident: Incident) => void;
  updateIncident: (incident: Incident) => void;
  setSelectedIncident: (incident: Incident | null) => void;
  setActiveInvestigation: (investigation: Investigation | null) => void;
  addTraceStep: (step: TraceStep) => void;
};

export const useIncidentStore = create<IncidentStore>((set) => ({
  incidents: [],
  selectedIncident: null,
  activeInvestigation: null,
  liveTraceSteps: [],
  setIncidents: (incidents) => set({ incidents }),
  addIncident: (incident) => set((state) => ({ incidents: [incident, ...state.incidents] })),
  updateIncident: (incident) =>
    set((state) => ({
      incidents: state.incidents.map((item) => (item.id === incident.id ? incident : item)),
    })),
  setSelectedIncident: (selectedIncident) => set({ selectedIncident }),
  setActiveInvestigation: (activeInvestigation) => set({ activeInvestigation }),
  addTraceStep: (step) => set((state) => ({ liveTraceSteps: [...state.liveTraceSteps, step] })),
}));
