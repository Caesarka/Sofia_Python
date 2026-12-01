import os
from pathlib import Path
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
# from pathlib import Path

from flask import g, has_request_context

from ..models import Base

BASE_DIR = Path(__file__).resolve().parent.parent
print(f"v2 BASE_DIR: {BASE_DIR}")

# DB_PATH = BASE_DIR / "database.db"
db_path_env = os.getenv("DB_PATH", "database_orm.db")
print(f"v2 DB_PATH env variable: {db_path_env}")

DB_PATH = (BASE_DIR / db_path_env).resolve()
print(f"v2 Resolved DB_PATH: {DB_PATH}")

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"
print(f"v2 Database URL: {DATABASE_URL}")

#DB_PATH = os.getenv("DB_PATH", BASE_DIR / "database.db")
#DATABASE_URL = f"sqlite://{DB_PATH}"
#
engine: Engine = None
session_factory = None

#def get_session() -> Session:    
#    if 'db_session' not in g:
#        if session_factory is None:
#            init_db_if_needed_v2()
#        g.db_session = session_factory()
#    
#    return g.db_session

def get_session() -> Session:
    global engine, session_factory
    if (engine is None) or (session_factory is None):
        print(f"v2 Creating engine with URL: {DATABASE_URL}")
        engine = create_engine(DATABASE_URL)
        session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    db_session = session_factory()
    # Inside a Flask request, remember the session so it is always closed when the
    # request ends (see close_request_sessions), even if a handler forgets to close it.
    if has_request_context():
        g.setdefault("db_sessions", []).append(db_session)
    return db_session

def close_request_sessions(exception=None) -> None:
    """Flask teardown hook: return every DB connection used by the request to the pool."""
    for db_session in g.pop("db_sessions", []):
        db_session.close()

def init_db_if_needed_v2() -> None:
    session = get_session()
    try:
        print("Create tables if not exists...")
        Base.metadata.create_all(engine)
        print("Tables creates succsesfully")
    except ImportError as e:
        print(f"Import error: {e}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        session.close()
