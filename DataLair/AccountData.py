from sqlalchemy.orm import Session

from DataLair.models.Account import Account
from DataLair.passwords import hash_password, verify_password


class AccountRepository:
    """Account passwords are hashed before they touch the database."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        *,
        user_id: int,
        server: str,
        platform: str,
        password: str,
        login_number: str,
        account_type: str,
    ) -> dict:
        account = Account(
            UserID=user_id,
            Server=server,
            Platform=platform,
            Password=hash_password(password),
            LoginNumber=login_number,
            AccountType=account_type,
        )
        self.session.add(account)
        self.session.commit()
        self.session.refresh(account)
        return self.public_view(account)

    def list_for_user(self, user_id: int) -> list[dict]:
        rows = (
            self.session.query(Account)
            .filter(Account.UserID == user_id)
            .order_by(Account.AccountID.asc())
            .all()
        )
        return [self.public_view(row) for row in rows]

    def verify(self, account_id: int, password: str) -> bool:
        account = self.session.query(Account).filter(Account.AccountID == account_id).first()
        if account is None:
            return False
        return verify_password(password, account.Password)

    @staticmethod
    def public_view(account: Account) -> dict:
        return {
            "account_id": account.AccountID,
            "user_id": account.UserID,
            "server": account.Server,
            "platform": account.Platform,
            "login_number": account.LoginNumber,
            "account_type": account.AccountType,
            "is_active": account.IsActive,
        }
