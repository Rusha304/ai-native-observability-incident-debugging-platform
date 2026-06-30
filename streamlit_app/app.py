"""Streamlit demo dashboard for the observability platform."""

import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings

settings = get_settings()

st.set_page_config(page_title="Observability Platform", layout="wide")
st.title("AI-Native Observability + Incident Debugging Platform")

tab_overview, tab_anomalies, tab_logs, tab_ask, tab_demo, tab_links = st.tabs([
    "Overview", "Recent Anomalies", "Recent Logs", "Ask Assistant", "Demo Controls", "Links"
])

with tab_overview:
    st.subheader("Service Health")
    services = [
        ("Order Service", f"{settings.order_service_url}/health"),
        ("Payment Service", f"{settings.payment_service_url}/health"),
        ("Notification Service", f"{settings.notification_service_url}/health"),
        ("Incident Assistant", f"{settings.incident_assistant_url}/health"),
    ]
    cols = st.columns(4)
    for col, (name, url) in zip(cols, services):
        with col:
            try:
                r = httpx.get(url, timeout=3)
                st.success(f"{name}: {r.json().get('status', 'ok')}")
            except Exception as exc:
                st.error(f"{name}: unreachable ({exc})")

with tab_anomalies:
    st.subheader("Recent Anomalies")
    try:
        r = httpx.get(f"{settings.incident_assistant_url}/incidents/recent", timeout=5)
        anomalies = r.json().get("anomalies", [])
        if anomalies:
            st.dataframe(anomalies, use_container_width=True)
        else:
            st.info("No anomalies detected yet. Generate traffic and inject failures.")
    except Exception as exc:
        st.error(f"Could not fetch anomalies: {exc}")

with tab_logs:
    st.subheader("Recent Logs")
    try:
        r = httpx.get(f"{settings.incident_assistant_url}/logs/recent", timeout=5)
        logs = r.json().get("logs", [])
        if logs:
            st.dataframe(logs[:30], use_container_width=True)
        else:
            st.info("No logs in ClickHouse yet.")
    except Exception as exc:
        st.error(f"Could not fetch logs: {exc}")

with tab_ask:
    st.subheader("Ask Incident Assistant")
    question = st.text_input("Question", value="Why is checkout slow?")
    window = st.slider("Time window (minutes)", 5, 60, 15)
    if st.button("Ask"):
        try:
            r = httpx.post(
                f"{settings.incident_assistant_url}/ask",
                json={"question": question, "time_window_minutes": window},
                timeout=15,
            )
            answer = r.json()
            st.markdown(f"**Root Cause:** {answer.get('suspected_root_cause')}")
            st.markdown(f"**Confidence:** {answer.get('confidence', 0):.0%} | **Severity:** {answer.get('severity')}")
            st.markdown(f"**Summary:** {answer.get('summary')}")
            st.markdown("**Affected Services:** " + ", ".join(answer.get("affected_services", [])))
            st.markdown("**Evidence:**")
            for ev in answer.get("evidence", []):
                badge = ev.get("type", "unknown")
                st.markdown(f"- `[{badge}]` {ev.get('message') or ev.get('title', '')} (id: `{ev.get('id', '')}`)")
            st.markdown("**Recommended Actions:**")
            for action in answer.get("recommended_actions", []):
                st.markdown(f"- {action}")
            with st.expander("Full JSON"):
                st.json(answer)
        except Exception as exc:
            st.error(f"Assistant request failed: {exc}")

with tab_demo:
    st.subheader("Demo Controls")
    st.warning("Failure injection is for local demo only. Do not expose in production.")

    col1, col2, col3, col4, col5 = st.columns(5)
    modes = [
        ("Normal", {"mode": "normal"}),
        ("Latency", {"mode": "latency", "latency_ms": 2000}),
        ("Errors", {"mode": "errors", "error_rate": 0.75}),
        ("Intermittent", {"mode": "intermittent", "latency_ms": 1000, "error_rate": 0.30}),
    ]
    for col, (label, payload) in zip(col1, modes):
        with col:
            if st.button(label):
                try:
                    r = httpx.post(
                        f"{settings.payment_service_url}/admin/failure-mode",
                        json=payload,
                        timeout=5,
                    )
                    st.success(f"Set: {r.json()}")
                except Exception as exc:
                    st.error(str(exc))

    if col2.button("Generate Traffic", key="traffic_btn"):
        script = ROOT / "scripts" / "generate_traffic.py"
        result = subprocess.run([sys.executable, str(script), "--count", "20"], capture_output=True, text=True)
        st.code(result.stdout or result.stderr)

with tab_links:
    st.subheader("Infrastructure Links")
    links = [
        ("Grafana", settings.grafana_url),
        ("Prometheus", settings.prometheus_url),
        ("ClickHouse", f"http://localhost:8123"),
        ("Qdrant", settings.qdrant_url),
        ("Redpanda Console", "http://localhost:8080"),
        ("Jaeger", "http://localhost:16686"),
    ]
    for name, url in links:
        st.markdown(f"- [{name}]({url})")
