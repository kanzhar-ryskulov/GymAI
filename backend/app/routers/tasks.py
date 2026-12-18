from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, require_admin
from app.models import Client, PersonalTask, Program, Task, User
from app.schemas.gym import PersonalTaskCreate, PersonalTaskRead, PersonalTaskUpdate, TaskCreate, TaskRead

router = APIRouter(prefix="/tasks", tags=["tasks"])
client_router = APIRouter(prefix="/client", tags=["client tasks"])


@router.get("/me", response_model=list[TaskRead])
def list_my_tasks(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.client_id == client.id).order_by(Task.week_start.desc(), Task.id).all()


@client_router.get("/tasks", response_model=list[TaskRead])
def list_current_week_tasks(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    return (
        db.query(Task)
        .filter(Task.client_id == client.id, Task.week_start == week_start)
        .order_by(Task.id)
        .all()
    )


@client_router.get("/personal-tasks", response_model=list[PersonalTaskRead])
def list_personal_tasks(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return (
        db.query(PersonalTask)
        .filter(PersonalTask.client_id == client.id)
        .order_by(PersonalTask.is_completed, PersonalTask.due_date.is_(None), PersonalTask.due_date, PersonalTask.id)
        .all()
    )


@client_router.post("/personal-tasks", response_model=PersonalTaskRead, status_code=status.HTTP_201_CREATED)
def create_personal_task(payload: PersonalTaskCreate, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    task = PersonalTask(client_id=client.id, **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@client_router.patch("/personal-tasks/{task_id}", response_model=PersonalTaskRead)
def update_personal_task(task_id: int, payload: PersonalTaskUpdate, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    task = db.get(PersonalTask, task_id)
    if task is None or task.client_id != client.id:
        raise HTTPException(status_code=404, detail="Task not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    if "is_completed" in payload.model_fields_set:
        task.completed_at = datetime.now() if task.is_completed else None
    db.commit()
    db.refresh(task)
    return task


@client_router.delete("/personal-tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_personal_task(task_id: int, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    task = db.get(PersonalTask, task_id)
    if task is None or task.client_id != client.id:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    program = db.get(Program, payload.program_id)
    if db.get(Client, payload.client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    if program is None or program.client_id != payload.client_id:
        raise HTTPException(status_code=404, detail="Program not found for this client")
    values = payload.model_dump()
    values["title"] = payload.title or payload.description[:160]
    task = Task(**values)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/{task_id}/complete", response_model=TaskRead)
@client_router.patch("/tasks/{task_id}/complete", response_model=TaskRead)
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
