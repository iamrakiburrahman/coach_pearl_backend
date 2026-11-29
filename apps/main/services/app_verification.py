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
                "C0:7B:6F:93:BD:E7:B9:8F:1F:56:FF:A5:DD:87:82:4A:D2:C5:ED:EC:0B:47:D0:56:51:34:48:1B:04:01:DE:2E"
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
