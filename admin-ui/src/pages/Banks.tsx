// src/pages/Banks.tsx
import { useEffect, useMemo, useState } from "react";

type Bank = {
  id: number;
  name: string;
  client_id: string;
  contact_webhook?: string | null;
  is_active: boolean;
  hmac_key_id?: string | null;
};

type BankCreated = {
  id: number;
  name: string;
  client_id: string;
  client_secret: string;
  contact_webhook?: string | null;
  is_active: boolean;
  hmac_key_id?: string | null;
  hmac_secret?: string | null;
};

type RotateResp = {
  client_id: string;
  active_key: { id: string; secret: string };
  prev_key?: { id: string; secret: string } | null;
};

const API_BASE =
  (import.meta as any).env?.VITE_API_BASE || "http://127.0.0.1:8000";

export default function Banks() {
  const [banks, setBanks] = useState<Bank[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  // Form création
  const [name, setName] = useState("");
  const [webhook, setWebhook] = useState(""); // ✅ optionnel
  const [creating, setCreating] = useState(false);
  const canCreate = useMemo(
    () => name.trim().length >= 2 && !creating,
    [name, creating]
  );

  // Secrets (affichés une seule fois à la création / rotation)
  const [createdSecrets, setCreatedSecrets] = useState<BankCreated | null>(null);
  const [rotated, setRotated] = useState<RotateResp | null>(null);

  const token = useMemo(() => localStorage.getItem("admin_token") || "", []);

  async function fetchBanks(limit = 50) {
    setLoading(true);
    setErr(null);
    try {
      const res = await fetch(`${API_BASE}/admin/banks/?limit=${limit}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok)
        throw new Error(await safeText(res, "Impossible de charger les banques"));
      const data = (await res.json()) as Bank[];
      setBanks(data);
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchBanks();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function createBank() {
    if (!canCreate) return;
    setCreating(true);
    setErr(null);
    try {
      const payload: Record<string, any> = { name: name.trim() };
      const w = webhook.trim();
      if (w) payload.contact_webhook = w; // ✅ on n’envoie que si présent

      const res = await fetch(`${API_BASE}/admin/banks/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(await safeText(res, "Création impossible"));
      const data = (await res.json()) as BankCreated;
      setCreatedSecrets(data); // ⚠️ à copier et sauvegarder tout de suite
      setName("");
      setWebhook("");
      await fetchBanks();
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    } finally {
      setCreating(false);
    }
  }

  async function rotateHMAC(id: number) {
    setErr(null);
    setRotated(null);
    // ✅ on demande le key_id (le backend l’exige); défaut = k<timestamp>
    let keyId = prompt(
      "Entrer le nouveau key_id (ex: k2). Laisser vide pour générer automatiquement."
    );
    if (keyId === null) return; // annulé
    keyId = keyId.trim() || `k${Math.floor(Date.now() / 1000)}`;

    try {
      const res = await fetch(
        `${API_BASE}/admin/banks/${id}/rotate-hmac?key_id=${encodeURIComponent(
          keyId
        )}`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        }
      );
      if (!res.ok) throw new Error(await safeText(res, "Rotation impossible"));
      const data = (await res.json()) as RotateResp;
      setRotated(data);
      await fetchBanks();
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    }
  }

  async function deleteBank(id: number) {
    const sure = confirm(
      "Supprimer cette banque ?\nCette action est irréversible (les secrets et le client_id ne seront plus valides)."
    );
    if (!sure) return;

    setErr(null);
    try {
      const res = await fetch(`${API_BASE}/admin/banks/${id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok && res.status !== 204) {
        throw new Error(await safeText(res, "Suppression impossible"));
      }
      setBanks((prev) => prev.filter((b) => b.id !== id));
    } catch (e: any) {
      setErr(e?.message || "Erreur réseau");
    }
  }

  function copy(text: string) {
    navigator.clipboard.writeText(text).catch(() => {});
  }

  // --- styles sobres (cohérents avec le reste)
  const s: Record<string, React.CSSProperties> = {
    header: {
      display: "flex",
      justifyContent: "space-between",
      alignItems: "center",
      marginBottom: 16,
    },
    title: { fontSize: 20, fontWeight: 800, color: "#0B1220" },
    grid: {
      display: "grid",
      gap: 16,
      gridTemplateColumns: "minmax(320px, 460px) 1fr",
    },
    card: {
      borderRadius: 16,
      border: "1px solid #E5E7EB",
      background: "#fff",
      padding: 16,
      boxShadow: "0 6px 10px rgba(0,0,0,0.04)",
    },
    label: { fontSize: 13, fontWeight: 700, marginBottom: 8, color: "#374151" },
    input: {
      width: "100%",
      height: 40,
      borderRadius: 10,
      border: "1px solid #E5E7EB",
      padding: "0 12px",
      outline: "none",
      fontSize: 14,
      marginBottom: 10,
    },
    btnPrimary: {
      height: 40,
      borderRadius: 10,
      border: "none",
      background: "linear-gradient(180deg, #3B82F6 0%, #2563EB 100%)",
      color: "#fff",
      fontWeight: 700,
      padding: "0 14px",
      cursor: "pointer",
    },
    btnGhost: {
      height: 32,
      borderRadius: 10,
      border: "1px solid #E5E7EB",
      background: "#fff",
      padding: "0 10px",
      cursor: "pointer",
    },
    table: { width: "100%", borderCollapse: "separate", borderSpacing: 0 },
    th: {
      textAlign: "left",
      fontSize: 12,
      color: "#6B7280",
      padding: "10px 8px",
      borderBottom: "1px solid #E5E7EB",
    },
    td: {
      fontSize: 14,
      color: "#111827",
      padding: "10px 8px",
      borderBottom: "1px solid #F3F4F6",
    },
    badge: {
      display: "inline-block",
      padding: "2px 8px",
      borderRadius: 999,
      background: "rgba(59,130,246,0.12)",
      color: "#1E3A8A",
      fontSize: 12,
      fontWeight: 700,
    },
    warn: { color: "#B45309", fontSize: 13, marginTop: 8 },
    error: { color: "#DC2626", fontSize: 13, marginTop: 8 },
    secrets: {
      marginTop: 12,
      padding: 12,
      borderRadius: 12,
      background: "#F9FAFB",
      border: "1px dashed #E5E7EB",
      fontSize: 13,
      color: "#111827",
    },
    actions: { display: "flex", gap: 8 },
    empty: { fontSize: 14, color: "#6B7280", padding: "12px 8px" },
  };

  return (
    <div>
      <div style={s.header}>
        <div style={s.title}>Banks</div>
        <button style={s.btnGhost} onClick={() => fetchBanks()}>
          Rafraîchir
        </button>
      </div>

      {err && <div style={s.error}>⚠️ {err}</div>}

      <div style={s.grid}>
        {/* Colonne gauche : création */}
        <div style={s.card}>
          <div style={s.label}>Créer une banque</div>
          <input
            style={s.input}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Nom de la banque"
          />
          <input
            style={s.input}
            value={webhook}
            onChange={(e) => setWebhook(e.target.value)}
            placeholder="Webhook (optionnel, ex: https://bank.example.com/hook)"
          />
          <button
            style={{
              ...s.btnPrimary,
              opacity: canCreate ? 1 : 0.6,
              cursor: canCreate ? "pointer" : "not-allowed",
            }}
            onClick={createBank}
            disabled={!canCreate}
          >
            {creating ? "Création…" : "Créer"}
          </button>

          {/* Secrets affichés une seule fois à la création */}
          {createdSecrets && (
            <div style={s.secrets}>
              <div>
                <b>client_id</b>: <code>{createdSecrets.client_id}</code>{" "}
                <Copy onClick={() => copy(createdSecrets.client_id)} />
              </div>
              <div>
                <b>client_secret</b>: <code>{createdSecrets.client_secret}</code>{" "}
                <Copy onClick={() => copy(createdSecrets.client_secret)} />
              </div>
              <div>
                <b>hmac_key_id</b>:{" "}
                <code>{createdSecrets.hmac_key_id || "k1"}</code>
              </div>
              {createdSecrets.hmac_secret && (
                <div>
                  <b>hmac_secret</b>: <code>{createdSecrets.hmac_secret}</code>{" "}
                  <Copy onClick={() => copy(createdSecrets.hmac_secret!)} />
                </div>
              )}
              {createdSecrets.contact_webhook && (
                <div>
                  <b>webhook</b>: <code>{createdSecrets.contact_webhook}</code>
                </div>
              )}
              <div style={s.warn}>
                ⚠️ Sauvegarde-les maintenant. Ils ne seront plus visibles
                ensuite.
              </div>
            </div>
          )}

          {/* Secrets d’une rotation HMAC */}
          {rotated && (
            <div style={s.secrets}>
              <div>
                <b>client_id</b>: <code>{rotated.client_id}</code>
              </div>
              <div>
                <b>active_key.id</b>: <code>{rotated.active_key.id}</code>
              </div>
              <div>
                <b>active_key.secret</b>:{" "}
                <code>{rotated.active_key.secret}</code>{" "}
                <Copy onClick={() => copy(rotated.active_key.secret)} />
              </div>
              {rotated.prev_key && (
                <>
                  <div>
                    <b>prev_key.id</b>: <code>{rotated.prev_key.id}</code>
                  </div>
                  <div>
                    <b>prev_key.secret</b>: <code>{rotated.prev_key.secret}</code>
                  </div>
                </>
              )}
              <div style={s.warn}>
                ⚠️ Donne ce nouveau secret à la banque (fenêtre de chevauchement
                recommandée).
              </div>
            </div>
          )}
        </div>

        {/* Colonne droite : liste */}
        <div style={s.card}>
          <table style={s.table}>
            <thead>
              <tr>
                <th style={s.th}>Nom</th>
                <th style={s.th}>Client ID</th>
                <th style={s.th}>Webhook</th>
                <th style={s.th}>HMAC Key</th>
                <th style={s.th}>Statut</th>
                <th style={s.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {banks.length === 0 && (
                <tr>
                  <td style={s.empty} colSpan={6}>
                    {loading ? "Chargement…" : "Aucune banque enregistrée."}
                  </td>
                </tr>
              )}
              {banks.map((b) => (
                <tr key={b.id}>
                  <td style={s.td}>{b.name}</td>
                  <td style={s.td}>
                    <code>{b.client_id}</code>
                  </td>
                  <td style={s.td}>
                    {b.contact_webhook ? (
                      <a href={b.contact_webhook} target="_blank" rel="noreferrer">
                        {b.contact_webhook}
                      </a>
                    ) : (
                      <i>-</i>
                    )}
                  </td>
                  <td style={s.td}>
                    {b.hmac_key_id ? (
                      <span style={s.badge}>{b.hmac_key_id}</span>
                    ) : (
                      <i>-</i>
                    )}
                  </td>
                  <td style={s.td}>
                    {b.is_active ? (
                      <span style={s.badge}>ACTIVE</span>
                    ) : (
                      <i>inactive</i>
                    )}
                  </td>
                  <td style={s.td}>
                    <div style={s.actions}>
                      <button
                        style={s.btnGhost}
                        onClick={() => rotateHMAC(b.id)}
                      >
                        Rotate HMAC
                      </button>
                      <button
                        style={s.btnGhost}
                        onClick={() => deleteBank(b.id)}
                      >
                        Supprimer
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function Copy({ onClick }: { onClick: () => void }) {
  const btn: React.CSSProperties = {
    marginLeft: 8,
    height: 24,
    padding: "0 8px",
    borderRadius: 8,
    border: "1px solid #E5E7EB",
    background: "#fff",
    cursor: "pointer",
    fontSize: 12,
    fontWeight: 700,
  };
  return (
    <button style={btn} onClick={onClick} title="Copier dans le presse-papiers">
      Copier
    </button>
  );
}

async function safeText(res: Response, fallback: string) {
  try {
    const t = await res.text();
    return t || fallback;
  } catch {
    return fallback;
  }
}
