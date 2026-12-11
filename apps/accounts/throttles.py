# apps/accounts/throttles.py
from rest_framework.throttling import AnonRateThrottle


class AnonAuthThrottle(AnonRateThrottle):
    scope = "anon_auth"