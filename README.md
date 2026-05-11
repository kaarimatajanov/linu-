# Messenger Pro Flask v4

Полноценная информационная система обмена сообщениями на Python / Flask с SQLite.

## Возможности
- авторизация и регистрация пользователей
- каналы и личные чаты
- роли: admin, moderator, developer, operator
- отправка, получение, редактирование и удаление сообщений
- вложения файлов
- статусы сообщений: sent / delivered / read / edited
- поиск по сообщениям
- очередь модерации
- bot workflows с командами
- аналитика по каналам, ролям и статусам
- **WebSocket live chat** через Flask-SocketIO
- **Admin панель**: управление пользователями, ролями, каналами, журнал действий
- **Docker** + docker-compose для деплоя
- SQLite база данных

## Запуск вручную
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Открыть: http://127.0.0.1:5000

## Запуск через Docker
```bash
docker-compose up --build
```
Открыть: http://localhost:5000

## Демо-аккаунты
- kerim / demo  → admin
- hemra / demo  → developer
- moderator / demo → moderator
- guest / demo  → operator
