// src/pages/Transactions.tsx
import { useEffect, useMemo, useState } from "react";

const API_BASE =
  (import.meta as any).env?.VITE_API_BASE || "http://127.0.0.1:8000";

type TxStatus = "ACCEPTED" | "SENT_OK" | "FAILED" | "RETRYING" | string;

type TxLog = {
  tx_id: string;
  source: string;
  target: string;
  status: TxStatus;
  created_at: string; // ISO
  updated_at?: string; // ISO
  body_sha256?: string | null;
  sig_key_id?: string | null;
};

type Filters = {
  source?: string;
  target?: string;
  status?: TxStatus | "";
  since_days?: number | "";
};

export default function Transactions() {
  // ---------------- state
  const [rows, setRows] = useState<TxLog[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [status, setStatus] = useState<TxStatus | "">("");
  const [sinceDays, setSinceDays] = useState<number | "">("");

  const [limit, setLimit] = useState(10);
  const [page, setPage] = useState(0);

  const [detail, setDetail] = useState<TxLog | null>(null);
  const offset = page * limit;

  const token = useMemo(() => localStorage.getItem("admin_token") || "", []);

  // ---------------- helpers
  function pillStyle(s: TxStatus): React.CSSProperties {
    const base: React.CSSProperties = {
      display: "inline-block",
      padding: "2px 8px",
      borderRadius: 999,
      fontSize: 12,
      fontWeight: 700,
      letterSpacing: ".2px",
      border: "1px solid transparent",
    };
    if (s === "ACCEPTED")
      return { ...base, color: "#065F46", background: "#D1FAE5", borderColor: "#A7F3D0" };
    if (s === "SENT_OK")
      return { ...base, color: "#1D4ED8", background: "#DBEAFE", borderColor: "#BFDBFE" };
    if (s === "FAILED")
      return { ...base, color: "#991B1B", background: "#FEE2E2", borderColor: "#FECACA" };
    if (s === "RETRYING")
      return { ...base, color: "#92400E", background: "#FEF3C7", borderColor: "#FDE68A" };
    return { ...base, background: "#E5E7EB", color: "#111827", borderColor: "#D1D5DB" };
  }

  async function fetchLogs() {
    setLoading(true);
    setErr(null);
    try {
      const u = new URL(`${API_BASE}/admin/logs`);
      if (source.trim()) u.searchParams.set("source", source.trim());
      if (target.trim()) u.searchParams.set("target", target.trim());
      if (status) u.searchParams.set("status", status);
      if (sinceDays !== "" && Number(sinceDays) > 0)
        u.searchParams.set("since_days", String(sinceDays));
      u.searchParams.set("limit", String(limit));
      u.searchParams.set("offset", String(offset));

      const res = await fetch(u.toString(), {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => "");
        throw new Error(txt || `HTTP ${res.status}`);
      }
      const data = (await res.json()) as TxLog[];
      setRows(data);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setLoading(false);
    }
  }

  async function fetchOne(tx_id: string) {
    try {
      const res = await fetch(`${API_BASE}/admin/logs/${tx_id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = (await res.json()) as TxLog;
      setDetail(data);
    } catch (e: any) {
      alert(e?.message || "Erreur détail");
    }
  }

  function toCSV(items: TxLog[]) {
    const head = ["tx_id", "source", "target", "status", "created_at", "updated_at", "body_sha256", "sig_key_id"];
    const esc = (v: any) =>
      `"${String(v ?? "").replaceAll('"', '""')}"`;
    const lines = [
      head.join(","),
      ...items.map((r) =>
        [
          r.tx_id,
          r.source,
          r.target,
          r.status,
          r.created_at,
          r.updated_at ?? "",
          r.body_sha256 ?? "",
          r.sig_key_id ?? "",
        ].map(esc).join(",")
      ),
    ];
    return lines.join("\n");
  }

  function downloadCSV() {
    const blob = new Blob([toCSV(rows)], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const dt = new Date().toISOString().slice(0,19).replace(/[:T]/g,"-");
    a.download = `transactions_page-${page+1}_${dt}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async function purgeOlder() {
    const v = prompt("Delete logs older than N days (1..365)?", "30");
    if (!v) return;
    const days = Number(v);
    if (!Number.isFinite(days) || days < 1 || days > 365) {
      alert("Valeur invalide (1..365)");
      return;
    }
    if (!confirm(`Confirmer la suppression des logs de plus de ${days} jours ?`)) return;
    try {
      const res = await fetch(`${API_BASE}/admin/logs/purge?older_than_days=${days}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        const txt = await res.text().catch(() => "");
        throw new Error(txt || `HTTP ${res.status}`);
      }
      await fetchLogs(); // rafraîchir
      alert("Purge effectuée.");
    } catch (e: any) {
      alert(e?.message || "Erreur purge");
    }
  }

  // charge initiale
  useEffect(() => {
    fetchLogs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, limit]); // filtres via bouton "Go"

  // ---------------- styles (sobre, proche maquette)
  const box: React.CSSProperties = {
    background: "#fff",
    border: "1px solid #E5E7EB",
    borderRadius: 12,
    padding: 16,
    boxShadow: "0 1px 2px rgba(0,0,0,0.03)",
  };

  const input: React.CSSProperties = {
    height: 36,
    borderRadius: 10,
    border: "1px solid #E5E7EB",
    padding: "0 10px",
    fontSize: 14,
    outline: "none",
  };

  const btn: React.CSSProperties = {
    height: 36,
    borderRadius: 10,
    border: "1px solid #D1D5DB",
    background: "#fff",
    cursor: "pointer",
    padding: "0 12px",
    fontWeight: 700,
  };

  const btnPrimary: React.CSSProperties = {
    ...btn,
    color: "#fff",
    border: "1px solid #2563EB",
    background: "linear-gradient(180deg, #3B82F6, #2563EB)",
  };

  // ---------------- render
  return (
    <div style={{ display: "grid", gap: 16 }}>
      {/* Titre + actions */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ fontSize: 22, fontWeight: 800, color: "#0F172A" }}>Transactions</div>
        <div style={{ display: "flex", gap: 8 }}>
          <button style={btn} onClick={downloadCSV}>Download CSV</button>
          <button style={{ ...btn, color: "#B91C1C", borderColor: "#FCA5A5", background: "#FEF2F2" }} onClick={purgeOlder}>
            Purge older than… days
          </button>
        </div>
      </div>

      {/* Filtres */}
      <div style={box}>
        <div style={{ fontWeight: 800, color: "#111827", marginBottom: 10 }}>Filtres</div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 180px 160px 100px", gap: 8 }}>
          <input
            placeholder="from (source)"
            value={source}
            onChange={(e) => setSource(e.target.value)}
            style={input}
          />
          <input
            placeholder="to (target)"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            style={input}
          />
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as TxStatus | "")}
            style={{ ...input, height: 38 }}
          >
            <option value="">status</option>
            <option value="ACCEPTED">ACCEPTED</option>
            <option value="SENT_OK">SENT_OK</option>
            <option value="FAILED">FAILED</option>
            <option value="RETRYING">RETRYING</option>
          </select>
          <input
            type="number"
            min={1}
            max={365}
            placeholder="since_days"
            value={sinceDays}
            onChange={(e) =>
              setSinceDays(e.target.value === "" ? "" : Number(e.target.value))
            }
            style={input}
          />
          <button
            style={btnPrimary}
            onClick={(e) => {
              e.preventDefault();
              setPage(0);
              fetchLogs();
            }}
          >
            Go
          </button>
        </div>
        <div style={{ marginTop: 10, display: "flex", gap: 8 }}>
          <button
            style={btn}
            onClick={(e) => {
              e.preventDefault();
              setSource("");
              setTarget("");
              setStatus("");
              setSinceDays("");
              setPage(0);
              fetchLogs();
            }}
          >
            Reset
          </button>
        </div>
      </div>

      {/* Tableau */}
      <div style={box}>
        <div style={{ color: "#6B7280", fontSize: 14, marginBottom: 8 }}>
          {loading ? "Loading…" : `${rows.length} résultats`}
          {err && <span style={{ color: "#B91C1C", marginLeft: 8 }}>— {err}</span>}
        </div>

        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 0 }}>
            <thead>
              <tr style={{ textAlign: "left", color: "#6B7280", fontSize: 12 }}>
                <th style={{ padding: "8px 10px" }}>tx_id</th>
                <th style={{ padding: "8px 10px" }}>source</th>
                <th style={{ padding: "8px 10px" }}>target</th>
                <th style={{ padding: "8px 10px" }}>status</th>
                <th style={{ padding: "8px 10px" }}>created_at (UTC)</th>
                <th style={{ padding: "8px 10px", textAlign: "right" }}> </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.tx_id} style={{ borderTop: "1px solid #F3F4F6" }}>
                  <td style={{ padding: "10px" }}>
                    <code style={{ fontSize: 12 }}>{r.tx_id}</code>
                  </td>
                  <td style={{ padding: "10px" }}>{r.source}</td>
                  <td style={{ padding: "10px" }}>{r.target}</td>
                  <td style={{ padding: "10px" }}>
                    <span style={pillStyle(r.status)}>{r.status}</span>
                  </td>
                  <td style={{ padding: "10px" }}>
                    {new Date(r.created_at).toISOString().replace("T", " ").slice(0, 19)}Z
                  </td>
                  <td style={{ padding: "10px", textAlign: "right" }}>
                    <button
                      style={btn}
                      onClick={(e) => {
                        e.preventDefault();
                        fetchOne(r.tx_id);
                      }}
                    >
                      View
                    </button>
                  </td>
                </tr>
              ))}
              {rows.length === 0 && !loading && (
                <tr>
                  <td colSpan={6} style={{ padding: 16, color: "#6B7280" }}>
                    Aucun résultat pour ces filtres.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* pagination */}
        <div style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span style={{ color: "#6B7280", fontSize: 12 }}>Rows per page</span>
            <select
              value={limit}
              onChange={(e) => {
                setLimit(Number(e.target.value));
                setPage(0);
              }}
              style={{ ...input, height: 34 }}
            >
              {[10, 20, 50].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              style={btn}
              onClick={(e) => {
                e.preventDefault();
                setPage((p) => Math.max(0, p - 1));
              }}
              disabled={page === 0}
            >
              ◀ Prev
            </button>
            <button
              style={btn}
              onClick={(e) => {
                e.preventDefault();
                // heuristique: si on a moins que limit, probablement pas de page suivante
                if (rows.length < limit) return;
                setPage((p) => p + 1);
              }}
              disabled={rows.length < limit}
            >
              Next ▶
            </button>
          </div>
        </div>
      </div>

      {/* Modal détail très simple */}
      {detail && (
        <div
          onClick={() => setDetail(null)}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.35)",
            display: "grid",
            placeItems: "center",
            zIndex: 50,
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              width: "min(720px, 92vw)",
              ...box,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ fontWeight: 800, fontSize: 16 }}>Transaction detail</div>
              <button style={btn} onClick={() => setDetail(null)}>Close</button>
            </div>
            <div style={{ marginTop: 12 }}>
              <pre style={{ margin: 0, fontSize: 12, whiteSpace: "pre-wrap" }}>
                {JSON.stringify(detail, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
