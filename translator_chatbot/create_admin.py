import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'translator_chatbot.settings')
django.setup()

from chatbot.models import User

# Create admin/superuser
email = 'admin@example.com'
username = 'admin'
password = 'admin123'

try:
    # Check if admin already exists
    if User.objects.filter(email=email).exists():
        print(f"Admin user with email {email} already exists!")
    else:
        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password
        )
        print(f"Admin user created successfully!")
        print(f"Email: {email}")
        print(f"Username: {username}")
        print(f"Password: {password}")
except Exception as e:
    print(f"Error creating admin: {e}")

