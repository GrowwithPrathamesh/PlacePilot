from rest_framework import status
from rest_framework.response import Response


def api_ok(data=None, message="OK", http_status=status.HTTP_200_OK, status_code=None):
    return Response(
        {"success": True, "message": message, "data": data},
        status=status_code or http_status,
    )


def api_error(message="Request failed.", errors=None, status_code=None, http_status=None):
    """Standard error body. Accepts (message, errors_dict, status_code=...) or (message, 403)."""
    if isinstance(errors, int):          # api_error("msg", 403)
        status_code, errors = errors, None
    code = status_code or http_status or status.HTTP_400_BAD_REQUEST
    return Response(
        {"success": False, "message": message, "errors": errors if errors is not None else {}},
        status=code,
    )
