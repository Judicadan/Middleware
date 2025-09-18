from passlib.context import CryptContext
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_secret(secret: str) -> str:
    return _pwd.hash(secret)

def verify_password(plain: str, hashed: str) -> bool:
    return _pwd.verify(plain, hashed)