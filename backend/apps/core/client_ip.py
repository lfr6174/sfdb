from rest_framework.throttling import AnonRateThrottle


def get_client_ip(request):
    # Railway sets X-Real-IP to the visitor's address, even behind Cloudflare.
    # Local development has no proxy, so it falls back to REMOTE_ADDR.
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


class ClientIPRateThrottle(AnonRateThrottle):
    def get_ident(self, request):
        return get_client_ip(request)
