from typing import Any, Dict, List
from apps.main.models import AppVerification

DEFAULT_ANDROID_ASSETLINKS: List[Dict[str, Any]] = [
    {
        "relation": [
            "delegate_permission/common.handle_all_urls"
        ],
        "target": {
            "namespace": "android_app",
            "package_name": "com.example.newproject",
            "sha256_cert_fingerprints": [
                "C0:7B:6F:93:BD:E7:B9:8F:1F:56:FF:A5:DD:87:82:4A:D2:C5:ED:EC:0B:47:D0:56:51:34:48:1B:04:01:DE:2E",
                "52:87:AB:50:10:4D:95:CC:25:7C:EE:C8:9F:59:B0:24:EB:F9:34:F0:8C:16:8A:D3:51:32:26:BE:2E:4A:04:41",
            ]
        }
    }
]

DEFAULT_IOS_AASA: Dict[str, Any] = {
    "applinks": {
        "apps": [],
        "details": [
            {
                "appID": "TEAMID.com.example.newproject",
                "paths": ["*"]
            }
        ]
    },
    "webcredentials": {
        "apps": [
            "TEAMID.com.example.newproject"
        ]
    }
}


def get_android_assetlinks() -> List[Dict[str, Any]]:
    """
    Return Android Digital Asset Links statement list from database or default fallback.
    """
    records = AppVerification.objects.filter(
        platform=AppVerification.Platform.ANDROID,
        is_active=True
    ).order_by('-created_at')

    if not records.exists():
        return DEFAULT_ANDROID_ASSETLINKS

    statements: List[Dict[str, Any]] = []
    for record in records:
        if record.raw_json is not None:
            if isinstance(record.raw_json, list):
                statements.extend(record.raw_json)
            elif isinstance(record.raw_json, dict):
                statements.append(record.raw_json)
            continue

        fingerprints = record.get_fingerprints_list()
        if not fingerprints:
            continue

        relation_value = record.relation.strip() if record.relation else "delegate_permission/common.handle_all_urls"
        statements.append({
            "relation": [relation_value],
            "target": {
                "namespace": "android_app",
                "package_name": record.package_name or "com.example.newproject",
                "sha256_cert_fingerprints": fingerprints
            }
        })

    return statements if statements else DEFAULT_ANDROID_ASSETLINKS


def get_ios_apple_app_site_association() -> Dict[str, Any]:
    """
    Return Apple App Site Association (AASA) data from database or default fallback.
    """
    records = AppVerification.objects.filter(
        platform=AppVerification.Platform.IOS,
        is_active=True
    ).order_by('-created_at')

    if not records.exists():
        return DEFAULT_IOS_AASA

    # If first record has raw_json and it is a dict, use it
    for record in records:
        if record.raw_json is not None and isinstance(record.raw_json, dict):
            return record.raw_json

    details = []
    webcredentials_apps = []
    for record in records:
        bundle_id = record.package_name or "com.example.newproject"
        app_id = f"{record.team_id}.{bundle_id}" if record.team_id else bundle_id
        paths = record.get_paths_list()

        details.append({
            "appID": app_id,
            "paths": paths
        })
        webcredentials_apps.append(app_id)

    if not details:
        return DEFAULT_IOS_AASA

    return {
        "applinks": {
            "apps": [],
            "details": details
        },
        "webcredentials": {
            "apps": webcredentials_apps
        }
    }


def build_deep_link_fallback_html(entity_type: str, item_id: str) -> str:
    """Render a lightweight HTML landing page that launches the Pearl mobile app."""
    from html import escape
    from urllib.parse import quote

    safe_type = escape(entity_type.strip('/'))
    safe_id = quote(str(item_id), safe='')
    custom_scheme_url = f"coachpearl://app/{safe_type}/{safe_id}"
    label_map = {
        "posts": "Post",
        "groups": "Group",
        "group-posts": "Group Post",
        "coaches": "Coach Profile",
        "users": "User Profile",
    }
    title_label = escape(label_map.get(entity_type.strip('/'), "Content"))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Open {title_label} in Pearl</title>
  <style>
    body {{
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: #10170f; color: #f5f0e8; display: flex; min-height: 100vh;
      align-items: center; justify-content: center; padding: 24px;
    }}
    .card {{
      max-width: 400px; width: 100%; background: #1a2419; border: 1px solid #30472e;
      border-radius: 18px; padding: 28px 22px; text-align: center;
      box-shadow: 0 18px 40px rgba(0,0,0,0.45);
    }}
    h1 {{ font-size: 20px; margin: 0 0 10px; }}
    p {{ font-size: 14px; color: #b8bcb7; margin: 0 0 22px; line-height: 1.5; }}
    .btn {{
      display: inline-block; padding: 12px 22px; border-radius: 999px;
      background: #c19e5f; color: #10170f; font-weight: 700; text-decoration: none;
    }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Open {title_label} in Pearl</h1>
    <p>Tap below to view this {title_label.lower()} directly inside the Pearl app.</p>
    <a class="btn" href="{custom_scheme_url}">Open in Pearl App</a>
  </div>
  <script>
    setTimeout(function() {{ window.location.href = "{custom_scheme_url}"; }}, 150);
  </script>
</body>
</html>"""
