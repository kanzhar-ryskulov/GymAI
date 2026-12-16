from pydantic import BaseModel


class DashboardSummaryRead(BaseModel):
    active_clients: int
    active_memberships: int
    monthly_revenue: float
    average_visits: float
    new_clients: int
    renewals: int
