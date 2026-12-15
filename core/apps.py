from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Core"

    def ready(self):
        from .forms_style import install

        install()
        _allow_xampp_mariadb()


def _allow_xampp_mariadb():
    """XAMPP (8.2.x) ships MariaDB 10.4, but Django 5.2 asks for 10.5+.
    Django 5.0 still supported 10.4 and nothing this project uses needs 10.5, so accept 10.4 for local use."""
    from django.conf import settings

    if "mysql" not in settings.DATABASES["default"]["ENGINE"]:
        return
    from django.db.backends.mysql.features import DatabaseFeatures

    DatabaseFeatures.minimum_database_version = property(
        lambda self: (10, 4) if self.connection.mysql_is_mariadb else (8, 0, 11)
    )
    # INSERT ... RETURNING only exists from MariaDB 10.5 (Django 5.0 had this same check).
    DatabaseFeatures.can_return_columns_from_insert = property(
        lambda self: self.connection.mysql_is_mariadb and self.connection.mysql_version >= (10, 5)
    )
