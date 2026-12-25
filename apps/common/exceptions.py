"""One error shape for the whole API: {"error": {"code", "message", "details"}}."""

import logging

from django.db import IntegrityError
from django.db.models import ProtectedError
from django.http import JsonResponse
from rest_framework.exceptions import ValidationError
from rest_framework.views import exception_handler

from apps.common.errors import Conflict

logger = logging.getLogger(__name__)


def _body(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details}}


def api_exception_handler(exc, context):
    if isinstance(exc, ProtectedError):
        exc = Conflict("This record is still referenced by other records.")
    elif isinstance(exc, IntegrityError):
        # Validation normally catches these; what is left is races between requests.
        # The database message is logged, never returned.
        logger.warning("Integrity error in %s", context["view"].__class__.__name__, exc_info=exc)
        exc = Conflict()

    response = exception_handler(exc, context)
    if response is None:
        return None  # Unexpected: Django logs it and handler500 answers.

    if isinstance(exc, ValidationError):
        response.data = _body("validation_error", "The request is invalid.", response.data)
        return response

    data = response.data if isinstance(response.data, dict) else {}
    detail = data.get("detail", "Request failed.")
    code = data.get("code") or getattr(detail, "code", None) or "error"
    response.data = _body(str(code), str(detail))
    return response


def not_found(request, exception=None):
    return JsonResponse(_body("not_found", "Not found."), status=404)


def server_error(request):
    return JsonResponse(_body("server_error", "Internal server error."), status=500)
