from django.contrib import admin
from .models import Contact, User, UserLanguage

# Register your models here.
admin.site.register(Contact)
admin.site.register(User)
admin.site.register(UserLanguage)
