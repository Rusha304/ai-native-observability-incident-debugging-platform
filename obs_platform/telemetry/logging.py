"""Structured JSON logging with structlog."""

import logging
import sys

import structlog

from obs_platform.telemetry.context import get_request_id, get_span_id, get_trace_id


def setup_logging(service_name: str, level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=getattr(logging, level))

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _add_correlation_ids,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level)),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    structlog.contextvars.bind_contextvars(service_name=service_name)


def _add_correlation_ids(logger, method_name, event_dict):
    event_dict.setdefault("trace_id", get_trace_id())
    event_dict.setdefault("span_id", get_span_id())
    event_dict.setdefault("request_id", get_request_id())
    return event_dict


def get_logger(name: str | None = None):
    return structlog.get_logger(name)
