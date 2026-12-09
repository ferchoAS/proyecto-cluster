import socket
import subprocess
import pymysql
from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)

DB_CONFIG = {
    "host": "localhost",
    "user": "appuser",
    "password": "app123",
    "database": "cluster_db",
    "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor,
    "connect_timeout": 3,
}

NODE_THEMES = {
    "nodo1": {
        "accent": "#1e40af",
        "accent_hover": "#1e3a8a",
        "tint": "#eff6ff",
        "border": "#bfdbfe",
        "text": "#1e3a8a",
    },
    "nodo2": {
        "accent": "#166534",
        "accent_hover": "#14532d",
        "tint": "#f0fdf4",
        "border": "#bbf7d0",
        "text": "#14532d",
    },
}

DEFAULT_THEME = {
    "accent": "#334155",
    "accent_hover": "#1e293b",
    "tint": "#f1f5f9",
    "border": "#cbd5e1",
    "text": "#1e293b",
}


def get_node_ip():
    """Obtiene la IP del nodo en la red privada del cluster (192.168.56.x)."""
    try:
        ips = subprocess.check_output(["hostname", "-I"], text=True).strip().split()
        for ip in ips:
            if ip.startswith("192.168.56."):
                return ip
        for ip in ips:
            if not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


def get_db_connection():
    return pymysql.connect(**DB_CONFIG)


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{ hostname }} ({{ node_ip }}) | Consola de Cluster</title>
  <style>
    :root {
      --bg-page: #f6f7f9;
      --bg-surface: #ffffff;
      --bg-subtle: #f8fafc;
      --border: #dde2e8;
      --border-strong: #c5cdd6;
      --text-primary: #0f172a;
      --text-secondary: #475569;
      --text-muted: #64748b;
      --node-accent: {{ theme.accent }};
      --node-accent-hover: {{ theme.accent_hover }};
      --node-tint: {{ theme.tint }};
      --node-border: {{ theme.border }};
      --node-text: {{ theme.text }};
      --font-sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
    }

    *, *::before, *::after {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    body {
      font-family: var(--font-sans);
      background-color: var(--bg-page);
      color: var(--text-primary);
      font-size: 15px;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }

    .mono {
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
    }

    /* Franja superior por nodo */
    .node-stripe {
      height: 4px;
      background-color: var(--node-accent);
      width: 100%;
    }

    .topbar {
      background-color: var(--bg-surface);
      border-bottom: 1px solid var(--border);
    }

    .topbar-inner {
      max-width: 960px;
      margin: 0 auto;
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    .node-identity {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }

    .status-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 4px 10px;
      background-color: var(--node-tint);
      border: 1px solid var(--node-border);
      border-radius: 4px;
      color: var(--node-text);
      font-family: var(--font-mono);
      font-size: 0.9375rem;
      font-weight: 600;
    }

    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background-color: var(--node-accent);
      flex-shrink: 0;
    }

    .node-ip {
      font-family: var(--font-mono);
      font-size: 0.875rem;
      color: var(--text-secondary);
      background-color: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 4px 9px;
      font-variant-numeric: tabular-nums;
    }

    .topbar-links {
      display: flex;
      align-items: center;
      gap: 16px;
    }

    .ops-link {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 0.875rem;
      color: var(--text-secondary);
      text-decoration: none;
      padding: 6px 8px;
      border-radius: 4px;
      border: 1px solid transparent;
      transition: color 0.15s ease, border-color 0.15s ease, background-color 0.15s ease;
    }

    .ops-link:hover {
      color: var(--text-primary);
      background-color: var(--bg-subtle);
      border-color: var(--border);
    }

    .ops-link:focus-visible {
      outline: 2px solid var(--node-accent);
      outline-offset: 2px;
    }

    /* Contenido principal */
    .main {
      max-width: 960px;
      margin: 0 auto;
      padding: 24px 20px 40px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }

    .page-header {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px 16px;
    }

    .page-header h1 {
      font-size: 1.25rem;
      font-weight: 600;
      letter-spacing: -0.01em;
      color: var(--text-primary);
    }

    .page-subtitle {
      font-size: 0.875rem;
      color: var(--text-secondary);
    }

    /* Barra de metadatos tecnicos */
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      background-color: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 4px;
    }

    .meta-cell {
      padding: 12px 16px;
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 2px;
    }

    .meta-cell:last-child {
      border-right: none;
    }

    .meta-label {
      font-size: 0.75rem;
      color: var(--text-muted);
    }

    .meta-value {
      font-size: 0.9375rem;
      font-weight: 600;
      color: var(--text-primary);
    }

    .meta-value-accent {
      color: var(--node-text);
    }

    /* Alerta de error */
    .alert-error {
      background-color: #fef2f2;
      border: 1px solid #fecaca;
      border-left: 3px solid #dc2626;
      border-radius: 4px;
      padding: 12px 16px;
      color: #991b1b;
      font-size: 0.875rem;
    }

    .alert-error strong {
      font-weight: 600;
    }

    /* Paneles */
    .panel {
      background-color: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 4px;
    }

    .panel-header {
      padding: 12px 16px;
      border-bottom: 1px solid var(--border);
      background-color: var(--bg-subtle);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    .panel-title {
      font-size: 0.9375rem;
      font-weight: 600;
      color: var(--text-primary);
    }

    .panel-meta {
      font-size: 0.8125rem;
      color: var(--text-secondary);
    }

    .panel-body {
      padding: 16px;
    }

    /* Formulario */
    .field-label {
      display: block;
      font-size: 0.875rem;
      font-weight: 500;
      color: var(--text-secondary);
      margin-bottom: 8px;
    }

    .form-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }

    .text-input {
      flex: 1 1 260px;
      min-height: 44px;
      padding: 9px 12px;
      font-family: var(--font-sans);
      font-size: 0.9375rem;
      color: var(--text-primary);
      background-color: var(--bg-surface);
      border: 1px solid var(--border-strong);
      border-radius: 4px;
      transition: border-color 0.15s ease;
    }

    .text-input::placeholder {
      color: var(--text-muted);
    }

    .text-input:hover {
      border-color: #94a3b8;
    }

    .text-input:focus-visible {
      outline: 2px solid var(--node-accent);
      outline-offset: 1px;
      border-color: var(--node-accent);
    }

    .btn-primary {
      min-height: 44px;
      padding: 9px 18px;
      font-family: var(--font-sans);
      font-size: 0.9375rem;
      font-weight: 600;
      color: #ffffff;
      background-color: var(--node-accent);
      border: 1px solid var(--node-accent);
      border-radius: 4px;
      cursor: pointer;
      white-space: nowrap;
      transition: background-color 0.15s ease, border-color 0.15s ease;
    }

    .btn-primary:hover {
      background-color: var(--node-accent-hover);
      border-color: var(--node-accent-hover);
    }

    .btn-primary:focus-visible {
      outline: 2px solid var(--node-accent);
      outline-offset: 2px;
    }

    /* Tabla de registros */
    .table-wrap {
      width: 100%;
      overflow-x: auto;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.875rem;
    }

    th, td {
      text-align: left;
      padding: 10px 16px;
      border-bottom: 1px solid var(--border);
      vertical-align: middle;
    }

    th {
      background-color: var(--bg-subtle);
      color: var(--text-secondary);
      font-weight: 600;
      font-size: 0.8125rem;
      white-space: nowrap;
    }

    tbody tr:hover {
      background-color: #f8fafc;
    }

    tbody tr:last-child td {
      border-bottom: none;
    }

    .col-id {
      width: 72px;
      color: var(--text-secondary);
    }

    .col-msg {
      color: var(--text-primary);
      word-break: break-word;
    }

    .col-node {
      width: 120px;
      white-space: nowrap;
    }

    .col-date {
      width: 185px;
      white-space: nowrap;
      color: var(--text-secondary);
      font-size: 0.8125rem;
    }

    .node-tag {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 2px 8px;
      border-radius: 4px;
      font-family: var(--font-mono);
      font-size: 0.8125rem;
      font-weight: 600;
      border: 1px solid transparent;
    }

    .node-tag-dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      flex-shrink: 0;
    }

    .node-tag-nodo1 {
      background-color: #eff6ff;
      border-color: #bfdbfe;
      color: #1e3a8a;
    }
    .node-tag-nodo1 .node-tag-dot { background-color: #1e40af; }

    .node-tag-nodo2 {
      background-color: #f0fdf4;
      border-color: #bbf7d0;
      color: #14532d;
    }
    .node-tag-nodo2 .node-tag-dot { background-color: #166534; }

    .node-tag-other {
      background-color: #f1f5f9;
      border-color: #cbd5e1;
      color: #334155;
    }
    .node-tag-other .node-tag-dot { background-color: #475569; }

    .empty-state {
      padding: 28px 16px;
      text-align: center;
      color: var(--text-secondary);
      font-size: 0.875rem;
    }

    @media (max-width: 720px) {
      .meta-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
      .meta-cell:nth-child(2) {
        border-right: none;
      }
      .meta-cell:nth-child(1),
      .meta-cell:nth-child(2) {
        border-bottom: 1px solid var(--border);
      }
    }

    @media (max-width: 480px) {
      .topbar-inner, .main {
        padding-left: 14px;
        padding-right: 14px;
      }
      .btn-primary {
        width: 100%;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after {
        transition-duration: 0.01ms !important;
        animation-duration: 0.01ms !important;
      }
    }
  </style>
</head>
<body>
  <div class="node-stripe" aria-hidden="true"></div>

  <header class="topbar">
    <div class="topbar-inner">
      <div class="node-identity">
        <span class="status-badge">
          <span class="status-dot" aria-hidden="true"></span>
          {{ hostname }}
        </span>
        <span class="node-ip">{{ node_ip }}</span>
      </div>
      <nav class="topbar-links" aria-label="Enlaces de operación">
        <a class="ops-link" href="http://192.168.56.10:8404/stats" target="_blank" rel="noopener noreferrer">
          <span>HAProxy Stats</span>
          <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M6.5 3.5H3.5V12.5H12.5V9.5"></path>
            <path d="M9.5 2.5H13.5V6.5"></path>
            <path d="M7.5 8.5L13.5 2.5"></path>
          </svg>
        </a>
      </nav>
    </div>
  </header>

  <main class="main">
    <div class="page-header">
      <h1>Consola de replicación del cluster</h1>
      <p class="page-subtitle">MariaDB maestro-maestro servido por Nginx, Gunicorn y Flask</p>
    </div>

    <section class="meta-grid" aria-label="Estado del nodo actual">
      <div class="meta-cell">
        <span class="meta-label">Nodo activo</span>
        <span class="meta-value mono meta-value-accent">{{ hostname }}</span>
      </div>
      <div class="meta-cell">
        <span class="meta-label">Dirección IP</span>
        <span class="meta-value mono">{{ node_ip }}</span>
      </div>
      <div class="meta-cell">
        <span class="meta-label">Tabla</span>
        <span class="meta-value mono">cluster_db.registros</span>
      </div>
      <div class="meta-cell">
        <span class="meta-label">Registros totales</span>
        <span class="meta-value mono">{{ registros|length }}</span>
      </div>
    </section>

    {% if error %}
    <div class="alert-error" role="alert">
      <strong>Error de base de datos:</strong> {{ error }}
    </div>
    {% endif %}

    <section class="panel" aria-labelledby="insert-heading">
      <div class="panel-header">
        <h2 id="insert-heading" class="panel-title">Registrar evento de prueba</h2>
        <span class="panel-meta">Origen: <span class="mono">{{ hostname }}</span></span>
      </div>
      <div class="panel-body">
        <form method="POST" action="/">
          <label class="field-label" for="mensaje">Mensaje a replicar en <span class="mono">cluster_db</span></label>
          <div class="form-row">
            <input
              id="mensaje"
              class="text-input"
              type="text"
              name="mensaje"
              placeholder="Ej. Prueba de escritura desde {{ hostname }}"
              maxlength="255"
              required
              autocomplete="off"
            >
            <button class="btn-primary" type="submit">Guardar registro</button>
          </div>
        </form>
      </div>
    </section>

    <section class="panel" aria-labelledby="records-heading">
      <div class="panel-header">
        <h2 id="records-heading" class="panel-title">Registros replicados</h2>
        <span class="panel-meta mono">{{ registros|length }} filas</span>
      </div>
      {% if registros %}
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col" class="col-id">ID</th>
              <th scope="col" class="col-msg">Mensaje</th>
              <th scope="col" class="col-node">Nodo origen</th>
              <th scope="col" class="col-date">Fecha</th>
            </tr>
          </thead>
          <tbody>
            {% for r in registros %}
            <tr>
              <td class="col-id mono">{{ r.id }}</td>
              <td class="col-msg">{{ r.mensaje }}</td>
              <td class="col-node">
                {% if r.nodo_origen == 'nodo1' %}
                  <span class="node-tag node-tag-nodo1"><span class="node-tag-dot" aria-hidden="true"></span>{{ r.nodo_origen }}</span>
                {% elif r.nodo_origen == 'nodo2' %}
                  <span class="node-tag node-tag-nodo2"><span class="node-tag-dot" aria-hidden="true"></span>{{ r.nodo_origen }}</span>
                {% else %}
                  <span class="node-tag node-tag-other"><span class="node-tag-dot" aria-hidden="true"></span>{{ r.nodo_origen }}</span>
                {% endif %}
              </td>
              <td class="col-date mono">{{ r.fecha }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
      {% else %}
      <p class="empty-state">No hay registros en <span class="mono">cluster_db.registros</span>. Inserta un mensaje arriba para comprobar la replicación entre nodos.</p>
      {% endif %}
    </section>
  </main>
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def index():
    hostname = socket.gethostname()
    node_ip = get_node_ip()
    theme = NODE_THEMES.get(hostname, DEFAULT_THEME)
    error = None
    registros = []

    if request.method == "POST":
        mensaje = request.form.get("mensaje", "").strip()
        if mensaje:
            try:
                conn = get_db_connection()
                try:
                    with conn.cursor() as cursor:
                        cursor.execute(
                            "INSERT INTO registros (mensaje, nodo_origen) VALUES (%s, %s)",
                            (mensaje, hostname),
                        )
                    conn.commit()
                finally:
                    conn.close()
                return redirect(url_for("index"))
            except Exception as exc:
                error = str(exc)

    try:
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT id, mensaje, nodo_origen, fecha "
                    "FROM registros ORDER BY fecha DESC, id DESC"
                )
                registros = cursor.fetchall()
        finally:
            conn.close()
    except Exception as exc:
        error = str(exc)

    return render_template_string(
        HTML_TEMPLATE,
        hostname=hostname,
        node_ip=node_ip,
        theme=theme,
        registros=registros,
        error=error,
    )


@app.route("/health", methods=["GET"])
def health():
    hostname = socket.gethostname()
    try:
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        finally:
            conn.close()
        return f"OK - {hostname}\n", 200, {"Content-Type": "text/plain; charset=utf-8"}
    except Exception as exc:
        return (
            f"ERROR - {hostname}: {exc}\n",
            500,
            {"Content-Type": "text/plain; charset=utf-8"},
        )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
