# If mysqlclient is hard to install on Windows, `pip install pymysql` and it will be used instead.
try:
    import MySQLdb  # noqa: F401  (mysqlclient)
except ImportError:
    try:
        import pymysql

        pymysql.version_info = (2, 2, 1, "final", 0)  # satisfy Django's mysqlclient version check
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
