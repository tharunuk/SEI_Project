from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from crm.services.data_importer import SEIDataImporter

class Command(BaseCommand):
    help = 'Seeds SEI CRM with the Kaggle London Commercial Fit-Out dataset and test accounts'

    def handle(self, *args, **options):
        self.stdout.write("Seeding SEI CRM with commercial fit-out dataset...")
        count, msg = SEIDataImporter.load_seed_dataset()
        self.stdout.write(self.style.SUCCESS(msg))

        # Ensure evaluation user Test / Test123 exists
        test_user, created = User.objects.get_or_create(
            username='Test',
            defaults={
                'email': 'test@seiuk.com',
                'first_name': 'Test',
                'last_name': 'Director',
                'is_staff': True,
                'is_superuser': True
            }
        )
        test_user.set_password('Test123')
        test_user.is_staff = True
        test_user.is_superuser = True
        test_user.save()
        self.stdout.write(self.style.SUCCESS("Verified evaluation account: Username: 'Test' / Password: 'Test123'"))
