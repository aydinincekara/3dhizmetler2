"""Panel parolası için hash üretir. Çıktıyı .env'e yapıştırın."""
import getpass
from auth import hash_password

pw = getpass.getpass("Yeni panel parolası: ")
pw2 = getpass.getpass("Tekrar: ")
if pw != pw2:
    raise SystemExit("Parolalar eşleşmedi.")
if len(pw) < 8:
    raise SystemExit("Parola en az 8 karakter olmalı.")
print("\n.env dosyanıza ekleyin:\n")
print(f"PANEL_PASSWORD_HASH={hash_password(pw)}")
