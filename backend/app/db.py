import time
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import cfg

pg = cfg.database_url.startswith("postgresql")
engine = create_engine(
    cfg.database_url,
    pool_pre_ping=True,
    **(
        {"pool_size": 4, "max_overflow": 4}
        if pg
        else {"connect_args": {"check_same_thread": False, "timeout": 20}}
    ),
)
if not pg:

    @event.listens_for(engine, "connect")
    def sqlite_fk(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def uid():
    return uuid.uuid4().hex


def now():
    return int(time.time())


def pk():
    return Column(String(32), primary_key=True, default=uid)


def fk(table):
    return Column(
        String(32), ForeignKey(table + ".id", ondelete="CASCADE"), index=True, nullable=False
    )


def dep():
    with Session() as db:
        yield db


class User(Base):
    __tablename__ = "accounts"
    id = pk()
    github_id = Column(String(40), unique=True)
    name = Column(String(100), nullable=False)
    token = Column(Text)
    created = Column(Integer, default=now)


class Login(Base):
    __tablename__ = "sessions"
    id = Column(String(64), primary_key=True)
    owner = fk("accounts")
    expires = Column(Integer, index=True)


class OAuth(Base):
    __tablename__ = "oauth_states"
    id = Column(String(64), primary_key=True)
    verifier = Column(String(128))
    expires = Column(Integer)


class Repo(Base):
    __tablename__ = "repos"
    __table_args__ = (UniqueConstraint("owner", "name"),)
    id = pk()
    owner = fk("accounts")
    name = Column(String(160), nullable=False)
    branch = Column(String(256), default="main")
    head = Column(String(64), default="")
    is_demo = Column(Boolean, default=False)
    private = Column(Boolean, default=False)
    updated = Column(Integer, default=now)
    skipped = Column(Integer, default=0)
    encoder = Column(String(50), default="")
    status = Column(String(32), default="indexing")
    error = Column(Text, default="")


class File(Base):
    __tablename__ = "files"
    __table_args__ = (UniqueConstraint("repo", "path"),)
    id = pk()
    repo = fk("repos")
    path = Column(String(512), nullable=False)
    sha = Column(String(64), nullable=False)
    content = Column(Text, nullable=False)
    language = Column(String(32))
    symbols = Column(JSON, default=list)
    dependencies = Column(JSON, default=list)
    findings = Column(JSON, default=list)


class Chunk(Base):
    __tablename__ = "chunks"
    id = pk()
    file = fk("files")
    repo = fk("repos")
    start = Column(Integer, nullable=False)
    end = Column(Integer, nullable=False)
    name = Column(String(512))
    body = Column(Text, nullable=False)
    embedding = Column(Vector(384).with_variant(JSON(), "sqlite"), nullable=False)


class Chat(Base):
    __tablename__ = "chats"
    id = pk()
    repo = fk("repos")
    question = Column(Text)
    answer = Column(Text)
    sources = Column(JSON)
    head = Column(String(64))
    created = Column(Integer, default=now)


class Job(Base):
    __tablename__ = "jobs"
    id = pk()
    repo = fk("repos")
    head = Column(String(64))
    issue = Column(JSON)
    action = Column(String(20))
    status = Column(String(32), default="queued")
    events = Column(JSON, default=list)
    tests = Column(JSON, default=list)
    patch = Column(JSON, default=dict)
    review = Column(Text, default="")
    digest = Column(String(64), default="")
    url = Column(Text, default="")
    created = Column(Integer, default=now)
    updated = Column(Integer, default=now, onupdate=now)
