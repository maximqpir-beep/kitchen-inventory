"""Согласованный снимок SQLite через штатный backup API."""

import argparse
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sqlite3
import os


def backup(source, directory):
    source = Path(source).resolve()
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (
        "inventory-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".sqlite3"
    )
    # Создаем закрытый файл до записи содержимого базы.
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    with closing(
        sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
    ) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Проверка резервной копии не пройдена.")
    os.chmod(target, 0o600)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="db.sqlite3")
    parser.add_argument("--directory", default="backups")
    args = parser.parse_args()
    print(backup(args.source, args.directory))
