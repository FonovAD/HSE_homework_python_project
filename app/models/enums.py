import enum


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    USER = "user"


class OrderStatus(str, enum.Enum):
    CREATED = "created"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
