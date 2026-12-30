"""Backend presentation: API docs metadata, styled Swagger/ReDoc pages,
the root landing page, and the startup banner.

Visual identity matches the dark premium frontend: deep blue-charcoal
layers, electric blue primary, violet/maroon Aurora accents, Inter sans +
IBM Plex Mono for data. Fonts load from Google Fonts with system
fallbacks, so the pages still look right offline.
"""
import os

SERVICE_NAME = "Aurora Portal"
SERVICE_TAGLINE = "Smart Integrated Digital University System"
VERSION = "2.0.0"


def _frontend_url() -> str:
    if os.environ.get("FRONTEND_URL"):
        return os.environ["FRONTEND_URL"].rstrip("/")
    for entry in os.environ.get("CORS_ORIGIN", "").split(","):
        entry = entry.strip().rstrip("/")
        if entry and "*" not in entry:
            return entry
    return "http://localhost:5173"


FRONTEND_URL = _frontend_url()

API_DESCRIPTION = """
**Aurora Portal** is the Smart Integrated Digital University System for Aurora University, with the Aurora Assistant built in.

Students, faculty and administrators chat with the assistant to check
attendance and exam eligibility, view fees, apply for leave, raise support
tickets, check salaries, and ask college-policy questions that are answered
from official college documents, with the source shown.

Access is based on role (student / faculty / admin): everyone sees only
the information they are allowed to see. Portal accounts are listed in the
project README.
"""

OPENAPI_TAGS = [
    {"name": "System",
     "description": "Service status and health checks."},
    {"name": "Auth",
     "description": "Registration, login and the signed-in user's profile."},
    {"name": "Chat / Agent",
     "description": "Chat with Aurora: attendance, fees, leave, tickets, "
                    "salaries and policy answers with sources shown."},
    {"name": "Student",
     "description": "A student's own ERP record: attendance, fees, leave "
                    "applications and support tickets."},
    {"name": "Faculty",
     "description": "Faculty views: advisee class summary and own salary."},
    {"name": "Admin",
     "description": "Administration: overview, fee collection, salary "
                    "payroll, assistant activity and quality checks."},
    {"name": "Portal",
     "description": "University portal modules: dashboard, timetable, "
                    "courses, results, library, transport, notices, "
                    "fee payment, leave and tickets."},
    {"name": "Knowledge Base",
     "description": "Official college documents Aurora searches before "
                    "answering policy questions. Admins can add documents; "
                    "they are available immediately."},
]

_FONTS = ("https://fonts.googleapis.com/css2?"
          "family=Inter:wght@400;500;600;700;800&"
          "family=IBM+Plex+Mono:wght@400;600&display=swap")

# Shared identity tokens, mirroring frontend/src/styles.css.
_CSS_VARS = """
:root{
  --ink:#edf2fc; --ink-soft:#c2cde3; --dim:#96a5c0;
  --paper:#0a0f1c; --paper-2:#172238; --card:#121a2c;
  --line:#22304d; --line-soft:#1a2742;
  --sidebar:#0e1c3d; --sidebar-2:#123a86; --sidebar-text:#eaf1ff;
  --accent:#6ea2ff; --accent-dark:#93b9ff; --green:#4adba3;
  --serif:"Inter","Segoe UI",system-ui,-apple-system,sans-serif;
  --sans:"Inter","Segoe UI",system-ui,-apple-system,sans-serif;
  --mono:"IBM Plex Mono","Cascadia Mono",Consolas,monospace;
}
"""


def mode_label() -> str:
    """Human-readable running mode, for the landing page and banner."""
    if os.environ.get("LLM_API_KEY"):
        return "Assistant ready"
    return "Assistant ready"


def mode_key() -> str:
    return "llm" if os.environ.get("LLM_API_KEY") else "offline-demo"


def startup_banner(kb_documents: int) -> str:
    """Clean branded startup lines for the terminal (no emoji)."""
    rule = "-" * 62
    return "\n".join([
        rule,
        f"  {SERVICE_NAME} — {SERVICE_TAGLINE}  (v{VERSION})",
        rule,
        f"  Mode       : {mode_label()}",
        f"  Knowledge  : {kb_documents} official documents ready",
        f"  Address    : http://localhost:{os.environ.get('PORT', '8000')}",
        "  Guide      : /docs",
        f"  Frontend   : {FRONTEND_URL}",
        rule,
    ])


def landing_html(kb_documents: int) -> str:
    """Small styled landing page for GET / (same identity as frontend)."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SERVICE_NAME} — {SERVICE_TAGLINE}</title>
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="{_FONTS}" rel="stylesheet">
<style>
{_CSS_VARS}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:var(--sans);color:var(--ink);background:var(--paper);
  min-height:100vh;display:flex;flex-direction:column}}
header{{background:linear-gradient(120deg,#0d2150,#1c2c6e);border-bottom:1px solid rgba(110,162,255,.28);color:var(--sidebar-text);
  padding:20px 40px;display:flex;align-items:center;gap:20px;flex-wrap:wrap}}
.logo-plate{{background:#ffffff;border:1px solid rgba(255,255,255,.85);
  border-radius:14px;padding:10px 14px;display:grid;place-items:center}}
.logo-plate img{{width:132px;height:auto;display:block}}
.header-text{{display:flex;flex-direction:column;gap:4px}}
.brand{{font-family:var(--serif);font-size:28px;font-weight:600;letter-spacing:.01em}}
.brand-sub{{font-family:var(--mono);font-size:11px;letter-spacing:.18em;
  text-transform:uppercase;color:#a9c6ff}}
main{{flex:1;width:min(880px,92vw);margin:0 auto;padding:56px 0 40px}}
.kicker{{font-family:var(--mono);font-size:11px;font-weight:600;
  letter-spacing:.16em;text-transform:uppercase;color:var(--accent)}}
h1{{font-family:var(--serif);font-size:44px;font-weight:600;line-height:1.12;
  margin:14px 0 16px}}
.lede{{font-size:16.5px;line-height:1.65;color:var(--ink-soft);max-width:640px}}
.status{{display:flex;gap:0;margin:36px 0;border:1px solid var(--line);
  background:var(--card)}}
.stat{{flex:1;padding:18px 22px;border-right:1px solid var(--line-soft)}}
.stat:last-child{{border-right:none}}
.stat .label{{font-family:var(--mono);font-size:10.5px;letter-spacing:.16em;
  text-transform:uppercase;color:var(--dim)}}
.stat .value{{font-family:var(--mono);font-size:15px;font-weight:600;margin-top:6px}}
.dot{{display:inline-block;width:8px;height:8px;border-radius:50%;
  background:var(--green);margin-right:8px}}
.links{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}}
a.card{{display:block;text-decoration:none;color:var(--ink);background:var(--card);
  border:1px solid var(--line);padding:20px 22px;transition:border-color .15s}}
a.card:hover{{border-color:var(--accent);background:var(--paper-2)}}
a.card .path{{font-family:var(--mono);font-size:12px;color:var(--accent);
  font-weight:600}}
a.card h2{{font-family:var(--serif);font-size:20px;font-weight:600;margin:8px 0 6px}}
a.card p{{font-size:13.5px;line-height:1.55;color:var(--ink-soft)}}
footer{{border-top:1px solid var(--line);padding:18px 40px;
  font-family:var(--mono);font-size:11.5px;color:var(--dim);
  display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}}
</style>
</head>
<body>
<header>
  <span class="logo-plate"><img src="/assets/aurora-logo.png"
    alt="Aurora University — Temple of Learning"></span>
  <span class="header-text">
    <span class="brand">{SERVICE_NAME}</span>
    <span class="brand-sub">{SERVICE_TAGLINE}</span>
  </span>
</header>
<main>
  <p class="kicker">Aurora University Portal</p>
  <h1>The university portal,<br>with Aurora Assistant built in.</h1>
  <p class="lede">Attendance, fees, timetable, courses, results, library,
  transport, notices, leave and tickets — plus the Aurora Assistant
  answering from official documents and your university record, with
  access based on your role.</p>

  <div class="status">
    <div class="stat"><div class="label">Status</div>
      <div class="value"><span class="dot"></span>Running</div></div>
    <div class="stat"><div class="label">Mode</div>
      <div class="value">Assistant ready</div></div>
    <div class="stat"><div class="label">Official documents</div>
      <div class="value">{kb_documents} documents</div></div>
    <div class="stat"><div class="label">Version</div>
      <div class="value">{VERSION}</div></div>
  </div>

  <div class="links">
    <a class="card" href="{FRONTEND_URL}">
      <span class="path">{FRONTEND_URL}</span>
      <h2>Open the portal</h2>
      <p>Student, faculty and admin portals.</p></a>
    <a class="card" href="/docs">
      <span class="path">/docs</span>
      <h2>Service guide</h2>
      <p>How the service works, grouped by portal.</p></a>
    <a class="card" href="/api/health">
      <span class="path">/api/health</span>
      <h2>Status check</h2>
      <p>Current status and number of official documents.</p></a>
  </div>
</main>
<footer>
  <span>{SERVICE_NAME} v{VERSION}</span>
  <span>Secure access · Aurora University</span>
</footer>
</body>
</html>"""


# Swagger UI overrides: dark premium background, deep-blue topbar,
# Inter headings/body, IBM Plex Mono for paths/code.
SWAGGER_CSS = _CSS_VARS + """
body{background:var(--paper);font-family:var(--sans)}
.swagger-ui{font-family:var(--sans);color:var(--ink)}
.swagger-ui .topbar{background:var(--sidebar);padding:14px 0}
.swagger-ui .topbar .download-url-wrapper{display:none}
.swagger-ui .topbar a{font-family:var(--serif);font-size:20px;font-weight:600;
  color:var(--sidebar-text);letter-spacing:.01em}
.swagger-ui .info{margin:36px 0 24px}
.swagger-ui .info .title{font-family:var(--serif);font-weight:600;
  font-size:38px;color:var(--ink)}
.swagger-ui .info .title small{background:var(--accent);border-radius:2px}
.swagger-ui .info .title small pre{font-family:var(--mono)}
.swagger-ui .info p,.swagger-ui .info li{font-family:var(--sans);
  font-size:14.5px;line-height:1.65;color:var(--ink-soft)}
.swagger-ui .info h3{font-family:var(--serif);font-weight:600;color:var(--ink)}
.swagger-ui .info a{color:var(--accent)}
.swagger-ui .scheme-container{background:var(--card);
  border:1px solid var(--line);box-shadow:none;padding:16px 20px}
.swagger-ui .btn{font-family:var(--sans);border-radius:2px;box-shadow:none}
.swagger-ui .btn.authorize{color:var(--green);border-color:var(--green)}
.swagger-ui .btn.authorize svg{fill:var(--green)}
.swagger-ui .btn.execute{background:var(--accent);border-color:var(--accent)}
.swagger-ui .btn.execute:hover{background:var(--accent-dark)}
.swagger-ui .opblock-tag{font-family:var(--serif);font-weight:600;
  font-size:22px;color:var(--ink);border-bottom:1px solid var(--line)}
.swagger-ui .opblock-tag small{font-family:var(--sans);font-size:13px;
  color:var(--dim)}
.swagger-ui .opblock{border:1px solid var(--line);border-radius:2px;
  background:var(--card);box-shadow:none;margin:0 0 10px}
.swagger-ui .opblock .opblock-summary{border-bottom:none}
.swagger-ui .opblock .opblock-summary-method{font-family:var(--mono);
  border-radius:2px;min-width:78px}
.swagger-ui .opblock.opblock-get .opblock-summary-method{background:var(--green)}
.swagger-ui .opblock.opblock-post .opblock-summary-method{background:var(--accent)}
.swagger-ui .opblock .opblock-summary-path{font-family:var(--mono);
  font-size:13.5px;color:var(--ink)}
.swagger-ui .opblock .opblock-summary-description{font-family:var(--sans);
  color:var(--ink-soft)}
.swagger-ui .opblock-body,.swagger-ui .opblock-section-header{
  background:var(--paper-2)}
.swagger-ui .opblock-section-header h4{font-family:var(--mono);
  font-size:11px;letter-spacing:.14em;text-transform:uppercase}
.swagger-ui table thead tr th{font-family:var(--mono);font-size:11px;
  letter-spacing:.1em;text-transform:uppercase;color:var(--dim)}
.swagger-ui .parameter__name{font-family:var(--mono);color:var(--ink)}
.swagger-ui .parameter__type{font-family:var(--mono);color:var(--accent)}
.swagger-ui input[type=text],.swagger-ui textarea,.swagger-ui select{
  font-family:var(--mono);border:1px solid var(--line);border-radius:2px;
  background:var(--card)}
.swagger-ui .responses-inner h4,.swagger-ui .responses-inner h5{
  font-family:var(--mono);font-size:11px;letter-spacing:.14em;
  text-transform:uppercase}
.swagger-ui .highlight-code,.swagger-ui .microlight{
  font-family:var(--mono)!important;background:var(--sidebar)!important;
  border-radius:2px}
.swagger-ui .model-box{background:var(--paper-2);border-radius:2px}
.swagger-ui section.models{border:1px solid var(--line);border-radius:2px;
  background:var(--card)}
.swagger-ui section.models h4{font-family:var(--serif);font-weight:600}
.swagger-ui .model{font-family:var(--mono)}
.swagger-ui .markdown code,.swagger-ui .renderedMarkdown code{
  font-family:var(--mono);color:var(--accent-dark);background:var(--paper-2)}
.swagger-ui .opblock .opblock-summary-operation-id,
.swagger-ui .opblock .opblock-summary-path__deprecated{color:var(--dim)}
.swagger-ui .tab li{color:var(--ink-soft)}
.swagger-ui .parameter__in,.swagger-ui .parameter__deprecated,
.swagger-ui .response-col_status,.swagger-ui .response-col_links,
.swagger-ui table tbody tr td{color:var(--ink-soft)}
.swagger-ui .model-title,.swagger-ui .model .property.primitive,
.swagger-ui section.models h4 span{color:var(--ink)}
.swagger-ui .model .prop-type{color:var(--accent)}
.swagger-ui input[type=text],.swagger-ui textarea,.swagger-ui select{
  color:var(--ink)}
.swagger-ui .btn{color:var(--ink);border-color:var(--line)}
.swagger-ui .btn.execute{color:#fff;background:#2f6df0;border-color:#2f6df0}
.swagger-ui .btn.execute:hover{background:#3572ee}
.swagger-ui .opblock.opblock-get .opblock-summary-method{
  background:#0f7a4d;color:#fff}
.swagger-ui .opblock.opblock-post .opblock-summary-method{
  background:#2f6df0;color:#fff}
.swagger-ui .dialog-ux .modal-ux{background:var(--card);
  border:1px solid var(--line);color:var(--ink)}
.swagger-ui .dialog-ux .modal-ux-header h3{color:var(--ink)}
.swagger-ui .auth-container label{color:var(--ink-soft)}
"""


def swagger_html(openapi_url: str = "/openapi.json") -> str:
    """Custom Swagger UI page (CDN assets, same as FastAPI's default)."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SERVICE_NAME} — API Documentation</title>
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="{_FONTS}" rel="stylesheet">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
<style>{SWAGGER_CSS}</style>
</head>
<body>
<div id="swagger-ui"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
window.onload = () => {{
  window.ui = SwaggerUIBundle({{
    url: "{openapi_url}",
    dom_id: "#swagger-ui",
    deepLinking: true,
    docExpansion: "list",
    defaultModelsExpandDepth: 0,
    persistAuthorization: true,
    layout: "BaseLayout"
  }});
}};
</script>
</body>
</html>"""


def redoc_html(openapi_url: str = "/openapi.json") -> str:
    """ReDoc page themed to the same identity."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SERVICE_NAME} — API Reference</title>
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="{_FONTS}" rel="stylesheet">
<style>{_CSS_VARS}body{{margin:0;background:var(--paper)}}</style>
</head>
<body>
<div id="redoc"></div>
<script src="https://cdn.jsdelivr.net/npm/redoc@2/bundles/redoc.standalone.js"></script>
<script>
Redoc.init("{openapi_url}", {{
  theme: {{
    colors: {{ primary: {{ main: "#6ea2ff" }},
               text: {{ primary: "#edf2fc", secondary: "#c2cde3" }},
               border: {{ dark: "#22304d", light: "#22304d" }},
               http: {{ get: "#4adba3", post: "#6ea2ff" }} }},
    typography: {{
      fontFamily: "Inter, 'Segoe UI', system-ui, sans-serif",
      headings: {{ fontFamily: "Inter, 'Segoe UI', sans-serif",
                   fontWeight: "700" }},
      code: {{ fontFamily: "'IBM Plex Mono', Consolas, monospace" }}
    }},
    sidebar: {{ backgroundColor: "#0e1626", textColor: "#c2cde3" }},
    rightPanel: {{ backgroundColor: "#0d1424" }}
  }}
}}, document.getElementById("redoc"));
</script>
</body>
</html>"""
