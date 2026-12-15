# Запуск на своём домене через Cloudflare Tunnel

Cloudflare Tunnel даёт сайту HTTPS на вашем домене бесплатно: на сервере не нужно открывать порты 80/443 и получать сертификаты. Программа `cloudflared` сама подключается к Cloudflare, а Cloudflare передаёт запросы посетителей через этот туннель в наш nginx (`proxy`).

```
Браузер ──HTTPS──▶ Cloudflare ──туннель──▶ cloudflared ──▶ proxy (nginx) ──▶ api / web / seller / admin / MinIO
```

## 1. Домен в Cloudflare

1. Зарегистрируйтесь на <https://dash.cloudflare.com> (бесплатный тариф).
2. **Add a domain** → введите домен → у регистратора домена замените NS-серверы на те, что покажет Cloudflare. Дождитесь статуса *Active*.

## 2. Туннель

1. В Cloudflare: **Zero Trust → Networks → Tunnels → Create a tunnel → Cloudflared**. Имя любое, например `sanad`.
2. На шаге установки скопируйте **токен** (длинная строка после `--token`). Сам `cloudflared` ставить не нужно: он запускается в Docker.
3. **Public Hostname**: домен `your-domain`, тип сервиса `HTTP`, адрес `proxy:80`. Сохраните.

## 3. `.env` на сервере

```env
APP_ENV=prod                      # prod-compose ставит это сам
JWT_SIGNING_KEY=...               # команда для генерации есть в .env.example
POSTGRES_PASSWORD=...             # сильный пароль
MINIO_ROOT_PASSWORD=...           # сильный пароль (минимум 8 символов)
CORS_ORIGINS=["https://your-domain"]
PUBLIC_WEB_URL=https://your-domain
S3_PUBLIC_URL=https://your-domain/media
CLOUDFLARE_TUNNEL_TOKEN=...       # из шага 2

# Вход по телефону: токен Telegram Gateway (https://gateway.telegram.org → API)
PHONE_OTP_SENDER=telegram
TELEGRAM_GATEWAY_TOKEN=...

# Тестовый запуск: без оплаты и со Swagger
PAYMENTS_SKIP_ENABLED=true
API_DOCS_ENABLED=true
```

## 4. Запуск

```sh
make tunnel-up      # сборка и запуск всего стека + cloudflared
make tunnel-logs s=cloudflared   # должно быть "Registered tunnel connection"
```

Проверка: `https://your-domain/health/ready` → `"status": "ok"`; Swagger: `https://your-domain/api/v1/docs`.

## Что важно

- nginx в этом режиме слушает только `127.0.0.1`: попасть на сайт можно лишь через Cloudflare. Настоящий IP посетителя nginx берёт из `CF-Connecting-IP` и доверяет ему только от адреса `cloudflared` (`10.250.0.10`).
- Фото лежат в MinIO на этом же сервере (том `minio_data`) и открываются по `https://your-domain/media/sanad-media/...`. Список файлов бакета посторонним недоступен.
- Telegram Gateway платный за каждое доставленное сообщение (центы), отправка кода на свой собственный номер бесплатна. Пополните баланс в кабинете Gateway. У пользователя должен быть Telegram на этом номере, иначе API вернёт `IDENTITY.NO_TELEGRAM`.
- Перед реальными продажами: `PAYMENTS_SKIP_ENABLED=false` и реальный платёжный провайдер (см. роадмап, раздел «Перед продакшном»).
