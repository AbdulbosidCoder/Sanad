# Sanad

Мультивендорный маркетплейс (uz / ru / en): покупатели, продавцы, администрирование и поддержка.

## Быстрый старт

```bash
make up        # создаёт .env из .env.example, собирает и запускает все сервисы
make ps        # статус и health каждого контейнера
make seed      # демо-данные (в dev грузятся и сами при `make up`)
make test      # тесты бэкенда
make help      # все команды
```

- Сайт покупателя: http://localhost
- Панель продавца: http://localhost/seller
- Админка и карта системы: http://localhost/admin
- API и документация: http://localhost/api/v1/docs
- Состояние БД и Redis: http://localhost/health/ready
- Карта модулей бэкенда (dev): http://localhost:8000/api/v1/system/modules
- Письма в dev (mailpit): http://localhost:8025

## Демо-данные

В dev после миграций автоматически загружаются тестовые данные (повторный запуск ничего не дублирует, а в старую базу догружает только новые разделы): 10 пользователей, 5 заявок продавцов, 3 магазина, 10 категорий, 10 брендов, 10 товаров с размерами, фото с 7 сторон, фото покупателей и остатками (есть «мало на складе» и «нет в наличии»), переводы товаров на uz/en, поисковый индекс, 7 заказов во всех состояниях (оплачен, отправлен, доставлен, не оплачен, оплата не прошла, отменён с возвратом денег, запрос возврата), отзывы с ответом магазина, просмотры и избранное (для блоков главной), уведомления и 2 тикета поддержки.

Как купить на тестовых платежах: корзина → `POST /api/v1/checkout` (заголовок `Idempotency-Key`) → `POST /api/v1/payments/{id}/confirm` с `{"outcome": "succeeded"}` или `"failed"`.

С `PAYMENTS_SKIP_ENABLED=true` (тестовый запуск) оплаты нет: `POST /api/v1/checkout` сразу делает заказ оплаченным, он появляется у продавца в `GET /api/v1/seller/orders` и списывает склад.

Вход по телефону: `POST /api/v1/auth/phone/start` с `{"phone": "+998901234567"}` → код (в dev он пишется в лог API, в prod приходит в Telegram через Telegram Gateway) → `POST /api/v1/auth/phone/verify` с `{"phone": ..., "code": ...}`.

Пароль у всех: `Demo12345!`

| Вход | Роль |
|---|---|
| `admin@example.com` | super_admin |
| `moderator@example.com` | admin |
| `support@example.com` | support_lead |
| `seller1@example.com`, `seller2@…`, `seller3@…` | владельцы магазинов Sneaker Lab, Urban Step, Outdoor Uz |
| `buyer1@example.com` … `buyer4@example.com` | покупатели |

Без Docker: укажите `DATABASE_URL` в `.env` в корне репозитория, затем `cd backend && alembic upgrade head && python -m app.seed`. В `staging`/`prod` команда отказывается работать.

## Что уже работает (бэкенд V1)

| Область | Что есть | Модули |
|---|---|---|
| Аккаунты | Вход по телефону с кодом из Telegram, регистрация, вход по паролю, сессии, адреса, роли; админка пользователей и ролей | `identity` |
| Фото | Загрузка из браузера прямо в MinIO/S3 по подписанной политике, раздача через `/media/` | `media` |
| Продавцы | Заявка → одобрение → магазин, сотрудники, приостановка | `stores` |
| Каталог | Категории, бренды, фильтры, товары с вариантами, фото с 7 сторон и фото покупателей, модерация | `catalog` |
| Языки | Автоперевод товаров на uz/ru/en в фоне, ручные правки продавца | `i18n` |
| Витрина | Поиск с опечатками на всех языках, подсказки, история; главная с блоками; похожие; избранное; просмотры | `search`, `recommendations`, `engagement` |
| Покупка | Корзина (и гостевая), checkout с разделением по продавцам, резерв, тестовая оплата, возвраты денег | `inventory`, `cart`, `orders`, `payments` |
| После покупки | Отзывы только после доставки, ответ магазина, модерация; уведомления в приложении и email | `reviews`, `notifications` |
| Продавцу | Заказы, склад, «мало на складе», аналитика (выручка, конверсия, товары) | `orders`, `inventory`, `analytics` |
| Платформе | Поддержка (тикеты, назначение), журнал аудита с защитой от правок, панель фоновых очередей | `support`, `audit`, `platform` |
| Защита | Rate limit (вход, регистрация, поиск, checkout…), заголовки безопасности, лимит размера запроса | `app/core` |

Все эндпоинты с описаниями — `http://localhost/api/v1/docs` (в dev; в prod включается `API_DOCS_ENABLED=true`).

Запуск на своём домене с HTTPS: [Cloudflare Tunnel](docs/deploy/cloudflare-tunnel.md). Что осталось до продакшна: [роадмап](docs/architecture/09-roadmap.md).

## Документация

- [Как устроена система и где искать баг](docs/architecture/11-how-it-works.md) — начните отсюда.
- [Архитектурный пакет](docs/architecture/README.md) и [решения (ADR)](docs/adr/README.md).
- [Бэкенд](backend/README.md) и [фронтенд](frontend/README.md).

## Структура

| Папка | Что внутри |
|---|---|
| `backend/` | API на Python + FastAPI (модульный монолит) |
| `frontend/` | Next.js + TypeScript: сайт покупателя, панель продавца, админка, общая дизайн-система |
| `infra/` | Docker Compose, nginx, скрипты |
| `docs/` | Архитектура и ADR |

## CI

GitHub Actions (`.github/workflows/ci.yml`) запускается на каждый PR и push в `main`:

- **Docs** — синтаксис Mermaid-диаграмм и относительные ссылки в Markdown.
- **Secret scan** — gitleaks по всей истории.
- **Backend** — ruff, mypy, границы модулей, миграции на чистой PostgreSQL, pytest, pip-audit.
- **Frontend** — ESLint, TypeScript, тесты (Vitest), сборка всех трёх приложений.
- **Docker Compose** — проверка dev и prod конфигураций.
