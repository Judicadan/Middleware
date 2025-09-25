// src/pages/Microfinances.tsx
import { useEffect, useMemo, useState } from "react";

type MFI = {
  id: number;
  name: string;
  api_base_url: string;
  expected_format: "JSON" | "XML" | "SOAP";
  soap_action?: string | null;
  is_active: boolean;
  client_id?: string | null;
  hmac_key_id?: string | null;
};

type MFIForm = {
  name: string;
  api_base_url: string;
  expected_format: "JSON" | "XML" | "SOAP";
  soap_action?: string;
  is_active: boolean;
};

type MFICreated = {
  id: number;
  name: string;
  api_base_url: string;
  expected_format: "JSON" | "XML" | "SOAP";
  soap_action?: string | null;
  is_active: boolean;
  client_id?: string | null;
  client_secret?: string | null; // montré une seule fois
  hmac_key_id?: string | null;
  hmac_secret?: string | null;   // montré une seule fois
};

type RotateResp = {
  client_id?: string | null;
  mfi_name?: string;
  active_key: { id: string | null; secret: string };
  prev_key?: { id: string | null; secret: string | null } | null;
};

const API_BASE =
  (import.meta as any).env?.VITE_API_BASE || "http://127.0.0.1:8000";

export default function Microfinances() {
  const token = useMemo(() => localStorage.getItem("admin_token") || "", []);
  const [items, setItems] = useState<MFI[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  // panneau création
  const [openCreate, setOpenCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState<MFIForm>({
    name: "",
    api_base_url: "",
    expected_format: "JSON",
    soap_action: "",
    is_active: true,
  });

  // secrets “une seule fois”
  const [created, setCreated] = useState<MFICreated | null>(null);

  // rotation HMAC (affichage “one-shot”)
  const [rotated, setRotated] = useState<RotateResp | null>(null);

  // vue / édition
  const [selected, setSelected] = useState<MFI | null>(null);
  const [editing, setEditing] = useState<MFI | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  async function safeText(res: Response, fallback: string) {
    try { const t = await res.text(); return t || fallback; } catch { return fallback; }
  }

  async function fetchList(limit = 50) {
    setLoading(true);
    setErr(null);
    try {
      const res = await fetch(`${API_BASE}/admin/mfis/?limit=${limit}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(await safeText(res, "Chargement impossible"));
      const data = (await res.json()) as MFI[];
      setItems(data);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const canCreate =
    !creating &&
    form.name.trim().length >= 2 &&
    /^https?:\/\//i.test(form.api_base_url.trim()) &&
    ["JSON", "XML", "SOAP"].includes(form.expected_format);

  async function createMFI() {
    if (!canCreate) return;
    setCreating(true);
    setErr(null);
    try {
      const payload: any = {
        name: form.name.trim(),
        api_base_url: form.api_base_url.trim(),
        expected_format: form.expected_format,
        is_active: form.is_active,
      };
      if (form.expected_format === "SOAP" && form.soap_action?.trim()) {
        payload.soap_action = form.soap_action.trim();
      }
      const res = await fetch(`${API_BASE}/admin/mfis/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(await safeText(res, "Création impossible"));
      const data = (await res.json()) as MFICreated;

      setCreated(data); // ⚠️ secrets à copier maintenant
      setRotated(null);

      await fetchList();
      setForm({ name: "", api_base_url: "", expected_format: "JSON", soap_action: "", is_active: true });
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setCreating(false);
    }
  }

  async function viewMFI(id: number) {
    setErr(null); setCreated(null); setRotated(null);
    try {
      const res = await fetch(`${API_BASE}/admin/mfis/${id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(await safeText(res, "Lecture impossible"));
      const data = (await res.json()) as MFI;
      setSelected(data);
      setEditing(null);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    }
  }

  function startEdit(m: MFI) {
    setEditing(m);
    setSelected(null);
    setCreated(null);
    setRotated(null);
  }

  async function saveEdit() {
    if (!editing) return;
    setSavingEdit(true);
    setErr(null);
    try {
      const payload: any = {
        name: editing.name,
        api_base_url: editing.api_base_url,
        expected_format: editing.expected_format,
        is_active: editing.is_active,
        soap_action: editing.expected_format === "SOAP" ? editing.soap_action || "" : null,
      };
      const res = await fetch(`${API_BASE}/admin/mfis/${editing.id}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(await safeText(res, "Mise à jour impossible"));
      await fetchList();
      setEditing(null);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setSavingEdit(false);
    }
  }

  async function deleteMFI(id: number) {
    const sure = confirm("Supprimer cette microfinance ?");
    if (!sure) return;
    setErr(null);
    try {
      const res = await fetch(`${API_BASE}/admin/mfis/${id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok && res.status !== 204) {
        throw new Error(await safeText(res, "Suppression impossible"));
      }
      setItems((prev) => prev.filter((x) => x.id !== id));
      if (selected?.id === id) setSelected(null);
      if (editing?.id === id) setEditing(null);
      setCreated(null);
      setRotated(null);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    }
  }

  async function rotateHMAC(id: number, keyId?: string) {
    setErr(null);
    setRotated(null);
    try {
      const url = keyId
        ? `${API_BASE}/admin/mfis/${id}/rotate-hmac?key_id=${encodeURIComponent(keyId)}`
        : `${API_BASE}/admin/mfis/${id}/rotate-hmac`;
      const res = await fetch(url, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(await safeText(res, "Rotation impossible"));
      const data = (await res.json()) as RotateResp;
      setRotated(data); // ⚠️ montrer active_key.secret une seule fois
      await fetchList();
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    }
  }

  const s: Record<string, React.CSSProperties> = {
    header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
    title: { fontSize: 20, fontWeight: 800, color: "#0B1220" },
    btnPrimary: { height: 36, borderRadius: 10, border: "none", background: "linear-gradient(180deg, #3B82F6 0%, #2563EB 100%)", color: "#fff", fontWeight: 700, padding: "0 14px", cursor: "pointer", boxShadow: "inset 0 -2px 0 rgba(255,255,255,0.15)" },
    btnGhost: { height: 32, borderRadius: 10, border: "1px solid #E5E7EB", background: "#fff", padding: "0 10px", cursor: "pointer" },
    grid: { display: "grid", gap: 16, gridTemplateColumns: "1fr 360px" },
    card: { borderRadius: 16, border: "1px solid #E5E7EB", background: "#fff", padding: 16, boxShadow: "0 6px 10px rgba(0,0,0,0.04)" },
    table: { width: "100%", borderCollapse: "separate", borderSpacing: 0 },
    th: { textAlign: "left", fontSize: 12, color: "#6B7280", padding: "10px 8px", borderBottom: "1px solid #E5E7EB" },
    td: { fontSize: 14, color: "#111827", padding: "10px 8px", borderBottom: "1px solid #F3F4F6", verticalAlign: "top" },
    badge: { display: "inline-block", padding: "2px 8px", borderRadius: 999, background: "rgba(59,130,246,0.12)", color: "#1E3A8A", fontSize: 12, fontWeight: 700 },
    empty: { fontSize: 14, color: "#6B7280", padding: "12px 8px" },
    error: { color: "#DC2626", fontSize: 13, marginTop: 8 },
    formLabel: { fontSize: 12, fontWeight: 700, color: "#374151", marginTop: 8 },
    input: { width: "100%", height: 40, borderRadius: 10, border: "1px solid #E5E7EB", padding: "0 12px", outline: "none", fontSize: 14, marginTop: 6 },
    select: { width: "100%", height: 40, borderRadius: 10, border: "1px solid #E5E7EB", padding: "0 10px", outline: "none", fontSize: 14, marginTop: 6, background: "#fff" },
    rowActions: { display: "flex", gap: 8, flexWrap: "wrap" },
    sidePanelTitle: { fontWeight: 800, marginBottom: 8, color: "#111827" },
    line: { fontSize: 14, color: "#111827", marginBottom: 6 },
    smallMuted: { fontSize: 12, color: "#6B7280" },
    secrets: { marginTop: 12, padding: 12, borderRadius: 12, background: "#F9FAFB", border: "1px dashed #E5E7EB", fontSize: 13, color: "#111827" },
    copyBtn: { marginLeft: 8, height: 24, padding: "0 8px", borderRadius: 8, border: "1px solid #E5E7EB", background: "#fff", cursor: "pointer", fontSize: 12, fontWeight: 700 },
    warn: { color: "#B45309", fontSize: 13, marginTop: 8 },
  };

  return (
    <div>
      <div style={s.header}>
        <div style={s.title}>Microfinances</div>
        <div style={{ display: "flex", gap: 8 }}>
          <button style={s.btnGhost} onClick={() => fetchList()}>Rafraîchir</button>
          <button style={s.btnPrimary} onClick={() => { setOpenCreate(v => !v); setCreated(null); setRotated(null); }}>
            {openCreate ? "Fermer" : "+ New MFI"}
          </button>
        </div>
      </div>

      {err && <div style={s.error}>⚠️ {err}</div>}

      <div style={s.grid}>
        {/* Liste */}
        <div style={s.card}>
          <table style={s.table}>
            <thead>
              <tr>
                <th style={s.th}>ID</th>
                <th style={s.th}>Name</th>
                <th style={s.th}>API Base URL</th>
                <th style={s.th}>Format</th>
                <th style={s.th}>Active</th>
                <th style={s.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 && (
                <tr><td style={s.empty} colSpan={6}>{loading ? "Chargement…" : "Aucune MFI enregistrée."}</td></tr>
              )}
              {items.map((m) => (
                <tr key={m.id}>
                  <td style={s.td}>{m.id}</td>
                  <td style={s.td}>{m.name}</td>
                  <td style={s.td}><a href={m.api_base_url} target="_blank" rel="noreferrer">{m.api_base_url}</a></td>
                  <td style={s.td}><span style={s.badge}>{m.expected_format}</span></td>
                  <td style={s.td}>{m.is_active ? "yes" : "no"}</td>
                  <td style={s.td}>
                    <div style={s.rowActions}>
                      <button style={s.btnGhost} onClick={() => viewMFI(m.id)}>View</button>
                      <button style={s.btnGhost} onClick={() => startEdit(m)}>Edit</button>
                      <button style={s.btnGhost} onClick={() => deleteMFI(m.id)}>Delete</button>
                      <button style={s.btnGhost} onClick={() => rotateHMAC(m.id)}>Rotate HMAC</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Panneau latéral */}
        <div style={s.card}>
          {/* création */}
          {openCreate && (
            <div>
              <div style={s.sidePanelTitle}>Create new MFI</div>

              <div style={s.formLabel}>Name</div>
              <input style={s.input} value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} placeholder="Ex: DemoJSON" />

              <div style={s.formLabel}>API Base URL</div>
              <input style={s.input} value={form.api_base_url} onChange={(e) => setForm((f) => ({ ...f, api_base_url: e.target.value }))} placeholder="http://127.0.0.1:9100/" />

              <div style={s.formLabel}>Expected format</div>
              <select style={s.select} value={form.expected_format} onChange={(e) => setForm((f) => ({ ...f, expected_format: e.target.value as MFIForm["expected_format"] }))}>
                <option value="JSON">JSON</option>
                <option value="XML">XML</option>
                <option value="SOAP">SOAP</option>
              </select>

              <div style={s.formLabel}>SOAP Action (optional)</div>
              <input style={{ ...s.input, background: form.expected_format === "SOAP" ? "#fff" : "#F3F4F6" }}
                     disabled={form.expected_format !== "SOAP"} value={form.soap_action}
                     onChange={(e) => setForm((f) => ({ ...f, soap_action: e.target.value }))} placeholder="ex: urn:CreatePayment" />

              <div style={s.formLabel}>Active</div>
              <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <input type="checkbox" checked={form.is_active} onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))} />
                <span>yes</span>
              </label>

              <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                <button style={{ ...s.btnPrimary, opacity: canCreate ? 1 : 0.6, cursor: canCreate ? "pointer" : "not-allowed" }} onClick={createMFI} disabled={!canCreate}>
                  {creating ? "Création…" : "Créer"}
                </button>
                <button style={s.btnGhost} onClick={() => setOpenCreate(false)} type="button">Annuler</button>
              </div>

              {/* Secrets de création (one-shot) */}
              {created && (
                <div style={s.secrets}>
                  {created.client_id && (<div><b>client_id</b>: <code>{created.client_id}</code></div>)}
                  {created.client_secret && (
                    <div>
                      <b>client_secret</b>: <code>{created.client_secret}</code>
                      <button style={s.copyBtn} onClick={() => navigator.clipboard.writeText(created.client_secret!)}>Copier</button>
                    </div>
                  )}
                  <div><b>hmac_key_id</b>: <code>{created.hmac_key_id || "k1"}</code></div>
                  {created.hmac_secret && (
                    <div>
                      <b>hmac_secret</b>: <code>{created.hmac_secret}</code>
                      <button style={s.copyBtn} onClick={() => navigator.clipboard.writeText(created.hmac_secret!)}>Copier</button>
                    </div>
                  )}
                  <div style={s.warn}>⚠️ Note ces secrets maintenant. Ils ne seront plus affichés ensuite.</div>
                </div>
              )}
            </div>
          )}

          {/* vue simple */}
          {!openCreate && selected && !editing && (
            <div>
              <div style={s.sidePanelTitle}>Details</div>
              <div style={s.line}><b>ID:</b> {selected.id}</div>
              <div style={s.line}><b>Name:</b> {selected.name}</div>
              <div style={s.line}><b>API:</b> <a href={selected.api_base_url} target="_blank" rel="noreferrer">{selected.api_base_url}</a></div>
              <div style={s.line}><b>Format:</b> {selected.expected_format}</div>
              {selected.expected_format === "SOAP" && (<div style={s.line}><b>SOAPAction:</b> {selected.soap_action || <i>(none)</i>}</div>)}
              {"client_id" in selected && (<div style={s.line}><b>Client ID:</b> {selected.client_id || <i>n/a</i>}</div>)}
              {"hmac_key_id" in selected && (<div style={s.line}><b>HMAC Key:</b> {selected.hmac_key_id || <i>n/a</i>}</div>)}
              <div style={s.line}><b>Active:</b> {selected.is_active ? "yes" : "no"}</div>
            </div>
          )}

          {/* édition */}
          {!openCreate && editing && (
            <div>
              <div style={s.sidePanelTitle}>Edit MFI</div>
              <div style={s.formLabel}>Name</div>
              <input style={s.input} value={editing.name} onChange={(e) => setEditing((m) => (m ? { ...m, name: e.target.value } : m))} />
              <div style={s.formLabel}>API Base URL</div>
              <input style={s.input} value={editing.api_base_url} onChange={(e) => setEditing((m) => (m ? { ...m, api_base_url: e.target.value } : m))} />
              <div style={s.formLabel}>Expected format</div>
              <select style={s.select} value={editing.expected_format} onChange={(e) => setEditing((m) => (m ? { ...m, expected_format: e.target.value as MFI["expected_format"] } : m))}>
                <option value="JSON">JSON</option><option value="XML">XML</option><option value="SOAP">SOAP</option>
              </select>
              <div style={s.formLabel}>SOAP Action (optional)</div>
              <input style={{ ...s.input, background: editing.expected_format === "SOAP" ? "#fff" : "#F3F4F6" }}
                     disabled={editing.expected_format !== "SOAP"} value={editing.soap_action || ""} onChange={(e) => setEditing((m) => (m ? { ...m, soap_action: e.target.value } : m))} />
              <div style={s.formLabel}>Active</div>
              <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <input type="checkbox" checked={editing.is_active} onChange={(e) => setEditing((m) => (m ? { ...m, is_active: e.target.checked } : m))} />
                <span>yes</span>
              </label>
              <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                <button style={s.btnPrimary} onClick={saveEdit} disabled={savingEdit}>{savingEdit ? "Enregistrement…" : "Enregistrer"}</button>
                <button style={s.btnGhost} onClick={() => setEditing(null)} type="button">Annuler</button>
              </div>
            </div>
          )}

          {/* secrets de rotation (one-shot) */}
          {rotated && (
            <div style={s.secrets}>
              {rotated.client_id && (<div><b>client_id</b>: <code>{rotated.client_id}</code></div>)}
              {rotated.mfi_name && (<div><b>MFI</b>: <code>{rotated.mfi_name}</code></div>)}
              <div><b>active_key.id</b>: <code>{rotated.active_key.id || "n/a"}</code></div>
              <div>
                <b>active_key.secret</b>: <code>{rotated.active_key.secret}</code>
                <button style={s.copyBtn} onClick={() => navigator.clipboard.writeText(rotated.active_key.secret)}>Copier</button>
              </div>
              {rotated.prev_key && (rotated.prev_key.id || rotated.prev_key.secret) && (
                <>
                  <div><b>prev_key.id</b>: <code>{rotated.prev_key.id || "n/a"}</code></div>
                  <div><b>prev_key.secret</b>: <code>{rotated.prev_key.secret || "n/a"}</code></div>
                </>
              )}
              <div style={s.warn}>⚠️ Donne ce nouveau secret à la MFI (période de chevauchement recommandée si tu utilises prev_key).</div>
            </div>
          )}

          {/* aide */}
          {!openCreate && !selected && !editing && !created && !rotated && (
            <div>
              <div style={s.sidePanelTitle}>Aide</div>
              <div style={s.smallMuted}>
                Sélectionne une ligne pour afficher les détails, clique <b>+ New MFI</b> pour créer, ou <b>Rotate HMAC</b> pour changer la clé.
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
