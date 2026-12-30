import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    resp = exception_handler(exc, context)
    if resp is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        return Response(
            {
                "success": False,
                "message": "An unexpected server error occurred. Please try again.",
                "errors": {},
            },
            status=500,
        )

    errors = resp.data if isinstance(resp.data, dict) else {"detail": resp.data}
    detail = errors.pop("detail", None)
    message = str(detail) if detail is not None else "Validation failed."
    resp.data = {
        "success": False,
        "message": message,
        "errors": errors,
    }
    return resp
