from django.apps import AppConfig


class CoachesConfig(AppConfig):
    name = 'apps.coaches'

    def ready(self):
        import apps.coaches.signals
