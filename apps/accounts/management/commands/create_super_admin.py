import getpass
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Create a Super Admin. Reads SUPER_ADMIN_PASSWORD or prompts for the password."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--name", default="Platform Admin")

    def handle(self, *args, email, name, **options):
        email = email.strip().lower()
        if User.objects.filter(tenant__isnull=True, email=email).exists():
            raise CommandError("A Super Admin with this email already exists.")
        password = os.environ.get("SUPER_ADMIN_PASSWORD") or getpass.getpass("Password: ")
        try:
            validate_email(email)
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        User.objects.create_user(email, password, full_name=name, role=User.Role.SUPER_ADMIN)
        self.stdout.write(self.style.SUCCESS(f"Super Admin {email} created."))
