# Mac Setup (Apple Silicon)

## Prerequisites

1. **Homebrew**: https://brew.sh
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```

2. **Python 3.11 or 3.12**
   ```bash
   brew install python@3.12
   python3 --version
   ```

3. **Docker Desktop for Mac (Apple Silicon)**
   - Download from https://www.docker.com/products/docker-desktop/
   - Enable VirtioFS for better file sharing
   - Allocate memory: **4GB minimum (lite)**, **6-8GB recommended (full)**

4. **Optional Rosetta** (only if an image lacks ARM64):
   ```bash
   softwareupdate --install-rosetta
   ```

## Project Setup

```bash
cd AI-Native_Observability+Incident_Debugging_Platform
make setup
source .venv/bin/activate
```

## Infrastructure Modes

### Lite Mode (8GB RAM Mac)
```bash
make infra-up-lite
```
Starts: Redpanda, ClickHouse, Prometheus, Grafana, Qdrant

### Full Mode (16GB+ RAM)
```bash
make infra-up
```
Adds: Redpanda Console, OTel Collector, Jaeger

## Docker Memory Tips

- ClickHouse limited to 1GB in lite compose
- Redpanda uses 384-512MB
- Close unused containers: `docker system prune`

## Common Apple Silicon Issues

| Issue | Solution |
|-------|----------|
| Image pull slow | First pull downloads ARM64 layers; subsequent starts are fast |
| `host.docker.internal` unreachable | Ensure `extra_hosts: host.docker.internal:host-gateway` in compose |
| Redpanda unhealthy | Wait 30s; check `docker logs obs-redpanda` |
| Port already in use | `lsof -i :9092` and stop conflicting process |

## Verify ARM64 Images

```bash
docker inspect obs-redpanda --format '{{.Architecture}}'
# Expected: arm64
```

No `platform: linux/amd64` is set globally in this project.
