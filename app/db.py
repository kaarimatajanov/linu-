import sqlite3
from datetime import datetime


def get_conn(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path):
    conn = get_conn(db_path)
    cur = conn.cursor()
    cur.executescript('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'operator',
        password TEXT NOT NULL DEFAULT 'demo'
    );
    CREATE TABLE IF NOT EXISTS channels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT NOT NULL,
        visibility TEXT NOT NULL DEFAULT 'team'
    );
    CREATE TABLE IF NOT EXISTS channel_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        channel_id INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS direct_chats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user1_id INTEGER NOT NULL,
        user2_id INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        channel_id INTEGER,
        direct_chat_id INTEGER,
        user_id INTEGER,
        sender_name TEXT NOT NULL,
        content TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'user',
        status TEXT NOT NULL DEFAULT 'sent',
        attachment_name TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS moderation_queue (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER NOT NULL,
        reason TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open',
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS action_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        target TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS bot_commands (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        command TEXT UNIQUE NOT NULL,
        response TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1
    );
    ''')

    cur.executemany('INSERT OR IGNORE INTO users(username, full_name, role, password) VALUES (?, ?, ?, ?)', [
        ('kerim', 'Керим Атадаглов', 'admin', 'demo'),
        ('hemra', 'Хемра Ашыров', 'developer', 'demo'),
        ('moderator', 'Moderator User', 'moderator', 'demo'),
        ('guest', 'Guest User', 'operator', 'demo')
    ])
    cur.executemany('INSERT OR IGNORE INTO channels(name, description, visibility) VALUES (?, ?, ?)', [
        ('engineering-core', 'Основной канал разработки и архитектуры', 'team'),
        ('support-desk', 'Поддержка и обработка пользовательских запросов', 'team'),
        ('moderation', 'Очередь спорных и нежелательных сообщений', 'restricted'),
        ('announcements', 'Системные уведомления и важные объявления', 'public')
    ])
    users = {r['username']: r['id'] for r in cur.execute('SELECT id, username FROM users').fetchall()}
    channels = {r['name']: r['id'] for r in cur.execute('SELECT id, name FROM channels').fetchall()}
    cur.executemany('INSERT OR IGNORE INTO channel_members(user_id, channel_id) VALUES (?, ?)', [
        (users['kerim'], channels['engineering-core']),
        (users['hemra'], channels['engineering-core']),
        (users['kerim'], channels['support-desk']),
        (users['guest'], channels['support-desk']),
        (users['moderator'], channels['moderation']),
        (users['kerim'], channels['announcements']),
        (users['hemra'], channels['announcements'])
    ])
    cur.executemany('INSERT OR IGNORE INTO bot_commands(command, response, active) VALUES (?, ?, ?)', [
        ('/help', 'Доступные команды: /help, /time, /about, /status', 1),
        ('/about', 'Messenger Pro — Linux-система обмена сообщениями с каналами, личными чатами и модерацией.', 1),
        ('/status', 'Система активна. Backend, SQLite, роли, каналы и личные чаты доступны.', 1)
    ])
    if cur.execute('SELECT COUNT(*) FROM direct_chats').fetchone()[0] == 0:
        cur.execute('INSERT INTO direct_chats(user1_id, user2_id) VALUES (?, ?)', (users['kerim'], users['hemra']))
    direct_id = cur.execute('SELECT id FROM direct_chats LIMIT 1').fetchone()[0]
    if cur.execute('SELECT COUNT(*) FROM messages').fetchone()[0] == 0:
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cur.executemany('INSERT INTO messages(channel_id, direct_chat_id, user_id, sender_name, content, kind, status, attachment_name, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', [
            (channels['engineering-core'], None, users['hemra'], 'Хемра', 'Сервер хранения сообщений и структура каналов готовы.', 'user', 'read', None, now),
            (channels['engineering-core'], None, users['kerim'], 'Керим', 'Подключаю Flask-клиент, роли, маршруты, личные чаты и вложения.', 'user', 'read', None, now),
            (None, direct_id, users['hemra'], 'Хемра', 'Личный чат работает. Можно обсуждать модуль хранения отдельно.', 'user', 'delivered', None, now),
            (channels['support-desk'], None, None, 'Bot Assistant', 'Здравствуйте. Напишите /help для списка команд.', 'bot', 'delivered', None, now)
        ])
    conn.commit()
    conn.close()
