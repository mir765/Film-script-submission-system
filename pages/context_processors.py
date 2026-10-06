from django.conf import settings


# Global site branding variables for templates
def site_branding(request):
    return {
        "site_name": settings.SITE_NAME,
        "site_short_name": settings.SITE_SHORT_NAME,
    }
