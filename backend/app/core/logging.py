import contextvars
import logging

_request_id_ctx_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_ctx_var.get()
        return True


def set_request_id(request_id: str) -> None:
    _request_id_ctx_var.set(request_id)


def clear_request_id() -> None:
    _request_id_ctx_var.set("-")


def get_request_id() -> str:
    return _request_id_ctx_var.get()


def configure_logging() -> None:
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [requestId=%(request_id)s] %(name)s - %(message)s",
        )
    for handler in root.handlers:
        has_filter = any(isinstance(f, RequestIdFilter) for f in handler.filters)
        if not has_filter:
            handler.addFilter(RequestIdFilter())
