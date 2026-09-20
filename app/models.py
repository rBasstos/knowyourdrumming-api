from sqlalchemy import Column, Integer, String, Float, Boolean
from app.database import Base


class Referencia(Base):
    __tablename__ = "referencias"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    titulo = Column(String, nullable=False)
    bpm = Column(Float, nullable=False)
    compasso = Column(String, default="4/4")
    dificuldade = Column(String)
    
    caminho_midi = Column(String, nullable=False)
    caminho_audio = Column(String, nullable=False)
    
    ativo = Column(Boolean, default=True)