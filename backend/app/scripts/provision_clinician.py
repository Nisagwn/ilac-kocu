"""Create a verified clinician after an administrator confirms credentials offline.

Run from the backend directory with:
    python -m app.scripts.provision_clinician
"""

from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Clinician, Role, User
from app.security import hash_password


def main() -> int:
    print("Hekim hesabı oluşturma")
    print("Devam etmeden önce hekim kimliğini kurum dışı/bağımsız bir kanaldan doğrulayın.")
    email = input("E-posta: ").strip().lower()
    try:
        email = str(TypeAdapter(EmailStr).validate_python(email))
    except ValidationError:
        print("Geçerli bir e-posta adresi girin.")
        return 2
    if email.endswith("@demo.local"):
        print("@demo.local adresleri yalnızca sentetik demo hesapları içindir ve doğrulanamaz.")
        return 2

    full_name = input("Ad soyad: ").strip()
    if not 2 <= len(full_name) <= 120:
        print("Ad soyad 2–120 karakter olmalı.")
        return 2
    title = input("Unvan (boş bırakılabilir): ").strip() or None
    institution = input("Kurum (boş bırakılabilir): ").strip() or None
    password = getpass("Parola (en az 8 karakter): ")
    confirmation = getpass("Parola tekrar: ")
    if password != confirmation or len(password) < 8 or len(password.encode("utf-8")) > 72:
        print("Parolalar eşleşmeli; parola 8 karakterden uzun ve en çok 72 UTF-8 bayt olmalı.")
        return 2

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            print("Bu e-posta zaten kayıtlı.")
            return 2
        user = User(email=email, password_hash=hash_password(password), full_name=full_name, role=Role.clinician)
        db.add(user)
        db.flush()
        db.add(Clinician(user_id=user.id, title=title, institution=institution, is_verified=True))
        db.commit()
    print(f"Doğrulanmış hekim hesabı oluşturuldu: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
