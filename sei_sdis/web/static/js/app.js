/* SEI-SDIS Shared Frontend Utilities */
window.SEI = {
  async api(url, options = {}) {
    const opts = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      credentials: "same-origin",
      ...options,
    };
    const res = await fetch(url, opts);
    const contentType = res.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await res.json() : await res.text();
    if (!res.ok) {
      const msg = (payload && payload.error) ? payload.error : `Request failed (${res.status})`;
      throw new Error(msg);
    }
    return payload;
  },

  formatBytes(bytes) {
    if (!bytes) return "0 B";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let i = 0;
    let val = Number(bytes);
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return `${val.toFixed(i === 0 ? 0 : 2)} ${units[i]}`;
  },

  escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  verificationBadge(status) {
    const s = String(status || "Unknown");
    const cls = s === "Verified"
      ? "badge-verified"
      : s === "AI Suggested"
      ? "badge-ai-suggested"
      : s === "Needs Verification"
      ? "badge-needs-verification"
      : s === "Extraction Failed"
      ? "badge-failed"
      : "badge-unknown";
    return `<span class="badge ${cls}">${SEI.escapeHtml(s)}</span>`;
  },

  toast(message, kind = "info") {
    const area = document.getElementById("sei-alert-area");
    if (!area) return;
    const alert = document.createElement("div");
    alert.className = `alert alert-${kind} alert-dismissible fade show py-2 px-3 small`;
    alert.innerHTML = `${SEI.escapeHtml(message)}<button type="button" class="btn-close btn-sm" data-bs-dismiss="alert"></button>`;
    area.prepend(alert);
    setTimeout(() => alert.remove(), 6000);
  }
};
