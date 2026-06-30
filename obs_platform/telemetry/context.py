"""Request and trace context via contextvars."""

from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="")
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")
span_id_var: ContextVar[str] = ContextVar("span_id", default="")


def get_request_id() -> str:
    return request_id_var.get()


def get_trace_id() -> str:
    return trace_id_var.get()


def get_span_id() -> str:
    return span_id_var.get()


def set_request_id(value: str) -> None:
    request_id_var.set(value)


def set_trace_id(value: str) -> None:
    trace_id_var.set(value)


def set_span_id(value: str) -> None:
    span_id_var.set(value)
