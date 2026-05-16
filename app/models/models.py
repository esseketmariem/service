from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Float, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


class Employee(Base):
    """Employé travaillant sur les tickets"""
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    team = Column(String, nullable=False)  # frontend, backend, database
    role = Column(String)  # developer, senior, lead
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    assigned_subtasks = relationship("SubTask", back_populates="assigned_to_employee")


class BusinessTicket(Base):
    """Ticket métier original"""
    __tablename__ = "business_tickets"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")
    completion_percentage = Column(Float, default=0.0)
    
    # Relations
    analyzed_ticket = relationship("AnalyzedTicket", back_populates="business_ticket", uselist=False)
    tracking_history = relationship("TrackingHistory", back_populates="business_ticket")


class AnalyzedTicket(Base):
    """Ticket analysé par l'IA"""
    __tablename__ = "analyzed_tickets"

    id = Column(Integer, primary_key=True, index=True)
    business_ticket_id = Column(Integer, ForeignKey('business_tickets.id'), nullable=False)
    summary = Column(Text, nullable=False)
    impacted_systems = Column(JSON, nullable=False)
    analysis_details = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    business_ticket = relationship("BusinessTicket", back_populates="analyzed_ticket")
    system_tickets = relationship("SystemTicket", back_populates="analyzed_ticket")


class SystemTicket(Base):
    """Ticket créé pour un système spécifique"""
    __tablename__ = "system_tickets"

    id = Column(Integer, primary_key=True, index=True)
    analyzed_ticket_id = Column(Integer, ForeignKey('analyzed_tickets.id'), nullable=False)
    system_type = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    technical_details = Column(JSON)
    status = Column(String, default="created")
    completion_percentage = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime, nullable=True)
    
    # Relations
    analyzed_ticket = relationship("AnalyzedTicket", back_populates="system_tickets")
    subtasks = relationship("SubTask", back_populates="system_ticket", cascade="all, delete-orphan")


class SubTask(Base):
    """Sous-tâche assignée à un employé"""
    __tablename__ = "subtasks"

    id = Column(Integer, primary_key=True, index=True)
    system_ticket_id = Column(Integer, ForeignKey('system_tickets.id'), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text)
    assigned_to = Column(Integer, ForeignKey('employees.id'), nullable=True)
    status = Column(String, default="todo")  # todo, in_progress, blocked, done
    weight = Column(Float, default=1.0)  # Poids pour le calcul du pourcentage
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    estimated_hours = Column(Float, nullable=True)
    actual_hours = Column(Float, nullable=True)
    
    # Relations
    system_ticket = relationship("SystemTicket", back_populates="subtasks")
    assigned_to_employee = relationship("Employee", back_populates="assigned_subtasks")
    problems = relationship("Problem", back_populates="subtask", cascade="all, delete-orphan")
    status_changes = relationship("SubTaskStatusChange", back_populates="subtask")


class SubTaskStatusChange(Base):
    """Historique des changements de statut des sous-tâches"""
    __tablename__ = "subtask_status_changes"

    id = Column(Integer, primary_key=True, index=True)
    subtask_id = Column(Integer, ForeignKey('subtasks.id'), nullable=False)
    old_status = Column(String)
    new_status = Column(String, nullable=False)
    changed_by = Column(Integer, ForeignKey('employees.id'))
    changed_at = Column(DateTime, default=datetime.utcnow)
    comment = Column(Text, nullable=True)
    
    # Relations
    subtask = relationship("SubTask", back_populates="status_changes")


class Problem(Base):
    """Problème rencontré par un employé sur une sous-tâche"""
    __tablename__ = "problems"

    id = Column(Integer, primary_key=True, index=True)
    subtask_id = Column(Integer, ForeignKey('subtasks.id'), nullable=False)
    reported_by = Column(Integer, ForeignKey('employees.id'), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String, default="medium")  # low, medium, high, critical
    status = Column(String, default="open")  # open, analyzing, resolved
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
    
    # Relations
    subtask = relationship("SubTask", back_populates="problems")
    ai_solutions = relationship("AISolution", back_populates="problem", cascade="all, delete-orphan")


class AISolution(Base):
    """Solution proposée par l'IA pour un problème"""
    __tablename__ = "ai_solutions"

    id = Column(Integer, primary_key=True, index=True)
    problem_id = Column(Integer, ForeignKey('problems.id'), nullable=False)
    solution_text = Column(Text, nullable=False)
    confidence_score = Column(Float)  # Score de confiance de la solution
    proposed_at = Column(DateTime, default=datetime.utcnow)
    accepted = Column(Boolean, default=False)
    feedback = Column(Text, nullable=True)
    
    # Relations
    problem = relationship("Problem", back_populates="ai_solutions")


class TrackingHistory(Base):
    """Historique du suivi de progression du ticket"""
    __tablename__ = "tracking_history"

    id = Column(Integer, primary_key=True, index=True)
    business_ticket_id = Column(Integer, ForeignKey('business_tickets.id'), nullable=False)
    completion_percentage = Column(Float, nullable=False)
    status = Column(String, nullable=False)
    details = Column(JSON)  # Détails de la progression par système
    recorded_at = Column(DateTime, default=datetime.utcnow)
    recorded_by = Column(String)  # system, employee_id, business_analyst
    
    # Relations
    business_ticket = relationship("BusinessTicket", back_populates="tracking_history")
