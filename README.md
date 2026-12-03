# Workspace Control v1.1.0 — установка и эксплуатация

## Назначение

Workspace Control v1.1.0 — локальная система управления складом, задачами, рабочим временем, сотрудниками и общими файлами. Версия рассчитана на работу внутри одной локальной сети. Сервером может быть Mini PC с Linux; перенос на другое оборудование не требует изменения логики базы данных.

## Учётная запись администратора

На текущей подготовленной базе:

| Роль | Логин | Пароль |
|---|---|---|
| Администратор | `maxim` | `123` |

При первом запуске на пустой базе автоматически создаётся только эта учётная запись. Пароль `123` выбран для первоначальной настройки и его необходимо сменить до подключения сервера к сети.

## Структура проекта

```text
workspace-control/
├── backend.py              # FastAPI API, авторизация, SQLite и файлы
├── alembic.ini             # Конфигурация миграций
├── migrations/             # Версии схемы БД Alembic
├── requirements.txt        # Python-зависимости API
├── update.sh               # Безопасное обновление на Ubuntu
├── workspace.db            # Локальная база SQLite
├── storage/                # Загружаемые пользователями файлы
│   └── <user_id>/          # Изолированная папка пользователя
├── frontend/
│   ├── src/
│   │   ├── App.jsx         # Экраны интерфейса и клиентские запросы
│   │   ├── App.css         # Темы, адаптивность и стили
│   │   └── main.jsx        # Точка входа React
│   ├── public/             # Статические файлы
│   └── dist/               # Собранный интерфейс для production
├── .venv/                  # Локальное Python-окружение
└── README.md               # Эта инструкция
```

Основные таблицы SQLite:

- `users` — пользователи, логины, роли и пароли.
- `tasks` — задачи, исполнители, сроки и прогресс.
- `task_steps` — подзадачи и отметки выполнения.
- `orders` — заявки сотрудников на закупку и их архив.
- `inventory` — предметы и количество на складе.
- `inventory_categories` — категории склада.
- `time_entries` — приходы и уходы сотрудников.
- `notifications` — серверные уведомления пользователей.
- `user_preferences` — темы, плотность и масштаб интерфейса.
- `user_files` — метаданные загруженных файлов.
- `file_folders` — пользовательские папки.

Файлы не хранятся в базе SQLite целиком — в базе находится информация о них, а содержимое лежит в `storage/<user_id>/`.

## Возможности версии 1.1.0

- Авторизация по логину и паролю.
- Роли администратора и сотрудника.
- Дашборд с активными и завершёнными задачами.
- Назначение задач и фильтрация по сотруднику, статусу и приоритету.
- Склад с категориями, стеллажами, низким запасом, редактированием и удалением.
- Учёт рабочего времени по датам и сотрудникам.
- Персональные темы `Фиолетовая`, `Ночная`, `Океан`, `Лесная`.
- Персональные настройки плотности и масштаба текста.
- Уведомления с переходом по правой кнопке и удалением по левой.
- Файловое хранилище 15 ГБ на пользователя, папки и фильтры.
- Общий доступ к просмотру и скачиванию файлов всеми сотрудниками.
- Редактирование и удаление своего файла владельцем.
- Полное управление сотрудниками: создание, просмотр, изменение данных и роли, отключение и восстановление доступа.
- Отключение учётной записи сохраняет историю задач и рабочего времени.
- Редактирование и удаление смен с проверкой владельца записи.
- Назначение задач любому активному сотруднику, включая администратора.
- История изменений доступна в разделе «Что нового?».
- Схема SQLite управляется Alembic; обновление с GitHub выполняется скриптом `update.sh`.
- Заказы сотрудников с фильтрами, архивом, ссылками и приёмкой в складские остатки.
- Подзадачи с автоматическим расчётом прогресса и единым раскрывающимся блоком деталей.
- Аналитика длительности смен относительно средней продолжительности за выбранный период.
- Индивидуальные почасовые ставки и расчёт начислений в учёте времени.

## Требования

Проверенный профиль: серверный Mini PC на базе **Intel Gemini Lake J4125, 8 ГБ RAM, 128 ГБ SSD**.

Требуется Ubuntu Server или Ubuntu Desktop 24.04 LTS/22.04 LTS:

- пользователь с правами `sudo`;
- подключение по Ethernet или Wi-Fi;
- около 10 ГБ свободного места;
- доступ к локальной сети.

Рекомендуется Ethernet для постоянной работы. Для файлового хранилища лучше добавить отдельный диск позже и перенести папку `storage`.

## Установка на чистый Mini PC

Все команды выполняются в терминале Ubuntu.

### 1. Обновить систему

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y curl git build-essential python3 python3-venv python3-pip nginx
```

Установить Node.js 22 или новее:

```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
node --version
npm --version
```

### 2. Создать пользователя приложения

```bash
sudo adduser workspace
sudo usermod -aG sudo workspace
```

Перейти под этим пользователем:

````
su - workspace
````

### 3. Скопировать проект

Склонируйте репозиторий:

```bash
mkdir -p ~/apps
git clone https://github.com/maximprosin/Workspace-Control.git ~/apps/workspace-control
cd ~/apps/workspace-control
```

Создать среду и установить зависимости:

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
cd frontend
npm ci
npm run build
cd ..
```

Alembic создаёт структуру новой БД и первого администратора `maxim` / `123`. Если переносится существующая рабочая БД, сначала скопируйте вместе с проектом `workspace.db` и папку `storage`; **не запускайте миграцию вручную** — `update.sh` сделает резервную копию, проверит схему и зарегистрирует её как baseline без очистки данных.

После сборки интерфейс находится в `frontend/dist`.

### 4. Проверить сервер вручную

Запустить API:

```bash
.venv/bin/uvicorn backend:app --host 0.0.0.0 --port 8000
```

Открыть на другом устройстве `http://IP-МИНИ-ПК:8000/docs`.

Запустить интерфейс для теста:

```bash
cd frontend
npm run dev -- --host 0.0.0.0
```

Открыть `http://IP-МИНИ-ПК:5173`.

Проверить интерфейс и остановить тестовые процессы через `Ctrl+C`.

## Постоянный запуск через systemd

Создать сервис API:

```bash
sudo nano /etc/systemd/system/workspace-api.service
```

Содержимое:

```ini
[Unit]
Description=Workspace Control API
After=network.target

[Service]
Type=simple
User=workspace
WorkingDirectory=/home/workspace/apps/workspace-control
ExecStart=/home/workspace/apps/workspace-control/.venv/bin/uvicorn backend:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Создать сервис frontend через dev-сервер для локальной проверки:

```bash
sudo nano /etc/systemd/system/workspace-web.service
```

Содержимое:

```ini
[Unit]
Description=Workspace Control Web
After=network.target workspace-api.service

[Service]
Type=simple
User=workspace
WorkingDirectory=/home/workspace/apps/workspace-control/frontend
ExecStart=/usr/bin/npm run dev -- --host 0.0.0.0 --port 5173
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Запуск:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now workspace-api
sudo systemctl enable --now workspace-web
sudo systemctl status workspace-api workspace-web --no-pager
```

### Обновление установленного сервера

Скрипт `update.sh` обновляет текущую ветку только fast-forward-переходом и откажется работать при локальных изменениях. Он устанавливает зависимости из `requirements.txt`, выполняет `npm ci` и production-сборку, сохраняет SQLite-копию, применяет Alembic-миграции и перезапускает `workspace-api` и `workspace-web`. Если в существующей базе ещё нет `alembic_version`, скрипт проверит наличие полной схемы v1.0, затем отметит её как baseline; данные при этом не удаляются и таблицы повторно не создаются. При неизвестной или неполной схеме обновление остановится до миграции.

Дайте пользователю `workspace` право только перезапускать эти два сервиса без пароля:

```bash
sudo visudo -f /etc/sudoers.d/workspace-control-updater
```

Добавьте строку и проверьте файл:

```text
workspace ALL=(root) NOPASSWD: /usr/bin/systemctl restart workspace-api.service workspace-web.service
```

```bash
sudo visudo -c
```

Затем под пользователем `workspace` запускайте:

```bash
cd ~/apps/workspace-control
./update.sh
```

Скрипт не выполняет `git reset`, не перезаписывает локальные изменения и не чистит `storage/`. Резервные копии базы создаются рядом с `workspace.db` как `workspace.db.backup.<дата-время>`; храните дополнительные копии отдельно от Mini PC.

## Рекомендуемый production-запуск через Nginx

Для production можно публиковать собранный интерфейс через Nginx на порту 80.

Сборка уже выполнялась в `frontend/dist`. Настроить прокси:

```bash
sudo nano /etc/nginx/sites-available/workspace
```

Содержимое:

```nginx
server {
    listen 80;
    server_name _;

    root /home/workspace/apps/workspace-control/frontend/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 16g;
    }
}
```

Подключить сайт:

```bash
sudo ln -s /etc/nginx/sites-available/workspace /etc/nginx/sites-enabled/workspace
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl restart nginx
```

Создать API-сервис по приведённому выше примеру, но не запускать web-сервис Vite. В режиме Nginx API будет доступен на `/api`, а интерфейс на порту 80.

Важно: при production-развёртывании в коде фронтенда запросы могут автоматически использовать адрес `window.location.hostname:8000`. Для публикации через Nginx нужно оставить frontend с переменной API вида:

```js
const API = '/api'
```

или настроить reverse proxy. В dev-режиме на 5173 frontend обращается к API на порту 8000.

## Доступ всем устройствам в локальной сети

### Узнать IP Mini PC

```bash
hostname -I
```

Запомнить адрес вида `192.168.1.x`.

Открыть на смартфоне или ПК в той же Wi-Fi сети:

```text
http://192.168.1.x:5173
```

Для production через Nginx достаточно:

```text
http://192.168.1.x
```

Оба порта должны быть доступны локально.

### Закрепить IP в роутере

В админке роутера создать DHCP Reservation/DHCP Lease для MAC-адреса Mini PC:

1. Открыть настройки сети роутера.
2. Найти раздел DHCP / LAN / Local Network.
3. Найти Mini PC по имени или MAC-адресу.
4. Назначить постоянный адрес `192.168.1.50`.

Необходимо, чтобы Mini PC и рабочие устройства находились в одной подсети и не были разделены Guest Wi-Fi на изолированную сеть.

### Открыть firewall

Для UFW:

```bash
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 5173/tcp
sudo ufw allow 8000/tcp
sudo ufw enable
sudo ufw status
```

Порт 5173 не нужен после перехода на Nginx на порту 80.

## Резервное копирование

Перед обновлением сохранить файлы и базу:

```bash
mkdir -p ~/backups
tar -czf ~/backups/workspace-$(date +%F-%H%M).tar.gz \
  ~/apps/workspace-control/workspace.db \
  ~/apps/workspace-control/storage
```

Автоматическое ежедневное копирование можно добавить через `crontab -e`:

```text
0 2 * * * mkdir -p /home/workspace/backups && tar -czf /home/workspace/backups/workspace-$(date +\%F-\%H\%M).tar.gz /home/workspace/apps/workspace-control/workspace.db /home/workspace/apps/workspace-control/storage
```

Рекомендуется копировать всю папку системы минимум два раза: локально и на внешний носитель.

## Восстановление

Остановить сервисы:

```bash
sudo systemctl stop workspace-api workspace-web
```

Распаковать резервную копию поверх папки проекта, затем запустить сервисы.

## Обслуживание

Посмотреть состояние:

```bash
sudo systemctl status workspace-api --no-pager
sudo systemctl status workspace-web --no-pager
sudo journalctl -u workspace-api -n 100 --no-pager
sudo journalctl -u workspace-web -n 100 --no-pager
```

Перезапустить:

```bash
sudo systemctl restart workspace-api workspace-web
```

Обновить frontend после изменений:

```bash
cd ~/apps/workspace-control/frontend
npm run build
```

## Эксплуатационные замечания

- Пароль и JWT-секрет требуют обязательной замены перед эксплуатацией.
- SQLite подходит для локального офиса и небольшого количества одновременных сотрудников.
- При более чем нескольких сотнях активных пользователей следует рассмотреть PostgreSQL.
- Для доступа из-за пределов локальной сети нужна VPN или защищённый внешний reverse proxy.
- Публичное пробрасывание портов на интернет небезопасно.
