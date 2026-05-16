from sqlalchemy.orm import Session
from datetime import datetime
from typing import Dict, List, Any
from models import (
    BusinessTicket, SystemTicket, SubTask, Employee,
    TrackingHistory, SubTaskStatusChange
)


class ProgressTracker:
    """Service de calcul et suivi de la progression des tickets"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def calculate_subtask_completion(self, subtask: SubTask) -> float:
        """
        Calcule le pourcentage de complétion d'une sous-tâche
        
        Returns:
            0.0 si todo/blocked, 100.0 si done, 50.0 si in_progress
        """
        status_weights = {
            "todo": 0.0,
            "in_progress": 50.0,
            "blocked": 0.0,
            "done": 100.0
        }
        return status_weights.get(subtask.status, 0.0)
    
    def calculate_system_ticket_completion(self, system_ticket: SystemTicket) -> float:
        """
        Calcule le pourcentage de complétion d'un ticket système
        basé sur ses sous-tâches
        
        Returns:
            Pourcentage de complétion (0-100)
        """
        subtasks = system_ticket.subtasks
        
        if not subtasks:
            return 0.0
        
        # Calcul pondéré
        total_weight = sum(st.weight for st in subtasks)
        
        if total_weight == 0:
            return 0.0
        
        weighted_completion = sum(
            self.calculate_subtask_completion(st) * st.weight 
            for st in subtasks
        )
        
        return round(weighted_completion / total_weight, 2)
    
    def calculate_ticket_completion(self, business_ticket_id: int) -> Dict[str, Any]:
        """
        Calcule le pourcentage de complétion global d'un ticket métier
        
        Returns:
            Dictionnaire avec les détails de progression
        """
        business_ticket = self.db.query(BusinessTicket).filter(
            BusinessTicket.id == business_ticket_id
        ).first()
        
        if not business_ticket or not business_ticket.analyzed_ticket:
            return {
                "completion_percentage": 0.0,
                "systems": {},
                "message": "Ticket non trouvé ou non analysé"
            }
        
        analyzed_ticket = business_ticket.analyzed_ticket
        system_tickets = analyzed_ticket.system_tickets
        
        if not system_tickets:
            return {
                "completion_percentage": 0.0,
                "systems": {},
                "message": "Aucun ticket système créé"
            }
        
        # Calcul par système
        systems_progress = {}
        total_completion = 0.0
        
        for system_ticket in system_tickets:
            system_completion = self.calculate_system_ticket_completion(system_ticket)
            
            # Mise à jour du pourcentage du ticket système
            system_ticket.completion_percentage = system_completion
            
            systems_progress[system_ticket.system_type] = {
                "completion": system_completion,
                "ticket_id": system_ticket.id,
                "subtasks_count": len(system_ticket.subtasks),
                "subtasks_done": len([st for st in system_ticket.subtasks if st.status == "done"]),
                "subtasks_in_progress": len([st for st in system_ticket.subtasks if st.status == "in_progress"]),
                "subtasks_blocked": len([st for st in system_ticket.subtasks if st.status == "blocked"])
            }
            
            total_completion += system_completion
        
        # Moyenne globale
        global_completion = round(total_completion / len(system_tickets), 2)
        
        # Mise à jour du ticket métier
        business_ticket.completion_percentage = global_completion
        
        # Déterminer le statut
        if global_completion == 0:
            business_ticket.status = "not_started"
        elif global_completion == 100:
            business_ticket.status = "completed"
        elif any(st.status == "blocked" for system_ticket in system_tickets for st in system_ticket.subtasks):
            business_ticket.status = "blocked"
        else:
            business_ticket.status = "in_progress"
        
        self.db.commit()
        
        return {
            "completion_percentage": global_completion,
            "status": business_ticket.status,
            "systems": systems_progress,
            "total_systems": len(system_tickets),
            "message": f"Ticket complété à {global_completion}%"
        }
    
    def update_subtask_status(
        self, 
        subtask_id: int, 
        new_status: str, 
        employee_id: int,
        comment: str = None
    ) -> Dict[str, Any]:
        """
        Met à jour le statut d'une sous-tâche et recalcule les pourcentages
        
        Args:
            subtask_id: ID de la sous-tâche
            new_status: Nouveau statut (todo, in_progress, blocked, done)
            employee_id: ID de l'employé qui fait le changement
            comment: Commentaire optionnel
            
        Returns:
            Résultat de la mise à jour avec les nouveaux pourcentages
        """
        subtask = self.db.query(SubTask).filter(SubTask.id == subtask_id).first()
        
        if not subtask:
            return {
                "success": False,
                "message": "Sous-tâche non trouvée"
            }
        
        old_status = subtask.status
        
        # Enregistrer le changement de statut
        status_change = SubTaskStatusChange(
            subtask_id=subtask_id,
            old_status=old_status,
            new_status=new_status,
            changed_by=employee_id,
            comment=comment
        )
        self.db.add(status_change)
        
        # Mettre à jour le statut
        subtask.status = new_status
        
        # Mettre à jour les timestamps
        if new_status == "in_progress" and not subtask.started_at:
            subtask.started_at = datetime.utcnow()
        elif new_status == "done":
            subtask.completed_at = datetime.utcnow()
        
        self.db.commit()
        
        # Recalculer les pourcentages
        system_ticket = subtask.system_ticket
        business_ticket_id = system_ticket.analyzed_ticket.business_ticket_id
        
        progress = self.calculate_ticket_completion(business_ticket_id)
        
        # Enregistrer dans l'historique
        self._record_tracking_history(business_ticket_id, progress, employee_id)
        
        return {
            "success": True,
            "subtask_id": subtask_id,
            "old_status": old_status,
            "new_status": new_status,
            "system_ticket_completion": system_ticket.completion_percentage,
            "global_completion": progress["completion_percentage"],
            "message": f"Statut mis à jour: {old_status} → {new_status}"
        }
    
    def _record_tracking_history(
        self, 
        business_ticket_id: int, 
        progress: Dict[str, Any],
        recorded_by: int = None
    ):
        """Enregistre l'historique de suivi"""
        history = TrackingHistory(
            business_ticket_id=business_ticket_id,
            completion_percentage=progress["completion_percentage"],
            status=progress["status"],
            details=progress["systems"],
            recorded_by=f"employee_{recorded_by}" if recorded_by else "system"
        )
        self.db.add(history)
        self.db.commit()
    
    def get_employee_tasks(self, employee_id: int) -> Dict[str, Any]:
        """
        Récupère toutes les tâches d'un employé avec leur progression
        
        Returns:
            Liste des tâches avec détails
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return {
                "success": False,
                "message": "Employé non trouvé"
            }
        
        subtasks = employee.assigned_subtasks
        
        tasks_summary = {
            "employee": {
                "id": employee.id,
                "name": employee.name,
                "email": employee.email,
                "team": employee.team
            },
            "statistics": {
                "total_tasks": len(subtasks),
                "todo": len([st for st in subtasks if st.status == "todo"]),
                "in_progress": len([st for st in subtasks if st.status == "in_progress"]),
                "blocked": len([st for st in subtasks if st.status == "blocked"]),
                "done": len([st for st in subtasks if st.status == "done"])
            },
            "tasks": []
        }
        
        for subtask in subtasks:
            system_ticket = subtask.system_ticket
            business_ticket_id = system_ticket.analyzed_ticket.business_ticket_id
            
            tasks_summary["tasks"].append({
                "subtask_id": subtask.id,
                "title": subtask.title,
                "status": subtask.status,
                "system_type": system_ticket.system_type,
                "business_ticket_id": business_ticket_id,
                "created_at": subtask.created_at.isoformat(),
                "started_at": subtask.started_at.isoformat() if subtask.started_at else None,
                "completed_at": subtask.completed_at.isoformat() if subtask.completed_at else None,
                "has_problems": len(subtask.problems) > 0
            })
        
        return tasks_summary
    
    def get_ticket_timeline(self, business_ticket_id: int) -> List[Dict[str, Any]]:
        """
        Récupère la timeline complète d'un ticket
        
        Returns:
            Liste chronologique des événements
        """
        history = self.db.query(TrackingHistory).filter(
            TrackingHistory.business_ticket_id == business_ticket_id
        ).order_by(TrackingHistory.recorded_at).all()
        
        timeline = []
        for record in history:
            timeline.append({
                "timestamp": record.recorded_at.isoformat(),
                "completion": record.completion_percentage,
                "status": record.status,
                "details": record.details,
                "recorded_by": record.recorded_by
            })
        
        return timeline
