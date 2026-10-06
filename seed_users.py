import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pages.models import User

# Define accounts
accounts = [
    {'email': 'admin@example.com', 'role': 'admin', 'password': 'password123'},
    {'email': 'producer@example.com', 'role': 'producer', 'password': 'password123'},
    {'email': 'actor@example.com', 'role': 'actor', 'password': 'password123'}
]

for acc in accounts:
    if not User.objects.filter(email=acc['email']).exists():
        user = User.objects.create_user(
            username=acc['email'].split('@')[0],
            email=acc['email'],
            password=acc['password'],
            role=acc['role']
        )
        print(f"Created {acc['role']} account: {acc['email']}")
    else:
        print(f"Account {acc['email']} already exists")
