# P4 Stage 3 — Historical archive custody reconciliation

Date: 2026-12-13
Scope: read-only custody verification of owner-designated historical evidence

## Disposition

Historical C1–C6 evidence was preserved. The prior Increment 21 value
`LOCAL_EVIDENCE_RETAINED_EXTERNAL_ARCHIVAL_NOT_PERFORMED` is not rewritten;
this record documents the later custody event. No NAS file was changed,
deleted, relocated or uploaded by this session.

## Verified archive location

The owner-designated archive collection was accessed read-only at:

```text
/mnt/pocketlab-nas/Pocket-Lab-Lite-Dev/archives/qualification
```

The selected current collection is:

```text
/mnt/pocketlab-nas/Pocket-Lab-Lite-Dev/archives/qualification/
  p4-c4-c6-storage-cleanup-20261213T091646Z/
```

The mount observation was bounded to this path. It reported CIFS source
`//192.168.0.66/dj-pc`, mountpoint `/mnt/pocketlab-nas`, and the established
mount identity
`ff828c1b6a121ad6271e8a82e76d595277b0767933adb5823afcb8be7ad31b43`.
Repository NAS observation reported `mount_present=true`, matching identity,
`provider=nas`, `enabled=false`, `fallback=false`, and reason
`P3_NAS_AUTHORIZATION_BLOCKED`. The mount was not modified.

## Current aggregate archive manifest

The current aggregate manifest was read without extraction:

| Field | Verified value |
|---|---|
| Manifest schema | `p4-storage-cleanup-archive/v1` |
| Archive folder | `aggregate-c4-c6-standard-ec914ff3` |
| Run | `ec914ff3c03f42d293621134921537f5` |
| Source HEAD/tree | `f7e8bca0c63c10ccf4bfd67d91c73a4e232d9e24` / `cca72be6a01ed6087d99d18aeb0c366bce15f17e` |
| Archive SHA-256 | `1a8b5b5ab71a620e40ac7969e81ad133484e43465f70556d9c519c719ade95b1` |
| Archive bytes | `269933323` |
| Archived bytes | `271258197` |
| Archived files | `360` |
| Manifest SHA-256 | `5d092f15a3b6559852e0e45c4d2bb6a4ae9d6b2b4735b386df7da2cc1bf9cc` |
| File-manifest SHA-256 | `58a3fda2db8aa4500e7e5b0a7fdddbcbf44a1a2ff35176c4d1d1d5bee1ba7f14` |
| File-manifest format | `jsonl+gzip` |
| Source deletion in archive record | `true` (historical archive event) |

The archive sidecar checksum, manifest, compressed file manifest, gzip stream,
tar member listing and recorded member count were re-read. No member was
extracted or executed. The archive record's source path is the historical
local root `/home/dj/p4s/stage2c-standard-20261212T235258Z-r9`; this is not
the new final Stage 3 evidence root.

## Historical associations preserved

The following retained archive identities were also verified read-only:

| Archive | Run/source | Archive SHA-256 | File manifest SHA-256 | Files |
|---|---|---|---|---:|
| `aggregate-c4-c6-standard-ec914ff3` | `ec914ff3c03f42d293621134921537f5`; `f7e8bca0…` / `cca72be6…` | `1a8b5b5a…` | `58a3fda2…` | 360 |
| `standalone-q8-003-standard-c7df099d` | `c7df099d8d3c4231900670eb4cd006d3`; `f7e8bca0…` / `cca72be6…` | `79923da1…` | `0367733c…` | 11 |
| `previous-stage2c-blocked-20261111T212000Z` | `80c1221ce11b431bb4d843b8a3697e91`; `1f15b23e…` / `9acdf1c0…` | `d0065622…` | `56df45ca…` | 173 |

These include the successful C1–C6 Standard aggregate, standalone Q8-003,
previous failed Stage 2C evidence, receipts/reviews, journals, reservations,
trust lineage and recovery associations according to their existing archive
manifests. The failed run was preserved as failed evidence; it was not
promoted or substituted into the final run.

## Verification method and limitation

Verification used the existing archive manifests and sidecar SHA-256 values,
bounded file-stat checks, gzip validation and tar listing checks. No broad NAS
scan, extraction, archive rewrite or credential import occurred. A checksum
match is not treated as independent authenticity of an untrusted manifest;
the archive record remains custody evidence under the existing owner archive
contract. No separate repository verifier for a
`p4-storage-cleanup-archive/v1` package was present, so this report does not
claim an independent cryptographic custodian beyond the retained manifest,
archive and verification records.

No local materialization was necessary. Consequently:

```text
local extraction performed = false
temporary extraction cleanup = not applicable
historical bytes deleted = false
NAS archive modified = false
```

## Current evidence custody

The fresh Stage 3 current-source package remains local and separate at
`/home/dj/p4s/stage3-c7-c8-standard-20261213T174859Z-r1`. It is not silently
merged into the historical NAS archive, and historical receipts are not
reused as current receipts. The final current run is bound to
`75113ace2a273516a4502db3baac544eb652ee49` /
`2010c0ec5bb7d63242f90f5de256c3eaccc5671f` and run
`9dedc5d828604403896e894c933a0908`.
