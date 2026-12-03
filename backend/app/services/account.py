"""Account lifecycle helpers shared across profile and admin endpoints."""
from sqlalchemy.orm import Session

from app.db.models import Property, User, UserRole


def delete_user_account(db: Session, user: User) -> None:
    """Permanently delete a user and any owned properties blocking user deletion."""
    # Properties reference users.id with ON DELETE RESTRICT, so remove owned listings first.
    owned_properties = db.query(Property).filter(Property.owner_id == user.id).all()
    for prop in owned_properties:
        db.delete(prop)
    if owned_properties:
        db.flush()

    db.query(UserRole).filter(UserRole.user_id == user.id).delete(synchronize_session=False)
    db.delete(user)

