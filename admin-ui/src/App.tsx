// src/App.tsx
import { useEffect, useMemo, useState } from "react";
import Overview from "./pages/Overview";
import Transactions from "./pages/Transactions";
import Banks from "./pages/Banks";
import Microfinances from "./pages/Microfinances";
import Health from "./pages/Health";



type LoginResp = {
  access_token: string;
  token_type: "bearer" | string;
  expires_in: number;
};

const API_BASE =
  (import.meta as any).env?.VITE_API_BASE || "http://127.0.0.1:8000";

// ✅ on ajoute "banks" et on garde tout le reste tel quel
type View = "login" | "overview" | "transactions" | "banks" | "microfinances" | "health";


export default function App() {
  // ---- état principal
  const [view, setView] = useState<View>("login");

  // ---- on garde le token en state pour (re)monter Overview proprement
  const [token, setToken] = useState<string | null>(null);

  // ---- état du formulaire de login (inchangé)
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState(false);

  // si un token existe déjà (page rechargée), on va direct sur Overview
  useEffect(() => {
    const tok = localStorage.getItem("admin_token");
    if (tok) {
      setToken(tok);
      setView("overview");
    }
  }, []);

  const canSubmit = useMemo(
    () => password.trim().length > 0 && !submitting,
    [password, submitting]
  );

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    setError(null);
    try {
      const body = new URLSearchParams({ password }).toString();
      const res = await fetch(`${API_BASE}/auth/admin-login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body,
      });

      if (!res.ok) {
        const text = await res.text().catch(() => "");
        setError(
          text || "Échec d’authentification. Vérifie le mot de passe admin."
        );
        setOk(false);
      } else {
        const data = (await res.json()) as LoginResp;
        localStorage.setItem("admin_token", data.access_token);
        setToken(data.access_token);           // ✅ met à jour le state token
        setOk(true);
        setView("overview");                   // ✅ bascule sur l’Overview
      }
    } catch (err: any) {
      setError(err?.message || "Erreur réseau");
      setOk(false);
    } finally {
      setSubmitting(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem("admin_token");
    setToken(null);                            // ✅ réinitialise le token
    setPassword("");
    setOk(false);
    setError(null);
    setView("login");
  }

  // --- Styles inline (login + layout app)
  const styles: Record<string, React.CSSProperties> = {
    // LOGIN
    page: {
      minHeight: "100vh",
      display: "grid",
      placeItems: "center",
      background:
        "radial-gradient(1200px 600px at 20% -10%, #eef2ff 0%, transparent 45%), radial-gradient(1200px 600px at 120% 110%, #ecfeff 0%, transparent 45%), linear-gradient(180deg, #f9fafb 0%, #f3f4f6 100%)",
    },
    card: {
      width: "100%",
      maxWidth: 480,
      borderRadius: 16,
      border: "1px solid #E5E7EB",
      background: "#fff",
      boxShadow:
        "0 10px 15px -3px rgba(0,0,0,0.1), 0 4px 6px -2px rgba(0,0,0,0.05)",
      padding: 24,
    },
    title: { fontSize: 20, fontWeight: 700, color: "#111827", marginBottom: 4 },
    subtitle: { fontSize: 14, color: "#6B7280", marginBottom: 16 },
    label: {
      fontSize: 14,
      color: "#374151",
      fontWeight: 600,
      marginBottom: 8,
      display: "block",
    },
    inputWrap: { position: "relative", marginBottom: 16 },
    input: {
      width: "100%",
      height: 44,
      borderRadius: 10,
      border: "1px solid #E5E7EB",
      padding: "0 14px",
      outline: "none",
      fontSize: 14,
      color: "#111827",
      background: "#fff",
    } as React.CSSProperties,
    btn: {
      width: "100%",
      height: 44,
      borderRadius: 10,
      border: "none",
      background: "linear-gradient(180deg, #3B82F6 0%, #2563EB 100%)",
      color: "#fff",
      fontWeight: 700,
      fontSize: 14,
      cursor: "pointer",
      boxShadow: "inset 0 -2px 0 rgba(255,255,255,0.15)",
    } as React.CSSProperties,
    btnDisabled: { opacity: 0.6, cursor: "not-allowed" },
    error: { color: "#DC2626", fontSize: 13, marginTop: 8 },
    ok: { marginTop: 12, fontSize: 14, color: "#16A34A", fontWeight: 600 },
    footer: { marginTop: 12, fontSize: 12, color: "#9CA3AF", textAlign: "right" },

    // LAYOUT APP
    shell: {
      minHeight: "100vh",
      display: "grid",
      gridTemplateColumns: "240px 1fr",
      background: "#F3F4F6",
    },
    sidebar: {
      background: "linear-gradient(180deg, #0B1220, #0F172A)",
      color: "#CBD5E1",
      padding: "18px 12px",
      display: "flex",
      flexDirection: "column",
      gap: 12,
    },
    brand: { color: "#E2E8F0", fontWeight: 800, fontSize: 16, margin: "6px 8px 14px" },
    navBtn: {
      width: "100%",
      textAlign: "left",
      padding: "10px 12px",
      borderRadius: 10,
      border: "1px solid transparent",
      background: "transparent",
      color: "#CBD5E1",
      cursor: "pointer",
      fontWeight: 600,
    },
    navBtnActive: {
      background: "rgba(59,130,246,0.15)",
      color: "#FFFFFF",
      border: "1px solid rgba(59,130,246,0.35)",
    },
    content: { padding: 18 },
    topbar: { display: "flex", justifyContent: "flex-end", marginBottom: 10 },
    logoutBtn: {
      height: 36,
      padding: "0 12px",
      borderRadius: 10,
      border: "1px solid #E5E7EB",
      background: "#fff",
      fontWeight: 700,
      cursor: "pointer",
      boxShadow:
        "0 4px 6px -2px rgba(0,0,0,0.05), 0 10px 15px -3px rgba(0,0,0,0.08)",
    },
  };

  // ---- Rendu : soit Login, soit Shell (Overview/Transactions/Banks)
  if (view !== "login") {
    return (
      <div style={styles.shell}>
        <aside style={styles.sidebar}>
          <div style={styles.brand}>Middleware Admin</div>

          <button
            style={{
              ...styles.navBtn,
              ...(view === "overview" ? styles.navBtnActive : {}),
            }}
            onClick={() => setView("overview")}
          >
            🏠 Overview
          </button>

          <button
            style={{
              ...styles.navBtn,
              ...(view === "transactions" ? styles.navBtnActive : {}),
            }}
            onClick={() => setView("transactions")}
          >
            📑 Transactions
          </button>

          <button
            style={{
              ...styles.navBtn,
              ...(view === "banks" ? styles.navBtnActive : {}),
            }}
            onClick={() => setView("banks")}
          >
            🏦 Banks
          </button>

          <button
            style={{
              ...styles.navBtn,
              ...(view === "microfinances" ? styles.navBtnActive : {}),
            }}
            onClick={() => setView("microfinances")}
          >
            🏦 Microfinances
          </button>

          <button
            style={{
              ...styles.navBtn,
              ...(view === "health" ? styles.navBtnActive : {}),
            }}
              onClick={() => setView("health")}
          >
            🩺 Health
          </button>







        </aside>

        <main style={styles.content}>
          <div style={styles.topbar}>
            <button style={styles.logoutBtn} onClick={handleLogout}>
              Déconnexion
            </button>
          </div>

          {/* 🔑 clé = token => remount d’Overview quand le token change */}
          {view === "overview" && <Overview key={token ?? "no-token"} />}
          {view === "transactions" && <Transactions />}
          {view === "banks" && <Banks />}
          {view === "microfinances" && <Microfinances />}
          {view === "health" && <Health />}
        </main>
      </div>
    );
  }

  // ---- Écran de connexion (inchangé)
  return (
    <div style={styles.page}>
      <form style={styles.card} onSubmit={handleSubmit}>
        <div style={styles.title}>Admin Access</div>
        <div style={styles.subtitle}>Enter admin secret to get a token</div>

        <label style={styles.label} htmlFor="pwd">
          Admin secret
        </label>
        <div style={styles.inputWrap}>
          <input
            id="pwd"
            type="password"
            placeholder="********"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            style={styles.input}
            autoFocus
          />
        </div>

        <button
          type="submit"
          style={{ ...styles.btn, ...(canSubmit ? {} : styles.btnDisabled) }}
          disabled={!canSubmit}
        >
          {submitting ? "Processing…" : "Get admin token"}
        </button>

        {error && <div style={styles.error}>{error}</div>}
        {ok && (
          <div style={styles.ok}>
            ✅ Token reçu et sauvegardé. Redirection vers le tableau de bord…
          </div>
        )}

        <div style={styles.footer}>
          API: <code>{API_BASE}</code>
        </div>
      </form>
    </div>
  );
}
