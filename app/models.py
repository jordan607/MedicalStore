from sqlalchemy import Column, Integer, String, Date, ForeignKey, Float
from sqlalchemy.orm import relationship
from app.database import Base

class Person(Base):
    __tablename__ = "persons"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    relation = Column(String)

    consultations = relationship("Consultation", back_populates="person")
    bills = relationship("Bill", back_populates="person")


class Consultation(Base):
    __tablename__ = "consultations"

    id = Column(Integer, primary_key=True)
    person_id = Column(Integer, ForeignKey("persons.id"))
    date = Column(String)
    hospital = Column(String)
    doctor = Column(String)
    disease = Column(String)
    notes = Column(String)
    file_path = Column(String)

    person = relationship("Person", back_populates="consultations")


class Bill(Base):
    __tablename__ = "bills"

    id = Column(Integer, primary_key=True)
    person_id = Column(Integer, ForeignKey("persons.id"))
    date = Column(String)
    disease = Column(String)
    amount = Column(Float)
    file_path = Column(String)

    person = relationship("Person", back_populates="bills")