from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


class Database:
    def __init__(self, url: str):
        args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine = create_engine(url, connect_args=args, future=True)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)

    def create_all(self):
        from . import models  # noqa: F401  (register tables)
        Base.metadata.create_all(self.engine)

    def session(self):
        s = self.Session()
        try:
            yield s
        finally:
            s.close()
