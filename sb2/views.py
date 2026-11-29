from django.http import HttpResponse


def home(request):
    return HttpResponse(
        """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Backend is running</title>
  <style>
    :root {
      --ink: #081018;
      --card: rgba(16, 28, 40, 0.72);
      --line: rgba(244, 239, 230, 0.12);
      --pearl: #f6f1e8;
      --muted: #a8b3c0;
      --gold: #e4c98a;
      --green: #3dd68c;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      color: var(--pearl);
      font-family: "Segoe UI", system-ui, sans-serif;
      background:
        radial-gradient(900px 480px at 50% -10%, rgba(228, 201, 138, 0.18), transparent 60%),
        radial-gradient(700px 420px at 100% 100%, rgba(61, 214, 140, 0.08), transparent 55%),
        var(--ink);
    }
    main {
      width: min(440px, calc(100% - 2rem));
      padding: 1.75rem 1.6rem 1.45rem;
      border: 1px solid var(--line);
      border-radius: 22px;
      background: var(--card);
      box-shadow: 0 30px 80px rgba(0, 0, 0, 0.35);
      backdrop-filter: blur(16px);
    }
    .brand {
      margin: 0 0 1.4rem;
      letter-spacing: 0.22em;
      text-transform: uppercase;
      font-size: 0.72rem;
      color: var(--gold);
    }
    .status {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      margin-bottom: 1rem;
      padding: 0.35rem 0.7rem 0.35rem 0.55rem;
      border-radius: 999px;
      background: rgba(61, 214, 140, 0.1);
      color: var(--green);
      font-size: 0.78rem;
      font-weight: 600;
      letter-spacing: 0.04em;
    }
    .dot {
      width: 0.55rem;
      height: 0.55rem;
      border-radius: 50%;
      background: var(--green);
      box-shadow: 0 0 0 5px rgba(61, 214, 140, 0.16);
    }
    h1 {
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      font-size: 2.35rem;
      font-weight: 500;
      letter-spacing: -0.03em;
      line-height: 1.05;
    }
    .lead {
      margin: 0.85rem 0 0;
      color: var(--muted);
      line-height: 1.55;
    }
    .facts {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 0.6rem;
      margin: 1.4rem 0 1.25rem;
    }
    .fact {
      padding: 0.75rem 0.7rem;
      border-radius: 14px;
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid var(--line);
    }
    .fact span {
      display: block;
      margin-bottom: 0.25rem;
      color: var(--muted);
      font-size: 0.68rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }
    .fact strong { font-size: 0.92rem; font-weight: 600; }
    .actions { display: flex; gap: 0.6rem; }
    a {
      flex: 1;
      text-align: center;
      text-decoration: none;
      border-radius: 12px;
      padding: 0.75rem 0.8rem;
      font-size: 0.92rem;
      font-weight: 600;
    }
    .primary { background: var(--pearl); color: #102033; }
    .ghost { color: var(--pearl); border: 1px solid var(--line); }
  </style>
</head>
<body>
  <main>
    <p class="brand">Coach Pearl</p>
    <div class="status"><span class="dot"></span>Online</div>
    <h1>Backend is running</h1>
    <p class="lead">The API server is up and ready to accept requests.</p>
    <div class="facts">
      <div class="fact"><span>Stack</span><strong>Django</strong></div>
      <div class="fact"><span>API</span><strong>v1</strong></div>
      <div class="fact"><span>Port</span><strong>8000</strong></div>
    </div>
    <div class="actions">
      <a class="primary" href="/admin/">Open admin</a>
      <a class="ghost" href="/api/v1/accounts/login/">API login</a>
    </div>
  </main>
</body>
</html>""",
        content_type="text/html; charset=utf-8",
    )
