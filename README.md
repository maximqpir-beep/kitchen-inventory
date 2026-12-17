# Кухонный учет — ЭФБО-12-24

## Первый запуск (Windows / Git Bash)

Открой терминал в папке с manage.py. Нужен Python 3.10+.

```bash
py -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
./.venv/Scripts/python.exe manage.py migrate
./.venv/Scripts/python.exe manage.py bootstrap_movement_roles
./.venv/Scripts/python.exe manage.py import_legacy
./.venv/Scripts/python.exe manage.py createsuperuser
./.venv/Scripts/python.exe manage.py runserver
```

Открой http://127.0.0.1:8000/. На Linux/macOS используй `python3` и `.venv/bin/python`.
Импорт нужен один раз в пустую базу. Если база заполнена, команда безопасно откажет.
Для обновления существующей базы с ПР11/ПР13 см. порядок ниже.
Для обычного следующего запуска достаточно `manage.py runserver`.

## Папки

| Где | Что находится |
|---|---|
| apps/items/ | Модели предметов и справочников, формы, каталог, Admin |
| apps/movements/ | Модель перемещения, формы, выполнение и отмена, Admin |
| apps/homepage/ | Главная, помещения, статистика, CSS/JS/изображения |
| apps/accounts/ | Регистрация, вход, профиль, смена и восстановление пароля |
| config/ | Настройки Django, корневые URL и общие ORM-запросы |
| templates/ | Общие шаблоны, навигация, поля форм, ошибки |
| tests/ | Тесты ORM, Admin, форм и сайта |
| docs/ | Подробное руководство, ORM-запросы, объяснения для защиты |
| reports/PR9/, PR10/, PR11/ | Отчет каждой практики и ее скриншоты |
| legacy/ | Старая консоль, JSON, SQL ПР7 и отдельные версии ПР2/ПР3 |

Текущая рабочая база — db.sqlite3 (создается migrate, в Git не хранится).
Исходник ПР7 для импорта — legacy/data/inventory.sqlite. Фото сохраняются в media/.
Перенос папок не меняет метки моделей, таблицы базы или адреса страниц сайта.

## Проверка

```bash
./.venv/Scripts/python.exe manage.py check
./.venv/Scripts/python.exe manage.py makemigrations --check --dry-run
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe -m flake8 . --extend-exclude=venv
```

Для ветки ПР14 нужно применить входящие в нее миграции.
Подробнее о правилах перемещений и возможностях: [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md).

## ПР13. Представления Django на основе классов

- `HomeView` (`TemplateView`) показывает сводку и дорогие партии.
- `MovementListView` (`ListView`) показывает журнал по 20 строк, сохраняет фильтры в ссылках пагинации и добавляет форму фильтра в контекст.
- `MovementDetailView` (`DetailView`) показывает карточку записи.
- `MovementCreateView` и `MovementUpdateView` используют прежнюю форму, проверки и транзакционный сервис. Отмена сохраняет запись в истории и по-прежнему требует POST и CSRF.
- `DataMixin` задаёт общий заголовок, активный раздел и настройки пагинации.

Проверка: `python manage.py check`, `python -m pytest`, `python -m flake8`.


## ПР14. Пользователи Django

- Регистрация, вход, выход через POST, профиль, смена пароля и восстановление реализованы в `apps/accounts/`.
- Модель `accounts.User` основана на `AbstractUser`. Профиль позволяет изменить имя, фамилию и почту, но не имя пользователя.
- Восстановление пароля записывает письмо с одноразовой ссылкой в локальный `sent_emails/`, без реальной отправки. Не публикуйте содержимое этого каталога.
- Новый план получает автора на сервере. Обычный пользователь работает только со своими записями. Чужая и отсутствующая запись дают 404. Отмена сохраняет историю, требует POST и CSRF. Применить перемещение к остатку может менеджер или администратор.
- `manage.py bootstrap_movement_roles` создаёт группу «Менеджеры перемещений». Назначение группы производится администратором вручную. Менеджер видит все записи; старые записи без автора доступны менеджерам и администраторам.

### Обновление существующей SQLite-базы

1. Остановите сервер и сохраните резервную копию базы. Если используется `DJANGO_DB_PATH`, копируйте именно указанный там файл.
2. **Только для старой базы, созданной до появления `apps/accounts`**: `python manage.py migrate accounts 0001 --settings=config.settings_legacy_auth`. Этот этап фиксирует начальную миграцию в старом графе. Он не создаёт вторую таблицу пользователей.
3. Выполните `python manage.py migrate` и `python manage.py bootstrap_movement_roles`. Проверьте вход прежней учётной записью, прежде чем заменять рабочую копию.
4. Для новой пустой базы шаг 2 пропустите. Не удаляйте старую базу и не используйте `--fake`.
