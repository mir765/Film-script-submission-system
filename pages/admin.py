from django.contrib import admin
from django.conf import settings
from .models import SearchContent
from .models import CertificationCategory 

admin.site.register(SearchContent)
admin.site.register(CertificationCategory)
admin.site.site_header = f"{settings.SITE_NAME} Admin"
admin.site.site_title = settings.SITE_SHORT_NAME
admin.site.index_title = "Welcome to Admin Dashboard"

