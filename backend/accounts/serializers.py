"""Company self-registration: account + company + first construction site in one request."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from companies.models import Company
from core.storage import delete_stored_files
from sites.application import SiteApplicationSerializer, prefixed_errors
from sites.permissions import company_of, role_of, sites_of

User = get_user_model()

# Request field -> model field. Flat names because nested objects don't work well with multipart file uploads.
COMPANY_FIELDS = {
    "company_name": "name",
    "company_legal_form": "legal_form",
    "company_tin": "tin",
    "company_legal_address": "legal_address",
    "company_director_full_name": "director_full_name",
    "company_phone": "phone",
    "company_email": "email",
    "company_registration_certificate": "registration_certificate",
    "company_license_number": "license_number",              # licence (8.5): optional
    "company_license_document": "license_document",
    "company_license_valid_until": "license_valid_until",
}


class RegistrationSerializer(SiteApplicationSerializer):
    """Parses types only; business rules come from the models' own full_clean(), so they live in one place."""

    # Step 1 — company
    company_name = serializers.CharField(write_only=True)
    company_legal_form = serializers.CharField(write_only=True)
    company_tin = serializers.CharField(write_only=True)
    company_legal_address = serializers.CharField(write_only=True)
    company_director_full_name = serializers.CharField(write_only=True)
    company_phone = serializers.CharField(write_only=True)
    company_email = serializers.CharField(write_only=True)
    company_registration_certificate = serializers.FileField(write_only=True)
    company_license_number = serializers.CharField(write_only=True, required=False, allow_blank=True)
    company_license_document = serializers.FileField(write_only=True, required=False)
    company_license_valid_until = serializers.DateField(write_only=True, required=False, allow_null=True)

    # Step 2 — construction site: the fields come from SiteApplicationSerializer

    # Step 3 — login
    username = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        errors = {}

        user = User(username=attrs["username"])
        try:
            user.full_clean(exclude=["password"])
        except DjangoValidationError as e:
            errors.update(e.message_dict)

        if attrs["password"] != attrs["password_confirm"]:
            errors["password_confirm"] = ["Parollar bir xil emas."]
        else:
            try:
                validate_password(attrs["password"], user=user)
            except DjangoValidationError as e:
                errors["password"] = list(e.messages)

        company = Company(**{model: attrs[request] for request, model in COMPANY_FIELDS.items() if request in attrs})
        try:
            company.full_clean(exclude=["user"])
        except DjangoValidationError as e:
            errors.update(prefixed_errors(e, COMPANY_FIELDS, "company"))
        # Checked here, not in the model: a licence that expires later must not make the company unsavable.
        valid_until = attrs.get("company_license_valid_until")
        if valid_until and valid_until < timezone.localdate():
            errors.setdefault("company_license_valid_until", []).append("Litsenziya muddati o'tgan.")

        site, site_errors = self.check_site(attrs)
        errors.update(site_errors)

        if errors:
            raise serializers.ValidationError(errors)

        user.set_password(attrs["password"])
        self._validated_objects = (user, company, site)
        return attrs

    def create(self, validated_data):
        user, company, site = self._validated_objects
        try:
            # All three rows or none: a half-registered company must never remain.
            with transaction.atomic():
                user.save()
                company.user = user
                company.save()
                site.company = company
                site.save()
        except Exception as exc:
            # The database rolls back, the disk does not: remove files this request already wrote.
            delete_stored_files(company.registration_certificate, company.license_document,
                                site.cadastral_document, site.permit_document, site.project_document)
            if isinstance(exc, IntegrityError):
                # Another request took the same username/TIN/permit between validate() and save().
                raise serializers.ValidationError(
                    {"non_field_errors": ["Bu ma'lumotlar bilan ariza allaqachon yuborilgan. Qayta urinib ko'ring."]}
                ) from exc
            raise
        return site

    def to_representation(self, site):
        return {
            "username": site.company.user.username,
            "company": site.company.name,
            "site_id": site.id,
            "status": site.status,
        }


class LoginSerializer(TokenObtainPairSerializer):
    """Username + password -> access/refresh JWT. The role travels inside the token and in the response."""

    # One message for every failure: telling "no such user" apart from "wrong password"
    # would let anyone discover which usernames exist.
    default_error_messages = {"no_active_account": "Login yoki parol noto'g'ri."}

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["role"] = self.user.role
        return data


class MeSerializer(serializers.Serializer):
    """Who is logged in, plus a company's application statuses. Deliberately minimal: no files, phones or budgets."""

    def to_representation(self, user):
        team_role = role_of(user)                 # None for admins: they have no company
        company = company_of(user) if team_role else None
        return {
            "username": user.username,
            "role": user.role,
            "team_role": team_role,               # owner / foreman / accountant (phase 18)
            # not named "..._password": /me/ never carries that word (test_me_hides_sensitive_data)
            "must_change_credentials": team_role not in (None, "owner") and user.membership.must_change_password,
            "company": {"name": company.name, "tin": company.tin} if company else None,
            "sites": [
                {"id": s.id, "name": s.name, "status": s.status, "rejection_reason": s.rejection_reason}
                for s in sites_of(user)           # a foreman: only the assigned sites
            ] if company else [],
        }


class PasswordChangeSerializer(serializers.Serializer):
    """The logged-in user's own password (18.5): the current one, then the new one twice. Every other session ends —
    the owner who gave a temporary password no longer knows a working one — and this client gets fresh tokens."""

    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Joriy parol noto'g'ri.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Parollar bir xil emas."})
        if attrs["new_password"] == attrs["old_password"]:
            raise serializers.ValidationError({"new_password": "Yangi parol joriy paroldan farq qilsin."})
        try:
            validate_password(attrs["new_password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)})
        return attrs

    def save(self):
        user = self.context["request"].user
        with transaction.atomic():
            user.set_password(self.validated_data["new_password"])
            user.save(update_fields=["password"])
            if hasattr(user, "membership"):
                user.membership.must_change_password = False
                user.membership.save(update_fields=["must_change_password"])
        user.end_sessions()
        refresh = LoginSerializer.get_token(user)
        return {"access": str(refresh.access_token), "refresh": str(refresh)}
