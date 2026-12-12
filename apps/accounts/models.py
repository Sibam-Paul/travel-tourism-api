from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

ONLINE_WINDOW_MINUTES = 15


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        TOURIST = "TOURIST", "Tourist"
        AGENCY = "AGENCY", "Agency"

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=25, blank=True, default="")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.TOURIST, db_index=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    # Session revocation & live presence fields
    token_version = models.PositiveIntegerField(default=1)
    last_seen_at = models.DateTimeField(null=True, blank=True, db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return f"{self.email} ({self.role})"

    @property
    def is_online(self) -> bool:
        if not self.is_active or not self.last_seen_at:
            return False
        return self.last_seen_at >= timezone.now() - timedelta(minutes=ONLINE_WINDOW_MINUTES)

    def revoke_sessions(self, *, suspend: bool = False) -> None:
        now = timezone.now()
        self.token_version += 1
        self.last_seen_at = None
        update_fields = ["token_version", "last_seen_at"]
        if suspend:
            self.is_active = False
            self.revoked_at = now
            update_fields.extend(["is_active", "revoked_at"])
        self.save(update_fields=update_fields)