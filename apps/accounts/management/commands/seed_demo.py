from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.crm.models import Customer, Lead
from apps.tenants.models import Tenant

PASSWORD = "Demo-pass-2468"


class Command(BaseCommand):
    help = "Create two demo tenants with users, customers and leads. Only runs with DEBUG=True."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Refusing to create known passwords while DEBUG is off.")
        if Tenant.objects.filter(slug__in=["acme", "globex"]).exists():
            raise CommandError("Demo data already exists.")

        if not User.objects.filter(tenant=None, email="root@platform.test").exists():
            User.objects.create_user(
                "root@platform.test", PASSWORD, full_name="Root", role=User.Role.SUPER_ADMIN
            )
        for name in ("Acme", "Globex"):
            slug = name.lower()
            tenant = Tenant.objects.create(name=name, slug=slug)
            admin, employee = (
                User.objects.create_user(
                    f"{who}@{slug}.test",
                    PASSWORD,
                    full_name=f"{name} {who}",
                    role=role,
                    tenant=tenant,
                )
                for who, role in (
                    ("admin", User.Role.TENANT_ADMIN),
                    ("employee", User.Role.EMPLOYEE),
                )
            )
            for n in range(1, 4):
                customer = Customer.objects.create(
                    tenant=tenant,
                    name=f"{name} customer {n}",
                    email=f"customer{n}@example.test",
                    created_by=admin,
                )
                Lead.objects.create(
                    tenant=tenant,
                    title=f"{name} deal {n}",
                    customer=customer,
                    assigned_to=employee,
                    estimated_value=1000 * n,
                    created_by=admin,
                )
        self.stdout.write(f"Demo data created. Password for every demo user: {PASSWORD}")
