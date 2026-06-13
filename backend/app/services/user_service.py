from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func

from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate, UserChangePassword
from app.core.security import hash_password, verify_password
from app.core.utils import now_utc
from app.services.audit_service import AuditService
from app.models.audit import AuditAction


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)

    async def get_by_id(self, user_id: int) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def authenticate(self, username: str, password: str) -> Optional[User]:
        user = await self.get_by_username(username)
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        return user

    async def list_users(
        self,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None
    ) -> Tuple[int, List[User]]:
        query = select(User)
        conditions = []

        if search:
            search_pattern = f"%{search}%"
            conditions.append(
                or_(
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern),
                    User.full_name.ilike(search_pattern),
                )
            )
        if role:
            conditions.append(User.role == role)
        if is_active is not None:
            conditions.append(User.is_active == is_active)

        if conditions:
            query = query.where(and_(*conditions))

        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.execute(count_query)
        total_count = total.scalar_one()

        query = query.order_by(desc(User.created_at)).offset(skip).limit(limit)
        result = await self.db.execute(query)
        users = result.scalars().all()

        return total_count, list(users)

    async def create(self, data: UserCreate, current_user: User) -> User:
        existing = await self.get_by_username(data.username)
        if existing:
            raise ValueError(f"用户名 {data.username} 已存在")

        existing_email = await self.get_by_email(data.email)
        if existing_email:
            raise ValueError(f"邮箱 {data.email} 已被使用")

        user = User(
            username=data.username,
            email=data.email,
            full_name=data.full_name,
            phone=data.phone,
            department=data.department,
            role=data.role,
            hashed_password=hash_password(data.password),
            is_active=True,
            created_at=now_utc(),
            updated_at=now_utc()
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)

        await self.audit_service.log(
            action=AuditAction.CREATE,
            resource_type="user",
            resource_id=str(user.id),
            description=f"创建用户 {user.username}",
            user=current_user,
            details={"role": data.role.value, "email": data.email}
        )

        return user

    async def update(self, user_id: int, data: UserUpdate, current_user: User) -> Optional[User]:
        user = await self.get_by_id(user_id)
        if not user:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)

        user.updated_at = now_utc()
        await self.db.commit()
        await self.db.refresh(user)

        await self.audit_service.log(
            action=AuditAction.UPDATE,
            resource_type="user",
            resource_id=str(user.id),
            description=f"更新用户 {user.username}",
            user=current_user,
            details={"changes": list(update_data.keys())}
        )

        return user

    async def change_password(self, user_id: int, data: UserChangePassword, current_user: User) -> bool:
        user = await self.get_by_id(user_id)
        if not user:
            return False

        if not verify_password(data.old_password, user.hashed_password):
            raise ValueError("旧密码不正确")

        user.hashed_password = hash_password(data.new_password)
        user.updated_at = now_utc()
        await self.db.commit()

        await self.audit_service.log(
            action=AuditAction.UPDATE,
            resource_type="user",
            resource_id=str(user.id),
            description=f"用户 {user.username} 修改密码",
            user=current_user
        )

        return True

    async def get_approvers(self) -> List[User]:
        result = await self.db.execute(
            select(User).where(
                and_(
                    User.role.in_([UserRole.ADMIN, UserRole.MANAGER]),
                    User.is_active == True
                )
            )
        )
        return list(result.scalars().all())

    async def seed_default_users(self):
        admin = await self.get_by_username("admin")
        if not admin:
            admin = User(
                username="admin",
                email="admin@netcmdb.local",
                full_name="系统管理员",
                role=UserRole.ADMIN,
                hashed_password=hash_password("admin123"),
                is_active=True,
                created_at=now_utc(),
                updated_at=now_utc()
            )
            self.db.add(admin)

        user = await self.get_by_username("user")
        if not user:
            user = User(
                username="user",
                email="user@netcmdb.local",
                full_name="普通用户",
                role=UserRole.ENGINEER,
                hashed_password=hash_password("user123"),
                is_active=True,
                created_at=now_utc(),
                updated_at=now_utc()
            )
            self.db.add(user)

        await self.db.commit()
