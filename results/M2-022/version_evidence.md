# GROBID image/version evidence (Batch B)

Captured: 2026-12-21T03:28:14.842505+00:00

- Compose image tag: `grobid/grobid:0.8.1`
- Image ID: `sha256:201340c63c3457ea2068271d8fd68509ed2efc5d07737c3dbf65be31cc49ff6c`
- RepoDigests: `['grobid/grobid@sha256:201340c63c3457ea2068271d8fd68509ed2efc5d07737c3dbf65be31cc49ff6c']`
- Image label `org.label-schema.version`: `0.8.1`
- Image created: `2024-09-24T14:32:08.501087716+02:00`; platform `linux/amd64`
- Docker Hub manifest digests (amd64): `['sha256:201340c63c3457ea2068271d8fd68509ed2efc5d07737c3dbf65be31cc49ff6c', 'sha256:1db0e5601d70d9153f63083c49a537c0e09e68b279dab1f8c6586f8a6353932c']`
- Container: `/csmc07-grobid`, image `grobid/grobid:0.8.1`, status `running`
- Jars in `/opt/grobid/grobid-service/lib`: `['grobid-core-0.8.2-SNAPSHOT.jar', 'grobid-service-0.8.2-SNAPSHOT.jar', 'grobid-trainer-0.8.2-SNAPSHOT.jar']`
- Live `/api/version`: `0.8.2-SNAPSHOT`
- Live `/api/isalive`: `true`

## Conclusion

Intended production deployment is the pinned release image `grobid/grobid:0.8.1`
(now additionally pinned by RepoDigest in `docker/docker-compose.grobid.yml`).
The image itself ships `0.8.2-SNAPSHOT` jars and reports `0.8.2-SNAPSHOT` from
`/api/version`; this is an upstream packaging detail of that release image, not
a locally drifted container. `ParserInfo.version` therefore records the real
runtime `/api/version` string. Live fixtures and the 30-paper batch were rerun
against this exact image digest.
