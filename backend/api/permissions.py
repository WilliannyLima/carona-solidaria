from rest_framework.permissions import BasePermission, SAFE_METHODS

class SomenteAdminEscreve(BasePermission):
    def has_permission(self, request, view): return request.method in SAFE_METHODS or bool(request.user and request.user.is_authenticated and request.user.is_staff)

class SomenteAdmin(BasePermission):
    def has_permission(self, request, view): return bool(request.user and request.user.is_authenticated and request.user.is_staff)

class DonoDaInstancia(BasePermission):
    def has_object_permission(self, request, view, obj): return bool(request.user and (request.user.is_staff or getattr(obj, "motorista", getattr(obj, "passageiro", None)) == request.user))
