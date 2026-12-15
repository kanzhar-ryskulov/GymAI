from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, require_admin
from app.models import Client, Task, User
from app.schemas.gym import TaskCreate, TaskRead

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/me", response_model=list[TaskRead])
def list_my_tasks(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.client_id == client.id).order_by(Task.week_start.desc(), Task.id).all()


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.get(Client, payload.client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    task = Task(**payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/{task_id}/complete", response_model=TaskRead)
def complete_task(task_id: int, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None or task.client_id != client.id:
        raise HTTPException(status_code=404, detail="Task not found")
    if not task.completed:
        task.completed = True
        task.completed_at = datetime.now()
        db.commit()
        db.refresh(task)
    return task
