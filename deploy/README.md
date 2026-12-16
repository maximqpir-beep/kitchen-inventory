# ПР13 — развертывание

## Docker Desktop (Windows / Git Bash)

Из корня проекта, где compose.yaml:

```bash
py deploy/init_env.py
docker compose up --build -d --wait
docker compose exec web python manage.py createsuperuser
```

Сайт: http://localhost:8080/, API: http://localhost:8080/api/v1/docs/.
Войти можно созданным аккаунтом. Секрет .env создается автоматически и не
попадает в Git. База и медиа — в отдельных named volumes, сохраняются после
`docker compose down`. Не используй `down -v`, если нужны свои данные.

```bash
docker compose ps
docker compose logs --tail=50 web proxy
py deploy/probe.py http://localhost:8080/health/ready/
```

Остановка: `docker compose down`. Обновление: `git pull`, затем снова
`docker compose up --build -d --wait`. Перед обновлением сделай backup.
IMPORT_LEGACY=1 заполняет только пустую базу; существующие записи сохраняются.
Приложение запускается непривилегированным пользователем UID 10001;
прокси — UID 101; у Gunicorn нет опубликованного порта.

Этот compose по умолчанию слушает только loopback и демонстрирует HTTP.
Для публичного VPS нужны свой домен, TLS и изменение параметров окружения.
Контейнерная конфигурация подготовлена; в среде подготовки Docker отсутствует,
поэтому ее запуск не заявлен как выполненный. Реально проверен отдельный
Linux-стенд Nginx + Gunicorn + WhiteNoise с DEBUG=False и локальным TLS.

## Linux / VPS

1. Установи Python 3.12, venv, Nginx и обновления ОС.
2. Создай системного пользователя: `sudo adduser --system --group kitchen`.
3. Размести код в /srv/kitchen-inventory, установи requirements-prod.txt в .venv.
4. Выдели каталоги runtime/ и media/ владельцу kitchen, базу храни в runtime/.
5. В /etc/kitchen-inventory.env (права 600) задай DJANGO_SECRET_KEY,
   DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_DB_PATH,
   DJANGO_MEDIA_ROOT, DJANGO_TRUST_PROXY=1, DJANGO_HTTPS=1.
6. Примени migrate, один раз import_legacy, затем collectstatic и createsuperuser
   под пользователем kitchen. Не публикуй исходные SQLite и .env через Nginx.
7. Установи deploy/kitchen-inventory.service в /etc/systemd/system/, запусти
   `sudo systemctl enable --now kitchen-inventory`.
8. Настрой Nginx: proxy_pass http://127.0.0.1:8000, Host и X-Forwarded-Proto;
   /media/ отдавай отдельным alias. HTTP перенаправляй на HTTPS.
9. Выпусти доверенный сертификат для своего домена (например Let's Encrypt).
   Самоподписанный сертификат подходит только для локального учебного стенда.
10. Сначала разреши SSH в брандмауэре, затем 80/443; 8000 наружу не открывай.
    Пример UFW: `ufw allow OpenSSH`, `ufw allow 'Nginx Full'`, `ufw enable`.
    Эти команды выполняются на целевом VPS администратором, здесь не исполнялись.

## Повторить проверку Linux-стенда

В активированном Linux-окружении с requirements-prod.txt и установленным Nginx:

```bash
python deploy/verify_local.py --nginx /usr/sbin/nginx
```

Скрипт создает временную базу и сертификат localhost, применяет миграции,
собирает статику, запускает Nginx/Gunicorn без root, проверяет HTTPS/API,
останавливает backend, фиксирует отказ, запускает снова и сверяет данные.
Рабочая база не используется. Результаты: reports/PR13/verification/verification.json.
Для скриншотов дополнительно установи Playwright и Chromium, затем добавь
`--screenshots`. Самоподписанный сертификат явно доверен только этому тесту;
проверка HTTPS в probe.py не отключается. После проверки процессы завершаются.

## Проверки и мониторинг

- /health/live/ — процесс отвечает; /health/ready/ — доступна база.
- deploy/probe.py возвращает JSON и ненулевой exit code при отказе.
- Логи Gunicorn/Nginx содержат путь, статус и время без паролей и токенов.
- systemd и compose настроены на перезапуск процесса при отказе.
- `python manage.py check --deploy --settings=config.settings_production`.
- `python deploy/backup.py --source runtime/db.sqlite3 --directory backups`.
- Backup медиа: отдельно архивируй media/. Для восстановления останови приложение,
  сохрани копию текущей базы, замени ее снимком, проверь владельца и запусти снова.

SQLite подходит этому учебному односерверному приложению. Для нескольких
серверов и высокой нагрузки потребуются PostgreSQL, общее хранилище медиа,
общий cache для throttling и отдельный контроль резервных копий.
