from fastapi import HTTPException, status, Depends

from app.core.auth import get_current_user
from app.models.user import User, UserRole


def require_roles(*roles: UserRole):
    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {[r.value for r in roles]}",
            )
        return current_user
    return checker


def require_any_it_role():
    return require_roles(
        UserRole.IT_CONTENT_OWNER,
        UserRole.IT_OPERATIONS_LEAD,
        UserRole.IT_SUPPORT_AGENT,
        UserRole.IT_OPERATIONS_MANAGER,
        UserRole.IT_PLATFORM_ENGINEER,
    )


# Convenience role checkers
require_user = require_roles(
    UserRole.USER,
    UserRole.IT_CONTENT_OWNER,
    UserRole.IT_OPERATIONS_LEAD,
    UserRole.IT_SUPPORT_AGENT,
    UserRole.IT_OPERATIONS_MANAGER,
    UserRole.IT_PLATFORM_ENGINEER,
)

require_content_owner = require_roles(
    UserRole.IT_CONTENT_OWNER,
    UserRole.IT_OPERATIONS_LEAD,
    UserRole.IT_PLATFORM_ENGINEER,
)

require_ops_lead = require_roles(
    UserRole.IT_OPERATIONS_LEAD,
    UserRole.IT_PLATFORM_ENGINEER,
)

require_support_agent = require_roles(
    UserRole.IT_SUPPORT_AGENT,
    UserRole.IT_OPERATIONS_LEAD,
    UserRole.IT_OPERATIONS_MANAGER,
    UserRole.IT_PLATFORM_ENGINEER,
)

require_ops_manager = require_roles(
    UserRole.IT_OPERATIONS_MANAGER,
    UserRole.IT_PLATFORM_ENGINEER,
)

require_platform_engineer = require_roles(UserRole.IT_PLATFORM_ENGINEER)
