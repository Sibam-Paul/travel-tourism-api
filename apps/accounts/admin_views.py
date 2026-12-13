from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ONLINE_WINDOW_MINUTES
from apps.accounts.permissions import IsAdminRole
from apps.accounts.serializers import (
    AdminResetPasswordSerializer,
    AdminRevokeActionSerializer,
    AdminRoleUpdateSerializer,
    get_linked_agency,
)
from apps.accounts.tokens import build_tokens_for_user
from apps.bookings.models import Booking
from apps.catalog.models import Agency, TourPackage

User = get_user_model()
AGENCY_USER_FIELD = "user" if any(f.name == "user" for f in Agency._meta.fields) else "owner"
AGENCY_USER_ID_FIELD = f"{AGENCY_USER_FIELD}_id"


def serialize_admin_user(user, agency_map, tourist_booking_counts):
    agency_info = agency_map.get(user.id)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "role": user.role,
        "is_active": user.is_active,
        "is_online": user.is_online,
        "last_login": user.last_login.isoformat() if user.last_login else None,
        "last_seen_at": user.last_seen_at.isoformat() if user.last_seen_at else None,
        "revoked_at": user.revoked_at.isoformat() if user.revoked_at else None,
        "date_joined": user.date_joined.isoformat() if user.date_joined else None,
        "bookings_count": tourist_booking_counts.get(user.id, 0),
        "agency": agency_info,
    }


def build_agency_lookup():
    """Returns dict[user_id -> agency status & operational metrics]."""
    pkg_counts = dict(
        TourPackage.objects.values("agency_id")
        .annotate(cnt=Count("id"))
        .values_list("agency_id", "cnt")
    )

    dest_names_by_agency: dict[int, set[str]] = {}
    for ag_id, dest_name in TourPackage.objects.filter(is_active=True).values_list(
        "agency_id", "destination__name"
    ):
        if dest_name:
            dest_names_by_agency.setdefault(ag_id, set()).add(dest_name)

    booking_stats = {
        row["agency_id"]: {
            "active_bookings": row["active_bookings"] or 0,
            "total_travelers": row["total_travelers"] or 0,
        }
        for row in Booking.objects.filter(status__in=Booking.ACTIVE_REVENUE_STATUSES)
        .values("agency_id")
        .annotate(
            active_bookings=Count("id"),
            total_travelers=Sum("num_travelers"),
        )
    }

    agency_map = {}
    for ag in Agency.objects.select_related("destination").all():
        uid = getattr(ag, AGENCY_USER_ID_FIELD, None)
        if not uid:
            continue
        stats = booking_stats.get(ag.id, {"active_bookings": 0, "total_travelers": 0})
        dest_names = sorted(dest_names_by_agency.get(ag.id, set()))
        destination_label = ", ".join(dest_names) or (
            ag.destination.name if ag.destination_id else "Multi-Destination"
        )
        agency_map[uid] = {
            "id": ag.id,
            "name": ag.name,
            "destination_name": destination_label,
            "is_active": ag.is_active,
            "rating": str(ag.rating) if getattr(ag, "rating", None) is not None else "0.0",
            "packages_count": pkg_counts.get(ag.id, 0),
            "active_bookings": stats["active_bookings"],
            "total_travelers": stats["total_travelers"],
        }
    return agency_map


class AdminUsersListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        cutoff = timezone.now() - timedelta(minutes=ONLINE_WINDOW_MINUTES)

        all_users_qs = User.objects.all()
        summary = {
            "total_users": all_users_qs.count(),
            "online_now": all_users_qs.filter(is_active=True, last_seen_at__gte=cutoff).count(),
            "online_agencies": all_users_qs.filter(
                role=User.Role.AGENCY, is_active=True, last_seen_at__gte=cutoff
            ).count(),
            "online_tourists": all_users_qs.filter(
                role=User.Role.TOURIST, is_active=True, last_seen_at__gte=cutoff
            ).count(),
            "online_admins": all_users_qs.filter(
                role=User.Role.ADMIN, is_active=True, last_seen_at__gte=cutoff
            ).count(),
            "active_accounts": all_users_qs.filter(is_active=True).count(),
            "revoked_accounts": all_users_qs.filter(is_active=False).count(),
            "total_agencies": all_users_qs.filter(role=User.Role.AGENCY).count(),
            "active_agencies": all_users_qs.filter(
                role=User.Role.AGENCY, is_active=True
            ).count(),
            "total_tourists": all_users_qs.filter(role=User.Role.TOURIST).count(),
            "total_admins": all_users_qs.filter(role=User.Role.ADMIN).count(),
        }

        qs = User.objects.all()

        role = request.query_params.get("role", "").strip().upper()
        if role in {User.Role.ADMIN, User.Role.TOURIST, User.Role.AGENCY}:
            qs = qs.filter(role=role)

        status_param = request.query_params.get("status", "").strip().upper()
        if status_param == "ONLINE":
            qs = qs.filter(is_active=True, last_seen_at__gte=cutoff)
        elif status_param == "ACTIVE":
            qs = qs.filter(is_active=True)
        elif status_param == "REVOKED":
            qs = qs.filter(is_active=False)

        search = request.query_params.get("search", "").strip()
        if search:
            matching_agency_user_ids = list(
                Agency.objects.filter(
                    Q(name__icontains=search)
                    | Q(destination__name__icontains=search)
                    | Q(packages__is_active=True, packages__destination__name__icontains=search)
                )
                .distinct()
                .values_list(AGENCY_USER_ID_FIELD, flat=True)
            )
            qs = qs.filter(
                Q(full_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
                | Q(id__in=matching_agency_user_ids)
            )

        # Sort online & most recently active users to the top
        users = list(qs.order_by("-is_active", "-last_seen_at", "-date_joined"))
        agency_map = build_agency_lookup()
        tourist_booking_counts = dict(
            Booking.objects.values("tourist_id")
            .annotate(cnt=Count("id"))
            .values_list("tourist_id", "cnt")
        )

        return Response(
            {
                "summary": summary,
                "users": [
                    serialize_admin_user(u, agency_map, tourist_booking_counts) for u in users
                ],
            }
        )


class AdminUserRoleUpdateView(APIView):
    permission_classes = [IsAdminRole]

    @transaction.atomic
    def patch(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = AdminRoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_role = serializer.validated_data["role"]

        if target.pk == request.user.pk and new_role != User.Role.ADMIN:
            return Response(
                {"detail": "You cannot demote your own Admin account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if target.role == User.Role.ADMIN and new_role != User.Role.ADMIN:
            remaining_admins = (
                User.objects.filter(role=User.Role.ADMIN, is_active=True)
                .exclude(pk=target.pk)
                .exists()
            )
            if not remaining_admins:
                return Response(
                    {"detail": "Cannot demote the last active Admin on the platform."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if new_role == User.Role.AGENCY and not get_linked_agency(target):
            return Response(
                {
                    "detail": "This user has no linked Agency profile. "
                    "Create an agency under Agencies & Packages first."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        target.role = new_role
        target.is_staff = new_role == User.Role.ADMIN
        target.token_version += 1
        target.last_seen_at = None
        target.save(update_fields=["role", "is_staff", "token_version", "last_seen_at"])

        agency_map = build_agency_lookup()
        tourist_booking_counts = dict(
            Booking.objects.filter(tourist_id=target.pk)
            .values("tourist_id")
            .annotate(cnt=Count("id"))
            .values_list("tourist_id", "cnt")
        )
        return Response(
            {
                "detail": f"{target.full_name} is now {new_role}. Existing sessions were refreshed.",
                "user": serialize_admin_user(target, agency_map, tourist_booking_counts),
            }
        )


class AdminUserRevokeView(APIView):
    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = AdminRevokeActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mode = serializer.validated_data["mode"]
        sync_agency = serializer.validated_data.get("sync_agency", True)

        if target.pk == request.user.pk:
            return Response(
                {"detail": "You cannot revoke or suspend your own active Admin session here."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        linked_agency = get_linked_agency(target)

        if mode == "FORCE_LOGOUT":
            target.revoke_sessions(suspend=False)
            detail = f"Signed out {target.email} from all active devices."
        elif mode == "SUSPEND":
            if target.role == User.Role.ADMIN:
                remaining_admins = (
                    User.objects.filter(role=User.Role.ADMIN, is_active=True)
                    .exclude(pk=target.pk)
                    .exists()
                )
                if not remaining_admins:
                    return Response(
                        {"detail": "Cannot suspend the last active Admin."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            target.revoke_sessions(suspend=True)
            if sync_agency and linked_agency:
                linked_agency.is_active = False
                linked_agency.save(update_fields=["is_active"])
            detail = f"Suspended {target.email} and revoked all active sessions."
        else:  # RESTORE
            target.is_active = True
            target.revoked_at = None
            target.save(update_fields=["is_active", "revoked_at"])
            if sync_agency and linked_agency:
                linked_agency.is_active = True
                linked_agency.save(update_fields=["is_active"])
            detail = f"Restored access for {target.email}."

        agency_map = build_agency_lookup()
        tourist_booking_counts = dict(
            Booking.objects.filter(tourist_id=target.pk)
            .values("tourist_id")
            .annotate(cnt=Count("id"))
            .values_list("tourist_id", "cnt")
        )
        return Response(
            {
                "detail": detail,
                "user": serialize_admin_user(target, agency_map, tourist_booking_counts),
            }
        )


class AdminUserResetPasswordView(APIView):
    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = AdminResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        target.set_password(serializer.validated_data["new_password"])
        target.token_version += 1

        if target.pk == request.user.pk:
            target.last_seen_at = timezone.now()
            target.save(update_fields=["password", "token_version", "last_seen_at"])
            tokens = build_tokens_for_user(target)
            return Response(
                {
                    "detail": "Your Admin password was updated and other sessions were signed out.",
                    **tokens,
                }
            )

        target.last_seen_at = None
        target.save(update_fields=["password", "token_version", "last_seen_at"])
        return Response(
            {
                "detail": f"Password updated for {target.email}. Their active sessions were revoked.",
            }
        )