// src/pages/Health.tsx
import { useEffect, useMemo, useState } from "react";

type Health = {
  app?: { version?: string; utc_now?: string; uptime_s?: number };
  db?: { ok?: boolean; latency_ms?: number };
  worker?: { running?: boolean; queue_size?: number; last_dequeue_at?: string | null };
  smtp?: { configured?: boolean; status?: "ok" | "erreur" | "unknown" | string };
  metrics_1h?: { failed?: number; retrying?: number; sent_ok?: number };
  counts?: { banks?: number; mfis?: number; banks_without_hmac?: number };
};

const API_BASE = (import.meta as any).env?.VITE_API_BASE || "http://127.0.0.1:8000";

export default function Health() {
  const token = useMemo(() => localStorage.getItem("admin_token") || "", []);
  const [data, setData] = useState<Health | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [smtpBusy, setSmtpBusy] = useState(false);
  const [smtpLast, setSmtpLast] = useState<string | null>(null);

  async function fetchHealth() {
    setLoading(true);
    setErr(null);
    try {
      const res = await fetch(`${API_BASE}/admin/health`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(await safeText(res, "Impossible de charger l’état"));
      const json = (await res.json()) as Health;
      setData(json);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchHealth();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function testSMTP() {
    setSmtpBusy(true);
    setErr(null);
    try {
      const res = await fetch(`${API_BASE}/admin/health/test-smtp`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const ok = res.ok;
      const text = await safeText(res, ok ? "SMTP OK" : "SMTP KO");
      setSmtpLast(text);
      // On rafraîchit l’état global après le test
      fetchHealth();
    } catch (e: any) {
      setSmtpLast("Erreur de test SMTP");
    } finally {
      setSmtpBusy(false);
    }
  }

  const s: Record<string, React.CSSProperties> = {
    header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
    title: { fontSize: 20, fontWeight: 800, color: "#0B1220" },
    actions: { display: "flex", gap: 8 },
    btnGhost: {
      height: 32, borderRadius: 10, border: "1px solid #E5E7EB",
      background: "#fff", padding: "0 10px", cursor: "pointer", fontWeight: 700,
    },
    grid: { display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))" },
    card: {
      borderRadius: 16, border: "1px solid #E5E7EB", background: "#fff",
      padding: 16, boxShadow: "0 6px 10px rgba(0,0,0,0.04)",
    },
    cardTitle: { fontWeight: 800, color: "#0B1220", marginBottom: 10 },
    row: { display: "flex", alignItems: "center", justifyContent: "space-between", margin: "8px 0" },
    label: { color: "#374151", fontSize: 13, fontWeight: 700 },
    value: { color: "#111827", fontSize: 14, fontWeight: 700 },
    subtle: { color: "#6B7280", fontSize: 12 },
    error: { color: "#DC2626", fontSize: 13, marginBottom: 8 },
    hint: { color: "#6B7280", fontSize: 12, marginTop: 8 },
    badge: {
      display: "inline-block", padding: "2px 8px", borderRadius: 999,
      fontSize: 12, fontWeight: 800,
    },
  };

  function Badge({ state, text }: { state: "ok" | "warn" | "err"; text: string }) {
    const style: React.CSSProperties = {
      ...s.badge,
      background:
        state === "ok" ? "rgba(16,185,129,0.15)" : state === "warn" ? "rgba(245,158,11,0.15)" : "rgba(239,68,68,0.15)",
      color: state === "ok" ? "#065F46" : state === "warn" ? "#8B5E00" : "#7F1D1D",
      border: `1px solid ${
        state === "ok" ? "rgba(16,185,129,0.35)" : state === "warn" ? "rgba(245,158,11,0.35)" : "rgba(239,68,68,0.35)"
      }`,
    };
    return <span style={style}>{text}</span>;
  }

  function uptimeToText(s?: number) {
    if (!s && s !== 0) return "-";
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    return `${d}j ${h}h ${m}m`;
    }

  const workerState: "ok" | "warn" | "err" = (() => {
    if (!data?.worker) return "warn";
    if (data.worker.running === false) return "err";
    if ((data.worker.queue_size ?? 0) > 0) return "warn";
    return "ok";
  })();

  const dbState: "ok" | "warn" | "err" = (() => {
    if (!data?.db) return "warn";
    if (data.db.ok === false) return "err";
    const ms = data.db.latency_ms ?? 0;
    if (ms > 50) return "warn";
    return "ok";
  })();

  const smtpState: "ok" | "warn" | "err" = (() => {
    const st = data?.smtp?.status || "unknown";
    const cfg = !!data?.smtp?.configured;
    if (!cfg) return "warn";
    if (st === "ok") return "ok";
    if (st === "unknown") return "warn";
    return "err";
  })();

  return (
    <div>
      <div style={s.header}>
        <div style={s.title}>État du système</div>
        <div style={s.actions}>
          <button style={s.btnGhost} onClick={fetchHealth} disabled={loading}>
            {loading ? "Actualisation…" : "Actualiser"}
          </button>
          <button style={s.btnGhost} onClick={testSMTP} disabled={smtpBusy}>
            {smtpBusy ? "Test SMTP…" : "Tester SMTP"}
          </button>
        </div>
      </div>

      {err && <div style={s.error}>⚠️ {err}</div>}

      <div style={s.grid}>
        {/* Carte Workers */}
        <div style={s.card}>
          <div style={s.cardTitle}>Workers</div>
          <div style={s.row}>
            <div style={s.label}>Statut worker de reprise</div>
            <div style={s.value}>
              <Badge
                state={workerState}
                text={
                  data?.worker?.running
                    ? (data.worker.queue_size ?? 0) > 0
                      ? "Actif (file non vide)"
                      : "Actif"
                    : "Arrêté"
                }
              />
            </div>
          </div>
          <div style={s.row}>
            <div style={s.label}>Taille de la file</div>
            <div style={s.value}>{formatInt(data?.worker?.queue_size)}</div>
          </div>
          <div style={s.row}>
            <div style={s.label}>Dernier retrait de file</div>
            <div style={s.value}>{data?.worker?.last_dequeue_at || "-"}</div>
          </div>
          <div style={s.hint}>Surveille la file : si elle grossit, une panne externe est possible (réseau/MFI).</div>
        </div>

        {/* Carte Sortants (SMTP) */}
        <div style={s.card}>
          <div style={s.cardTitle}>Sortants</div>
          <div style={s.row}>
            <div style={s.label}>SMTP configuré</div>
            <div style={s.value}>
              <Badge state={data?.smtp?.configured ? "ok" : "warn"} text={data?.smtp?.configured ? "Oui" : "Non"} />
            </div>
          </div>
          <div style={s.row}>
            <div style={s.label}>Statut SMTP</div>
            <div style={s.value}>
              <Badge
                state={smtpState}
                text={
                  data?.smtp?.status === "ok"
                    ? "OK"
                    : data?.smtp?.status === "erreur"
                    ? "Erreur"
                    : "Inconnu"
                }
              />
            </div>
          </div>
          {smtpLast && <div style={s.hint}>Dernier test : {smtpLast}</div>}
          <div style={{ ...s.hint, marginTop: 8 }}>
            Astuce : effectue un test après modification des identifiants SMTP.
          </div>
        </div>

        {/* Carte Notes / Système */}
        <div style={s.card}>
          <div style={s.cardTitle}>Notes</div>
          <div style={s.row}>
            <div style={s.label}>Version</div>
            <div style={s.value}>{data?.app?.version || "-"}</div>
          </div>
          <div style={s.row}>
            <div style={s.label}>UTC maintenant</div>
            <div style={s.value}>{data?.app?.utc_now || "-"}</div>
          </div>
          <div style={s.row}>
            <div style={s.label}>Uptime</div>
            <div style={s.value}>{uptimeToText(data?.app?.uptime_s)}</div>
          </div>
          <div style={s.row}>
            <div style={s.label}>Base de données</div>
            <div style={s.value}>
              <Badge state={dbState} text={data?.db?.ok ? "OK" : "KO"} />
            </div>
          </div>
          <div style={s.row}>
            <div style={s.label}>Latence DB</div>
            <div style={s.value}>{(data?.db?.latency_ms ?? 0) + " ms"}</div>
          </div>

          <hr style={{ border: "none", borderTop: "1px solid #F3F4F6", margin: "10px 0" }} />

          <div style={s.row}>
            <div style={s.label}>Transactions (1h)</div>
            <div style={s.subtle}>
              OK: {formatInt(data?.metrics_1h?.sent_ok)} · En reprise: {formatInt(data?.metrics_1h?.retrying)} · Échecs:{" "}
              {formatInt(data?.metrics_1h?.failed)}
            </div>
          </div>

          <div style={s.row}>
            <div style={s.label}>Comptages</div>
            <div style={s.subtle}>
              Banques: {formatInt(data?.counts?.banks)} · MFIs: {formatInt(data?.counts?.mfis)} · Banques sans HMAC:{" "}
              {formatInt(data?.counts?.banks_without_hmac)}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function formatInt(n?: number) {
  if (n === undefined || n === null) return "-";
  return new Intl.NumberFormat("fr").format(n);
}

async function safeText(res: Response, fallback: string) {
  try {
    const t = await res.text();
    return t || fallback;
  } catch {
    return fallback;
  }
}
