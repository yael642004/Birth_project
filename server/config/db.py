"""
Single point of configuration for Oracle connection details and for opening 
connections/cursors.

This is our equivalent to server/config/db.js in the example project 
(where a pg Pool reads DATABASE_URL from .env). In our case, instead of a 
single connection string, Oracle works more conveniently with separate variables 
(USER / PASSWORD / DSN), which is how the .env file is structured.

Hardcoded passwords must never be stored here — values always come from environment 
variables (see .env.example for the template). The .env file itself should not be committed to git.
"""

import os
import oracledb
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.environ.get("ORACLE_USER", "concordance_user")
DB_PASSWORD = os.environ.get("ORACLE_PASSWORD", "")
DB_HOST = os.environ.get("ORACLE_HOST", "localhost")
DB_PORT = os.environ.get("ORACLE_PORT", "1521")
DB_SERVICE = os.environ.get("ORACLE_SERVICE", "XE")
DB_DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"


def get_connection():
    """
    Opens a new connection to Oracle. Each HTTP request in the server opens its own handle 
    in the controller (via get_cursor below) and closes it upon completion — there is no single 
    global connection held open between requests, ensuring stability under concurrent requests[cite: 1].
    """
    return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)


class get_cursor:
    """
    Convenient context manager for use within a controller:
        with get_cursor() as (connection, cursor):
            rows = query_service.search_certificates(cursor, ...)
            connection.commit()
    Automatically closes the cursor and connection even if an exception is raised mid-execution[cite: 1].
 """

    def __enter__(self):
        self.connection = get_connection()
        self.cursor = self.connection.cursor()
        return self.connection, self.cursor

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            self.cursor.close()
        finally:
            self.connection.close()
        return False