import pymysql
from contextlib import contextmanager


def get_dbConn(endpoint, portnum, username, pwd, dbname):
    return pymysql.connect(host=endpoint, port = portnum, user=username,
                           passwd=pwd, database=dbname, connect_timeout=10)


def retrieve_one_row(dbConn, sql, parameters=[]):
    with dbConn.cursor() as dbCursor:
        dbCursor.execute(sql, parameters)
        return dbCursor.fetchone()

def retrieve_all_rows(dbConn, sql, parameters=[]):
    with dbConn.cursor() as dbCursor:
        dbCursor.execute(sql, parameters)
        return list(dbCursor.fetchall())

def perform_action(dbConn, sql, parameters=[]):
    try:
        with dbConn.cursor() as dbCursor:
            dbCursor.execute(sql, parameters)
            modified = dbCursor.rowcount
        dbConn.commit()
        return modified
    except Exception:
        dbConn.rollback()
        raise

@contextmanager
def transaction(dbConn):
    dbConn.begin()
    dbCursor = dbConn.cursor()
    try:
        yield dbCursor
        dbConn.commit()
    except Exception:
        dbConn.rollback()
        raise
    finally:
        dbCursor.close()