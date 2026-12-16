from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models import User
from app.schemas.forecast import ForecastRead
from app.services.forecast import build_forecast

router = APIRouter(prefix="/admin/analytics", tags=["admin analytics"])


@router.get("/forecast", response_model=ForecastRead)
def read_analytics_forecast(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        return build_forecast(db)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Could not save the forecast artifact") from exc
