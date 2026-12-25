"""API errors. Kept apart from the handler, which imports rest_framework.views."""

from rest_framework import status
from rest_framework.exceptions import APIException


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state of the resource."
    default_code = "conflict"


class TenantInactive(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "This tenant is deactivated."
    default_code = "tenant_inactive"
