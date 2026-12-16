from pydantic import BaseModel, Field


class DashboardSummaryRead(BaseModel):
    active_clients: int
    active_memberships: int
    monthly_revenue: float
    average_visits: float
    new_clients: int
    renewals: int


class ChurnRiskRead(BaseModel):
    client_id: int
    full_name: str
    email: str
    churn_probability: float = Field(ge=0, le=1)
