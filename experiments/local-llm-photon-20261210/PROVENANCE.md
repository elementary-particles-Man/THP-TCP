# Local LLM / PHOTON experiment provenance

This directory contains local experimental work migrated into THP-TCP. It is not a replacement for the upstream repositories.

## External references

- PHOTON Rebuilt source used by the local environment: `91f11038448b3ac8b8e5de22442bdb78f9d6144a` (`α1.2.2`), upstream `https://github.com/kiyo2010/Fujitsu-Kozuchi-PHOTON-Rebuilt-Ver`
- Current PHOTON reference tag: `94c7d0a338c6131c4b1d2b085b3423bbd6c3dc39` (`v1.3-alpha`), stored at `/mnt/thpdoc/dev_support/PHOTON-Rebuilt-v1.3-alpha`
- Current PHOTON reference main: `461efc21ab463b4076e134748c369a9ecdafc5b2`, stored at `/mnt/thpdoc/dev_support/PHOTON-Rebuilt-main-20261210`
- THP-TCP source repository: `https://github.com/elementary-particles-Man/THP-TCP`

PHOTON Rebuilt is an independent upstream project with its own noncommercial license. The copied triad files remain experimental integration work and do not change the upstream license or model-weight terms.

## Local files

- `photon-triad/`: local PHOTON/PROTON/THP-TCP experiment files
- `proton-harness/`: local harness source and tests
- `proton-platform/`: local assembly platform source; build outputs intentionally excluded
- `source-diffs/goose-local-changes.patch`: uncommitted local Goose changes captured before source cleanup
- `src-inventory.tsv`: source root inventory and disposition
- `sha256sums.txt`: hashes of migrated files and experiment logs
