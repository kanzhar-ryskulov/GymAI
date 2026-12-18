from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Client, User
from app.schemas.auth import AccountUpdate, LoginRequest, RegisterRequest, TokenResponse, UserRead
from app.services.auth import TOKEN_TTL_SECONDS, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(status_code=422, detail="A valid email address is required")
    user = User(email=email, password_hash=hash_password(payload.password), role="client", display_name=payload.full_name.strip())
    client = Client(
        full_name=payload.full_name.strip(),
        birth_date=payload.birth_date,
        gender=payload.gender,
        height_cm=payload.height_cm,
        goal=payload.goal,
        level=payload.level,
        days_per_week=payload.days_per_week,
        user=user,
    )
    db.add_all([user, client])
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    return TokenResponse(access_token=create_access_token(user.id, user.role), expires_in=TOKEN_TTL_SECONDS)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_access_token(user.id, user.role), expires_in=TOKEN_TTL_SECONDS)


@router.get("/me", response_model=UserRead)
def read_current_user(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "role": user.role, "registered_at": user.registered_at,
            "full_name": user.client.full_name if user.client else user.display_name or "Администратор",
            "avatar_data": user.avatar_data}


@router.put("/account", response_model=UserRead)
def update_account(payload: AccountUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    full_name = payload.full_name.strip()
    if len(full_name) < 2:
        raise HTTPException(status_code=422, detail="Name must contain at least two characters")
    if payload.new_password:
        if not payload.current_password or not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        user.password_hash = hash_password(payload.new_password)
    user.display_name = full_name
    if user.client:
        user.client.full_name = full_name
    if "avatar_data" in payload.model_fields_set:
        user.avatar_data = payload.avatar_data
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email, "role": user.role, "registered_at": user.registered_at,
            "full_name": user.client.full_name if user.client else user.display_name,
            "avatar_data": user.avatar_data}
