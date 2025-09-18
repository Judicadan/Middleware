// src/pages/Overview.tsx
import React, { useEffect, useState } from "react";

type KPIWindow = {
  volume_total: number;
  accepted: number;
  sent_ok: number;
  failed: number;
  retrying: number;
  success_rate: number; // 0..1
  failure_rate: number; // 0..1
};

type KPIResponse = {
  generated_at_utc: string;
  window_24h: KPIWindow;
  window_7d: KPIWindow;
};

const API_BASE =
  (import.meta as any).env?.VITE_API_BASE || "http://127.0.0.1:8000";

export default function Overview() {
  const [kpi, setKpi] = useState<KPIResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setErr(null);
    try {
      const token = localStorage.getItem("admin_token");
      if (!token) throw new Error("Aucun token admin trouvé (non connecté).");
      const res = await fetch(`${API_BASE}/admin/kpi`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        const text = await res.text().catch(() => "");
        throw new Error(text || `Erreur API: ${res.status}`);
      }
      const data = (await res.json()) as KPIResponse;
      setKpi(data);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const styles: Record<string, React.CSSProperties> = {
    page: {
      minHeight: "100vh",
      background:
        "linear-gradient(180deg, #F9FAFB 0%, #F3F4F6 100%)",
      padding: "24px",
    },
    container: {
      maxWidth: 1200,
      margin: "0 auto",
    },
    header: {
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
      marginBottom: 16,
    },
    title: {
      fontSize: 22,
      fontWeight: 800,
      letterSpacing: "-0.02em",
      color: "#111827",
    },
    refreshBtn: {
      height: 38,
      padding: "0 14px",
      borderRadius: 10,
      border: "1px solid #E5E7EB",
      background: "#fff",
      fontWeight: 700,
      cursor: "pointer",
    },
    grid: {
      display: "grid",
      gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
      gap: 16,
      marginBottom: 16,
    },
    card: {
      border: "1px solid #E5E7EB",
      background: "#fff",
      borderRadius: 16,
      padding: 16,
      boxShadow:
        "0 10px 15px -3px rgba(0,0,0,0.06), 0 4px 6px -2px rgba(0,0,0,0.03)",
    },
    kpiLabel: {
      fontSize: 13,
      color: "#6B7280",
      marginBottom: 6,
      fontWeight: 600,
    },
    kpiValue: {
      fontSize: 26,
      fontWeight: 800,
      letterSpacing: "-0.02em",
      color: "#111827",
    },
    row: {
      display: "grid",
      gridTemplateColumns: "1fr 1fr",
      gap: 16,
    },
    panel: {
      border: "1px solid #E5E7EB",
      background: "#fff",
      borderRadius: 16,
      padding: 16,
      minHeight: 220,
      boxShadow:
        "0 10px 15px -3px rgba(0,0,0,0.06), 0 4px 6px -2px rgba(0,0,0,0.03)",
    },
    panelTitle: {
      fontSize: 16,
      fontWeight: 800,
      letterSpacing: "-0.02em",
      color: "#111827",
      marginBottom: 8,
    },
    hint: { fontSize: 13, color: "#6B7280" },
    error: {
      color: "#DC2626",
      fontSize: 14,
      marginTop: 8,
    },
    small: { fontSize: 12, color: "#9CA3AF", marginTop: 6 },
  };

  const w24 = kpi?.window_24h;
  const w7 = kpi?.window_7d;

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <div style={styles.header}>
          <div style={styles.title}>Overview</div>
          <button onClick={load} style={styles.refreshBtn} disabled={loading}>
            {loading ? "Chargement…" : "Rafraîchir"}
          </button>
        </div>

        {err && <div style={styles.error}>⚠️ {err}</div>}

        {/* KPI cards 24h */}
        <div style={styles.grid}>
          <div style={styles.card}>
            <div style={styles.kpiLabel}>Volume (24h)</div>
            <div style={styles.kpiValue}>{w24?.volume_total ?? "—"}</div>
            <div style={styles.small}>
              Généré à&nbsp;
              <code>{kpi?.generated_at_utc ?? "—"}</code>
            </div>
          </div>
          <div style={styles.card}>
            <div style={styles.kpiLabel}>Acceptées (24h)</div>
            <div style={styles.kpiValue}>{w24?.accepted ?? "—"}</div>
          </div>
          <div style={styles.card}>
            <div style={styles.kpiLabel}>Transmises OK (24h)</div>
            <div style={styles.kpiValue}>{w24?.sent_ok ?? "—"}</div>
          </div>
          <div style={styles.card}>
            <div style={styles.kpiLabel}>Échecs (24h)</div>
            <div style={styles.kpiValue}>{w24?.failed ?? "—"}</div>
          </div>
        </div>

        {/* Panneaux secondaires : 7j + remarques */}
        <div style={styles.row}>
          <div style={styles.panel}>
            <div style={styles.panelTitle}>Bilan 7 jours</div>
            <div style={styles.hint}>
              Volume: <b>{w7?.volume_total ?? "—"}</b> ·
              &nbsp;Succès:{" "}
              <b>
                {w7?.success_rate != null
                  ? `${Math.round(w7.success_rate * 100)}%`
                  : "—"}
              </b>{" "}
              · Échecs:{" "}
              <b>
                {w7?.failure_rate != null
                  ? `${Math.round(w7.failure_rate * 100)}%`
                  : "—"}
              </b>
            </div>
            <div style={styles.small}>
              Acceptées: {w7?.accepted ?? "—"} · OK: {w7?.sent_ok ?? "—"} ·
              Échecs: {w7?.failed ?? "—"} · Retentes: {w7?.retrying ?? "—"}
            </div>
          </div>

          <div style={styles.panel}>
            <div style={styles.panelTitle}>Notes</div>
            <div style={styles.hint}>
              Cette section pourra accueillir un petit graphique, ou des alertes
              (ex: files de retry en hausse, indisponibilités MFI détectées,
              etc.).
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
