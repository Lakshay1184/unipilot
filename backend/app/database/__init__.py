try:
    from backend.app.database.session import Base, get_db
except ImportError:
    from app.database.session import Base, get_db

__all__ = ["Base", "get_db"]
