from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from config import DATA_DIR

# إعداد قاعدة البيانات SQLite
DATABASE_URL = f"sqlite:///{DATA_DIR / 'leads.db'}"

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Lead(Base):
    """نموذج العميل المحتمل"""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String, unique=True, index=True, nullable=False)  # لمنع التكرار
    name = Column(String, nullable=True)
    title = Column(String, nullable=True)
    company = Column(String, nullable=True)
    location = Column(String, nullable=True)
    email = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Lead(name='{self.name}', title='{self.title}', company='{self.company}')>"

# إنشاء الجداول
Base.metadata.create_all(bind=engine)

def get_db():
    """مولد جلسات قاعدة البيانات"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
