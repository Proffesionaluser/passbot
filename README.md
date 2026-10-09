# 🔐 PassBot — Sistema de Credenciales Corporativas

## Funcionalidades
- ✅ Verificación de empleados por email (código OTP vía Resend)
- 🔑 Entrega de credenciales desde Google Sheets (solo usuarios activos)
- 📱 Guardado automático de Telegram ID en la base de datos
- 👨‍💼 Comando administrativo `/kick_inactive` para remover usuarios inactivos
- ⏰ Limpieza automática diaria de usuarios inactivos del canal
- 🌍 Interfaz completamente en español

---

# 🚀 ПОВНА ІНСТРУКЦІЯ (крок за кроком)

---

## Крок 1: Створити Telegram бота

1. Відкрий Telegram, знайди **@BotFather**
2. Напиши йому `/newbot`
3. Введи **назву бота** (наприклад: `Company Login Bot`)
4. Введи **username бота** (наприклад: `company_login_bot`) — має закінчуватися на `bot`
5. BotFather дасть тобі **токен** — це довгий рядок типу:
   ```
   7123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
   **Збережи його** — це твій `BOT_TOKEN`

6. Дізнайся свій **Telegram ID**:
   - Напиши боту **@userinfobot** → він відповість твій ID (число типу `123456789`)
   - Це твій `ADMIN_IDS`

7. Дізнайся **ID каналу** (куди кікати інактивів):
   - Напиши боту **@username_to_id_bot** → відправ йому посилання на канал
   - Він дасть ID типу `-1001234567890`
   - Це твій `CHANNEL_ID`

8. **Додай бота в канал як адміністратора**:
   - Відкрий канал → Налаштування → Адміністратори → Додати адміністратора
   - Знайди свого бота за username
   - Увімкни право **"Ban users"** (Блокувати користувачів)

---

## Крок 2: Налаштувати Resend (відправка email)

1. Зайди на [resend.com](https://resend.com) → зареєструйся/увійди
2. Переконайся що твій **домен верифікований** (зелена галочка в розділі Domains)
3. Перейди в **API Keys** → натисни **Create API Key**
4. Скопіюй ключ — це твій `RESEND_API_KEY` (починається з `re_`)
5. `FROM_EMAIL` = email з твого домену, наприклад `noreply@yourdomain.com`

---

## Крок 3: Налаштувати Google Sheets

### 3.1 Створити Service Account

1. Відкрий [console.cloud.google.com](https://console.cloud.google.com)
2. Вгорі натисни **Select a project** → **New Project** → назви як хочеш → **Create**
3. Зліва в меню: **APIs & Services** → **Enabled APIs & services**
4. Натисни **+ ENABLE APIS AND SERVICES**
5. Знайди **Google Sheets API** → натисни → **Enable**
6. Зліва: **APIs & Services** → **Credentials**
7. Натисни **+ CREATE CREDENTIALS** → **Service account**
8. Заповни:
   - Service account name: `passbot`
   - Натисни **Create and continue** → **Done**
9. У списку з'явиться твій service account — натисни на нього
10. Вкладка **Keys** → **Add Key** → **Create new key** → **JSON** → **Create**
11. Завантажиться файл — **перейменуй його в `credentials.json`**

### 3.2 Дати доступ до таблиці

1. Відкрий завантажений `credentials.json` у блокноті
2. Знайди рядок `"client_email": "passbot@xxxxx.iam.gserviceaccount.com"`
3. Скопіюй цей email
4. Відкрий свою **Google Таблицю** з логінами
5. Натисни **Поділитися** (Share) → встав email → вибери **Редактор** → **Надіслати**
6. З URL таблиці скопіюй ID:
   ```
   https://docs.google.com/spreadsheets/d/ЦЕЙДЛИННИЙID/edit
                                          ↑↑↑↑↑↑↑↑↑↑↑↑↑↑
   ```
   Це твій `SPREADSHEET_ID`

---

## Крок 4: Деплой на Bunny Magic Containers

### 4.1 Підготувати файл credentials

Вміст `credentials.json` потрібно буде вставити як змінну середовища.

1. Відкрий `credentials.json` у блокноті
2. **Видали всі переноси рядків** — весь JSON має бути в один рядок
3. Або використай онлайн-інструмент: [jsonformatter.org/json-minify](https://jsonformatter.org/json-minify)

### 4.2 Змінити код для читання credentials з ENV

Спочатку я зміню код, щоб credentials читалися з ENV замість файлу.

### 4.3 Створити контейнер на Bunny

1. Зайди на [bunny.net](https://bunny.net) → **Magic Containers**
2. **Create Container**
3. Вибери **Deploy from GitHub** або **Upload Docker image**

**Якщо GitHub:**
- Підключи репозиторій з кодом бота
- Bunny сам збілдить з Dockerfile

**Environment Variables** — додай такі змінні:

| Назва | Значення |
|-------|----------|
| `BOT_TOKEN` | `7123456789:AAHxxxxx...` (токен від BotFather) |
| `ADMIN_IDS` | `123456789` (твій Telegram ID) |
| `CHANNEL_ID` | `-1001234567890` (ID каналу) |
| `SPREADSHEET_ID` | `1BxiMVs0XRA5nFMdKvBd...` (ID таблиці) |
| `RESEND_API_KEY` | `re_xxxxx...` (ключ Resend) |
| `FROM_EMAIL` | `noreply@yourdomain.com` |
| `GOOGLE_CREDENTIALS` | `{"type":"service_account",...}` (весь JSON в один рядок) |
| `KICK_HOUR` | `9` (година кіку, UTC) |
| `KICK_MINUTE` | `0` |

4. **Deploy** — і бот запуститься!

---

## Структура таблиці PROFILES

| Колонка | Опис |
|---|---|
| `email` | Корпоративна пошта |
| `login` | Логін для видачі |
| `Actual` | Статус: `active` = активний, інше = інактив |
| `full_name` | Ім'я (для привітання в листі) |
| `telegram_id` | Заповнюється автоматично ботом |

---

## Команди бота

| Команда | Хто може | Опис |
|---------|----------|------|
| `/start` | Всі | Почати верифікацію |
| `/cancel` | Всі | Скасувати |
| `/kick_inactive` | Тільки адмін | Вручну кікнути інактивів |

---

## Щоденний автокік

Відбувається о **09:00 UTC** (12:00 Київ).  
Змінюється через `KICK_HOUR` і `KICK_MINUTE`.

## Language / Idioma (2026-10)

The bot speaks Spanish (LATAM) or English (Asia: PH, ID, TH).

- At /start the language comes from the Telegram app language: en, fil, tl, id, th, ms -> English; anything else -> Spanish.
- Optional sheet column `Language` (env `COL_LANG`): `en` or `es` per row. When filled it wins over Telegram, also for the OTP email. Asia rows: put `en`.
