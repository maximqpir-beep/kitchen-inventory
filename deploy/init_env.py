"""Создать .env с новым секретом; существующий файл не изменяется."""

from pathlib import Path
import os
import secrets

root = Path(__file__).resolve().parents[1]
target = root / ".env"
text = (
    (root / ".env.example")
    .read_text()
    .replace("GENERATE_WITH_INIT_ENV", secrets.token_urlsafe(64))
)
try:
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    os.chmod(target, 0o600)
    print(".env создан. Секрет не выводится.")
except FileExistsError:
    print(".env уже существует — содержимое сохранено.")
