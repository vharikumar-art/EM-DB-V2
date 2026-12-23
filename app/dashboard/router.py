from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import CurrentUser, get_current_user, require_admin
from app.core.exceptions import ForbiddenException
from . import service
from app.dashboard.roles import is_admin_dashboard_role, is_super_admin_role
from app.dashboard.schema import DashboardQuery, DateRangePreset
from app.employees.service import get_employee_by_user_id
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _dashboard_query(
    preset: DateRangePreset = Query(default=DateRangePreset.LAST_7_DAYS),
    startDate: date | None = Query(default=None),
    endDate: date | None = Query(default=None),
) -> DashboardQuery:
    return DashboardQuery(preset=preset, startDate=startDate, endDate=endDate)


@router.get("/employee", response_model=ApiResponse)
async def employee_dashboard(
    employeeId: str | None = Query(default=None),
    query: DashboardQuery = Depends(_dashboard_query),
    current_user: CurrentUser = Depends(get_current_user),
):
    if is_admin_dashboard_role(current_user.role):
        if not employeeId:
            from app.core.exceptions import BadRequestException
            raise BadRequestException("Admins must provide employeeId to view an employee dashboard, or use /dashboard/admin")
        target_employee_id = employeeId
    else:
        employee = await get_employee_by_user_id(current_user.user_id)
        target_employee_id = employee["id"]

    # Get current user details
    from app.database.mongodb import get_collection
    users = get_collection("users")
    from bson import ObjectId
    user_doc = await users.find_one({"_id": ObjectId(current_user.user_id)})

    user_info = {
        "userId": current_user.user_id,
        "email": user_doc.get("email", "N/A") if user_doc else "N/A",
        "name": user_doc.get("name", "Unknown") if user_doc else "Unknown",
        "role": current_user.role,
        "loginTime": datetime.now(timezone.utc).isoformat(),
    }

    data = await service.get_employee_dashboard(target_employee_id, query)
    data["currentUser"] = user_info
    return ApiResponse(message="Employee dashboard fetched", data=data)


@router.get("/admin", response_model=ApiResponse, dependencies=[Depends(require_admin)])
async def admin_dashboard(
    query: DashboardQuery = Depends(_dashboard_query),
    branch: str | None = Query(default=None),
    current_user: CurrentUser = Depends(get_current_user),
):
    # Get current admin user details
    from app.database.mongodb import get_collection
    users = get_collection("users")
    from bson import ObjectId
    user_doc = await users.find_one({"_id": ObjectId(current_user.user_id)})

    user_info = {
        "userId": current_user.user_id,
        "email": user_doc.get("email", "N/A") if user_doc else "N/A",
        "name": user_doc.get("name", "Unknown") if user_doc else "Unknown",
        "role": current_user.role,
        "loginTime": datetime.now(timezone.utc).isoformat(),
    }

    # Route based on role
    if is_super_admin_role(current_user.role):
        # Super admins can view either global totals or one current branch.
        data = await service.get_admin_dashboard(query, branch=branch)
    elif is_admin_dashboard_role(current_user.role):
        if branch and branch.strip():
            from app.core.exceptions import ForbiddenException
            raise ForbiddenException("Branch filtering is only available to super admins")
        # Scoped admin dashboard for admin (own uploads + assigned employees)
        data = await service.get_admin_scoped_dashboard(current_user.user_id, query)
    else:
        # Fallback (should not happen due to require_admin dependency)
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("User role not authorized for admin dashboard")

    data["currentUser"] = user_info
    return ApiResponse(message="Admin dashboard fetched", data=data)


@router.get("/dropdown-options", response_model=ApiResponse, dependencies=[Depends(require_admin)])
async def get_dropdown_options(current_user: CurrentUser = Depends(get_current_user)):
    """Get dropdown options for admins: employees, profiles, campaigns, and admin users."""
    data = await service.get_dropdown_options(current_user=current_user)
    return ApiResponse(message="Dropdown options fetched", data=data)


@router.get("/upload-history", response_model=ApiResponse, dependencies=[Depends(require_admin)])
async def upload_history(
    query: DashboardQuery = Depends(_dashboard_query),
    employeeId: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=500),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Get paginated upload history for all (or a specific) active employee."""
    if branch and branch.strip() and not is_super_admin_role(current_user.role):
        raise ForbiddenException("Branch filtering is only available to super admins")
    data = await service.get_upload_history(
        query,
        employee_id=employeeId,
        page=page,
        page_size=page_size,
        current_user=current_user,
        branch=branch,
    )
    return ApiResponse(message="Upload history fetched", data=data)
