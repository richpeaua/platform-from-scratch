# Platform from scratch

A tiny internal developer platform in Python. Same PAVED layers as the write-up, no Kubernetes: file-backed store, typed contracts, reconcilers, admission, a CLI, a catalog.

Companion post: [A Platform From Scratch](https://richpeaua.github.io/blog/platform-from-scratch)

## Clone and run

```bash
git clone https://github.com/richpeaua/platform-from-scratch.git
cd platform-from-scratch
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

platform apply -f examples/checkout-env.yaml
platform get appenvironment checkout
platform catalog search "app environment"
pytest
```

Expected output from `platform get`:

```yaml
status:
  phase: Ready
  url: https://checkout.acme.io
  db_secret_ref: environments/checkout/database/credentials
```

## PAVED layer map

| Layer | Letter | Package | What it does |
|---|---|---|---|
| 0 | Substrate | `paved/store/`, `paved/hub/` | File-backed state store, single read/write hub |
| P | Predictable contracts | `paved/contracts/` | ResourceDefinition registry, Pydantic schemas |
| V | Verified deployment | `paved/controllers/` | Level-triggered reconcilers (AppEnvironment, Database) |
| E | Enabling guardrails | `paved/admission/` | Admission pipeline: schema → mutate → policy |
| A | Accessible interfaces | `paved/cli/` | `platform` CLI (apply, get, list, delete, explain) |
| D | Discoverable catalog | `paved/catalog/` | Capability registry, instance registration, search |

## Architecture

One capability flows end-to-end: **AppEnvironment**. A developer requests a production-ready environment; the platform provisions namespace, app, ingress URL, database, and observability as child resources.

```
Developer → CLI (A) → Admission (E) → Hub (0) → Store (0)
                              ↓
                    Controllers (V) reconcile child resources
                              ↓
                    Status + Catalog (D) updated
```

## Demo flow

```bash
# Apply an environment
platform apply -f examples/checkout-env.yaml

# Inspect status
platform get appenvironment checkout

# List all environments
platform list appenvironment

# Explain the contract
platform explain appenvironment

# Discover capabilities
platform catalog list
platform catalog search "environment"

# Delete (triggers finalizer cleanup)
platform delete appenvironment checkout
```

## Guardrails (Layer E)

- `team` must be in allowlist: `payments`, `platform`, `checkout`, `identity`
- `domain` must be under `*.acme.io`
- `production` tier rejects `:latest` image tags
- Production controller forces database HA + backups (opaque fulfillment)

## Project layout

```
platform/
├── paved/              # Python package
│   ├── store/          # Layer 0
│   ├── hub/            # Layer 0
│   ├── contracts/      # Layer P
│   ├── controllers/    # Layer V
│   ├── admission/      # Layer E
│   ├── cli/            # Layer A
│   └── catalog/        # Layer D
├── examples/
├── tests/
└── data/               # runtime state (gitignored)
```

## Reference

Implements the patterns from *Building a Platform, Layer by Layer: The PAVED Road* — declarative spec/status, level-triggered reconciliation, admission at the boundary, nested capabilities with opaque fulfillment, and a discoverable catalog — using plain Python over a file-backed store.

**Blog post:** [A Platform From Scratch](https://richpeaua.github.io/blog/platform-from-scratch)
