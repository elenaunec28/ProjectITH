# Rental API: система аренды жилья

Back-end приложение для аренды жилья в Германии на Django REST Framework: объявления, поиск и фильтрация, бронирование, отзывы и рейтинги, история поиска и просмотров.

## Возможности

**Объявления**
- создание, редактирование, удаление (мягкое) и включение/выключение объявления
- изменять объявление может только его владелец
- поиск по ключевым словам в заголовке и описании
- фильтры: цена от–до, город, район, количество комнат от–до, тип жилья
- сортировка: по цене, по дате добавления, по популярности (просмотры, отзывы)
- детальный просмотр со средним рейтингом и количеством отзывов

**Пользователи**
- регистрация (email, username, имя, фамилия, пароль)
- вход только по email, JWT-токены (access и refresh), выход через чёрный список токенов
- права по владению: один пользователь может и сдавать, и снимать жильё

**Бронирование**
- бронирование на определённые даты с автоматическим расчётом стоимости
- проверки: дата не в прошлом и не дальше 360 дней, нельзя бронировать своё или неактивное объявление, нельзя пересекаться по датам с другими бронями
- защита от одновременного бронирования: транзакция и блокировка строки объявления
- арендатор может отменить бронь до даты заезда
- владелец объявления подтверждает или отклоняет бронь
- просмотр активных и завершённых бронирований

**Отзывы**
- отзыв и оценка от 1 до 5 только после завершённого подтверждённого бронирования
- один отзыв на одно бронирование; автор может удалить отзыв и написать новый

**Аналитика**
- история поиска и популярные запросы
- история просмотров и популярные объявления

## Технологии

- Python 3.14, Django, Django REST Framework
- MySQL 8 (в Docker), SQLite для локальной разработки и тестов
- djangorestframework-simplejwt: JWT-аутентификация
- django-filter: фильтрация
- drf-spectacular: документация API (Swagger)
- Docker, Docker Compose, gunicorn, whitenoise
- Faker: генерация демо-данных

## Структура проекта

```
ProjectITH/
├── apps/
│   ├── core/          # мягкое удаление (SoftDeleteModel), команда seed
│   ├── users/         # пользователь, регистрация, профиль
│   ├── listings/      # объявления, фильтры, права владельца
│   ├── bookings/      # бронирования, отмена, подтверждение
│   ├── reviews/       # отзывы и рейтинги
│   └── analytics/     # история поиска и просмотров
├── config/            # настройки проекта и главные адреса
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Переменные окружения

Создай файл `.env` в корне проекта по образцу `.env.example`:

| Переменная | Описание | Пример |
|---|---|---|
| `SECRET_KEY` | секретный ключ Django | длинная случайная строка |
| `DEBUG` | режим отладки | `True` локально, `False` на сервере |
| `ALLOWED_HOSTS` | разрешённые адреса через запятую | `127.0.0.1,localhost` |
| `DB_ENGINE` | база данных: `sqlite` или `mysql` | `sqlite` |
| `DB_NAME` | имя базы MySQL | `rental` |
| `DB_USER` | пользователь MySQL | `rental_user` |
| `DB_PASSWORD` | пароль пользователя MySQL | только буквы и цифры |
| `DB_ROOT_PASSWORD` | пароль root MySQL | только буквы и цифры |
| `DB_HOST`, `DB_PORT` | адрес MySQL (в Docker задаются автоматически) | `localhost`, `3306` |

Сгенерировать `SECRET_KEY`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

## Запуск через Docker (MySQL)

Нужен установленный и запущенный Docker Desktop.

```bash
git clone <ссылка-на-репозиторий>
cd ProjectITH
cp .env.example .env        # заполни значения
docker compose up --build
```

В Docker база автоматически переключается на MySQL. Миграции применяются при запуске контейнера.

Во втором окне терминала:

```bash
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed
```

Приложение доступно по адресу `http://127.0.0.1:8000`.

Остановить: `docker compose down`. Удалить вместе с данными MySQL: `docker compose down -v`.

## Локальный запуск без Docker (SQLite)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / macOS

pip install -r requirements.txt
cp .env.example .env            # DB_ENGINE=sqlite
python manage.py migrate
python manage.py createsuperuser
python manage.py seed
python manage.py runserver
```

Если `mysqlclient` не устанавливается на Windows, его можно временно убрать из `requirements.txt`: для SQLite он не нужен.

## Демо-данные

```bash
python manage.py seed                          # 8 пользователей, 20 объявлений
python manage.py seed --users 15 --listings 40
python manage.py seed --reset                  # пересоздать демо-данные
```

Создаются пользователи, объявления в Берлине, Мюнхене, Гамбурге, Кёльне и Франкфурте, бронирования в разных статусах, отзывы, история просмотров и поиска. У всех демо-пользователей пароль `DemoPass123!`, email вида `username@example.com`. Пример входа команда выводит в конце.

## Документация API

- Swagger: `http://127.0.0.1:8000/api/docs/`
- Схема OpenAPI: `http://127.0.0.1:8000/api/schema/`
- Админка: `http://127.0.0.1:8000/admin/`

## Аутентификация

1. `POST /api/auth/login/` с `{"email": "...", "password": "..."}` → `access` и `refresh`
2. Передавай access-токен в заголовке каждого запроса:
   ```
   Authorization: Bearer <access-токен>
   ```
3. Когда access истёк (через 30 минут): `POST /api/auth/refresh/` с `{"refresh": "..."}`
4. Выход: `POST /api/auth/logout/` с `{"refresh": "..."}`

В Swagger токен вставляется один раз через кнопку **Authorize**.

## Основные адреса API

| Метод | Адрес | Описание |
|---|---|---|
| POST | `/api/auth/register/` | регистрация |
| POST | `/api/auth/login/` | вход, получение токенов |
| POST | `/api/auth/refresh/` | обновление access-токена |
| POST | `/api/auth/logout/` | выход |
| GET, PATCH | `/api/users/me/` | мой профиль |
| GET, POST | `/api/listings/` | список и создание объявлений |
| GET, PUT, PATCH, DELETE | `/api/listings/{id}/` | объявление |
| POST | `/api/listings/{id}/toggle_active/` | включить/выключить |
| GET | `/api/listings/my/` | мои объявления |
| GET, POST | `/api/bookings/` | мои бронирования, создание |
| GET | `/api/bookings/?state=active` | активные бронирования |
| GET | `/api/bookings/?state=completed` | завершённые бронирования |
| POST | `/api/bookings/{id}/cancel/` | отменить (арендатор) |
| POST | `/api/bookings/{id}/confirm/` | подтвердить (владелец) |
| POST | `/api/bookings/{id}/reject/` | отклонить (владелец) |
| GET, POST | `/api/reviews/` | отзывы, создание |
| GET | `/api/reviews/?listing={id}` | отзывы объявления |
| DELETE | `/api/reviews/{id}/` | удалить свой отзыв |
| GET | `/api/analytics/popular-searches/` | популярные запросы |
| GET | `/api/analytics/popular-listings/` | популярные объявления |

**Параметры списка объявлений:**

| Параметр | Пример |
|---|---|
| `search` | `?search=balcony` |
| `city`, `district` | `?city=berlin&district=mitte` |
| `min_price`, `max_price` | `?min_price=50&max_price=120` |
| `min_rooms`, `max_rooms` | `?min_rooms=2&max_rooms=3` |
| `property_type` | `?property_type=apartment&property_type=studio` |
| `ordering` | `?ordering=price`, `-price`, `-created_at`, `-views_count`, `-reviews_count` |
| `page` | `?page=2` |

## Тесты

```bash
python manage.py test
python manage.py test apps.bookings      # одно приложение
python manage.py test -v 2               # подробный вывод
```

Тесты проверяют регистрацию и вход, права доступа, бронирование (даты, пересечения, своё и неактивное объявление), подтверждение и отмену, отзывы, фильтры, поиск, сортировку и аналитику.

## Развёртывание на AWS EC2

1. Создай инстанс EC2 (Ubuntu 24.04). В Security Group открой порты `22` (SSH) и `8000` (приложение).
2. Подключись к серверу:
   ```bash
   ssh -i <ключ.pem> ubuntu@<публичный-IP>
   ```
3. Установи Docker:
   ```bash
   sudo apt update
   sudo apt install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker ubuntu
   ```
   После этого переподключись к серверу.
4. Склонируй проект и создай `.env`:
   ```bash
   git clone <ссылка-на-репозиторий>
   cd ProjectITH
   cp .env.example .env
   nano .env
   ```
   На сервере укажи `DEBUG=False`, в `ALLOWED_HOSTS` добавь публичный IP сервера, задай надёжные пароли.
5. Запусти в фоне:
   ```bash
   docker compose up -d --build
   docker compose exec web python manage.py createsuperuser
   docker compose exec web python manage.py seed
   ```
6. Приложение доступно по адресу `http://<публичный-IP>:8000/api/docs/`.

Посмотреть логи: `docker compose logs -f web`. Обновить после изменений в коде: `git pull` и `docker compose up -d --build`.