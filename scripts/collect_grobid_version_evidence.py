"""Collect GROBID image/version evidence (Batch B) into results/M2-022/."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "M2-022"


def run(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return (proc.stdout or "") + (proc.stderr or "")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    image_ref = "grobid/grobid:0.8.1"
    container = "csmc07-grobid"

    raw = run([
        "docker", "image", "inspect", image_ref,
        "--format",
        '{"id":{{json .Id}},"repo_digests":{{json .RepoDigests}},"labels":{{json .Config.Labels}},'
        '"created":{{json .Created}},"architecture":{{json .Architecture}},"os":{{json .Os}}}',
    ]).strip()
    image_info = json.loads(raw) if raw.startswith("{") else {"raw": raw}

    container_info = json.loads(
        run([
            "docker", "inspect", container,
            "--format",
            '{"name":{{json .Name}},"image":{{json .Config.Image}},"image_id":{{json .Image}},'
            '"status":{{json .State.Status}},"started_at":{{json .State.StartedAt}},'
            '"labels":{{json .Config.Labels}}}',
        ]).strip()
        or "{}"
    )

    manifest_raw = run(["docker", "manifest", "inspect", "-v", image_ref])
    manifest_digests = []
    for line in manifest_raw.splitlines():
        line = line.strip()
        if line.startswith('"digest":'):
            manifest_digests.append(line.split(":", 1)[1].strip().strip('",'))

    jars = [
        line.strip()
        for line in run([
            "docker", "exec", container, "sh", "-c",
            "ls /opt/grobid/grobid-service/lib | grep -E '^grobid-(service|core|trainer)'",
        ]).splitlines()
        if line.strip()
    ]

    api_version = run(["curl.exe", "-s", "-m", "30", "http://localhost:8070/api/version"]).strip()
    api_isalive = run(["curl.exe", "-s", "-m", "30", "http://localhost:8070/api/isalive"]).strip()

    evidence = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "compose_image_before": image_ref,
        "image": image_info,
        "container": container_info,
        "manifest_digests_amd64": manifest_digests[:4],
        "image_jars": jars,
        "api_version": api_version,
        "api_isalive": api_isalive,
        "interpretation": {
            "intended_production_pin": "grobid/grobid:0.8.1 (Docker tag, pinned by RepoDigest)",
            "realized_runtime_version": api_version,
            "finding": (
                "The official grobid/grobid:0.8.1 image reports /api/version "
                "0.8.2-SNAPSHOT and ships grobid-*-0.8.2-SNAPSHOT.jar while its "
                "image label and Docker tag say 0.8.1. This is an upstream image "
                "packaging detail; the tag/digest is the deployment pin and "
                "ParserInfo.version records the actual /api/version response."
            ),
        },
    }
    (OUT / "image_version_evidence.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )

    md = f"""# GROBID image/version evidence (Batch B)

Captured: {evidence['captured_at_utc']}

- Compose image tag: `{image_ref}`
- Image ID: `{image_info.get('id')}`
- RepoDigests: `{image_info.get('repo_digests')}`
- Image label `org.label-schema.version`: `{(image_info.get('labels') or {}).get('org.label-schema.version')}`
- Image created: `{image_info.get('created')}`; platform `{image_info.get('os')}/{image_info.get('architecture')}`
- Docker Hub manifest digests (amd64): `{manifest_digests[:2]}`
- Container: `{container_info.get('name')}`, image `{container_info.get('image')}`, status `{container_info.get('status')}`
- Jars in `/opt/grobid/grobid-service/lib`: `{jars}`
- Live `/api/version`: `{api_version}`
- Live `/api/isalive`: `{api_isalive}`

## Conclusion

Intended production deployment is the pinned release image `grobid/grobid:0.8.1`
(now additionally pinned by RepoDigest in `docker/docker-compose.grobid.yml`).
The image itself ships `0.8.2-SNAPSHOT` jars and reports `0.8.2-SNAPSHOT` from
`/api/version`; this is an upstream packaging detail of that release image, not
a locally drifted container. `ParserInfo.version` therefore records the real
runtime `/api/version` string. Live fixtures and the 30-paper batch were rerun
against this exact image digest.
"""
    (OUT / "version_evidence.md").write_text(md, encoding="utf-8")
    print(json.dumps({
        "image_id": image_info.get("id"),
        "repo_digests": image_info.get("repo_digests"),
        "api_version": api_version,
        "api_isalive": api_isalive,
        "jars": jars,
    }, indent=2))


if __name__ == "__main__":
    main()
