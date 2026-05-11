from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from .db import get_conn
from datetime import datetime
from werkzeug.utils import secure_filename
import os

bp = Blueprint('messenger', __name__)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'txt', 'docx'}


def db():
    return get_conn(current_app.config['DATABASE'])


def get_current_user():
    username = session.get('username')
    if not username:
        return None
    conn = db()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    return user


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def run_bot_workflow(conn, channel_id, content):
    text = content.strip().lower()
    if text == '/time':
        response = f"Текущее серверное время: {datetime.now().strftime('%H:%M:%S')}"
    else:
        cmd = conn.execute('SELECT response FROM bot_commands WHERE command = ? AND active = 1', (text,)).fetchone()
        response = cmd['response'] if cmd else None
    if response and channel_id:
        conn.execute('INSERT INTO messages(channel_id, direct_chat_id, user_id, sender_name, content, kind, status, attachment_name, created_at) VALUES (?, NULL, NULL, ?, ?, ?, ?, NULL, ?)',
                     (channel_id, 'Bot Assistant', response, 'bot', 'delivered', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))


def should_flag_message(content):
    banned = ['spam', 'hack', 'abuse']
    content_low = content.lower()
    return next((w for w in banned if w in content_low), None)


def create_message(conn, *, channel_id=None, direct_chat_id=None, user_id=None, sender_name='', content='', kind='user', status='sent', attachment_name=None):
    conn.execute('INSERT INTO messages(channel_id, direct_chat_id, user_id, sender_name, content, kind, status, attachment_name, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                 (channel_id, direct_chat_id, user_id, sender_name, content, kind, status, attachment_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))


@bp.route('/')
def index():
    return redirect(url_for('messenger.dashboard')) if session.get('username') else redirect(url_for('messenger.login'))


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip().lower()
        full_name = request.form.get('full_name', '').strip()
        password = request.form.get('password', '').strip()
        role = request.form.get('role', 'operator')
        if not username or not full_name or not password:
            flash('Заполните все поля регистрации.')
            return render_template('register.html')
        conn = db()
        if conn.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone():
            conn.close()
            flash('Такой username уже существует.')
            return render_template('register.html')
        conn.execute('INSERT INTO users(username, full_name, role, password) VALUES (?, ?, ?, ?)', (username[:40], full_name[:80], role[:30], password[:80]))
        conn.commit()
        conn.close()
        flash('Регистрация завершена. Теперь войдите в систему.')
        return redirect(url_for('messenger.login'))
    return render_template('register.html')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        conn = db()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password)).fetchone()
        conn.close()
        if user:
            session['username'] = user['username']
            return redirect(url_for('messenger.dashboard'))
        flash('Неверные данные для входа.')
    return render_template('login.html')


@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('messenger.login'))


@bp.route('/dashboard')
def dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    channels = conn.execute('SELECT * FROM channels ORDER BY id').fetchall()
    active_channel_id = request.args.get('channel_id', type=int) or channels[0]['id']
    query = request.args.get('q', '').strip()
    sql = 'SELECT * FROM messages WHERE channel_id = ?'
    params = [active_channel_id]
    if query:
        sql += ' AND (content LIKE ? OR sender_name LIKE ? OR IFNULL(attachment_name, "") LIKE ? )'
        params += [f'%{query}%', f'%{query}%', f'%{query}%']
    sql += ' ORDER BY id ASC'
    messages = conn.execute(sql, params).fetchall()
    members = conn.execute('SELECT u.* FROM users u JOIN channel_members cm ON cm.user_id = u.id WHERE cm.channel_id = ? ORDER BY u.full_name', (active_channel_id,)).fetchall()
    directs = conn.execute('''
        SELECT dc.id,
               CASE WHEN dc.user1_id = ? THEN u2.full_name ELSE u1.full_name END AS peer_name
        FROM direct_chats dc
        JOIN users u1 ON u1.id = dc.user1_id
        JOIN users u2 ON u2.id = dc.user2_id
        WHERE dc.user1_id = ? OR dc.user2_id = ?
        ORDER BY dc.id
    ''', (user['id'], user['id'], user['id'])).fetchall()
    stats = {
        'users': conn.execute('SELECT COUNT(*) AS c FROM users').fetchone()['c'],
        'messages': conn.execute('SELECT COUNT(*) AS c FROM messages').fetchone()['c'],
        'channels': conn.execute('SELECT COUNT(*) AS c FROM channels').fetchone()['c'],
        'flagged': conn.execute('SELECT COUNT(*) AS c FROM moderation_queue WHERE status = "open"').fetchone()['c']
    }
    conn.close()
    return render_template('dashboard.html', user=user, channels=channels, active_channel_id=active_channel_id, messages=messages, members=members, stats=stats, query=query, directs=directs)


@bp.route('/send-message', methods=['POST'])
def send_message():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    channel_id = request.form.get('channel_id', type=int)
    content = request.form.get('content', '').strip()
    file = request.files.get('attachment')
    attachment_name = None
    if file and file.filename:
        if allowed_file(file.filename):
            filename = secure_filename(file.filename)
            stamped = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], stamped))
            attachment_name = stamped
        else:
            flash('Недопустимый формат файла.')
            return redirect(url_for('messenger.dashboard', channel_id=channel_id))
    if not content and not attachment_name:
        flash('Добавьте текст или вложение.')
        return redirect(url_for('messenger.dashboard', channel_id=channel_id))
    conn = db()
    create_message(conn, channel_id=channel_id, user_id=user['id'], sender_name=user['full_name'], content=(content or '[Вложение]')[:500], kind='user', status='sent', attachment_name=attachment_name)
    conn.execute('UPDATE messages SET status = ? WHERE id = (SELECT MAX(id) FROM messages)', ('delivered',))
    flagged = should_flag_message(content or '')
    if flagged:
        msg_id = conn.execute('SELECT MAX(id) FROM messages').fetchone()[0]
        conn.execute('INSERT INTO moderation_queue(message_id, reason, status, created_at) VALUES (?, ?, ?, ?)', (msg_id, f'Найдено ключевое слово: {flagged}', 'open', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    run_bot_workflow(conn, channel_id, content or '')
    conn.commit()
    conn.close()
    return redirect(url_for('messenger.dashboard', channel_id=channel_id))


@bp.route('/direct-chat/<int:chat_id>')
def direct_chat(chat_id):
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    chat = conn.execute('SELECT * FROM direct_chats WHERE id = ?', (chat_id,)).fetchone()
    messages = conn.execute('SELECT * FROM messages WHERE direct_chat_id = ? ORDER BY id ASC', (chat_id,)).fetchall()
    peer = conn.execute('''
        SELECT CASE WHEN dc.user1_id = ? THEN u2.full_name ELSE u1.full_name END AS peer_name
        FROM direct_chats dc JOIN users u1 ON u1.id = dc.user1_id JOIN users u2 ON u2.id = dc.user2_id WHERE dc.id = ?
    ''', (user['id'], chat_id)).fetchone()
    conn.close()
    return render_template('direct_chat.html', user=user, chat=chat, messages=messages, peer=peer)


@bp.route('/send-direct/<int:chat_id>', methods=['POST'])
def send_direct(chat_id):
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    content = request.form.get('content', '').strip()
    if not content:
        flash('Личное сообщение не может быть пустым.')
        return redirect(url_for('messenger.direct_chat', chat_id=chat_id))
    conn = db()
    create_message(conn, direct_chat_id=chat_id, user_id=user['id'], sender_name=user['full_name'], content=content[:500], kind='user', status='read')
    conn.commit()
    conn.close()
    return redirect(url_for('messenger.direct_chat', chat_id=chat_id))


@bp.route('/edit-message/<int:message_id>', methods=['GET', 'POST'])
def edit_message(message_id):
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    message = conn.execute('SELECT * FROM messages WHERE id = ?', (message_id,)).fetchone()
    if not message:
        conn.close()
        flash('Сообщение не найдено.')
        return redirect(url_for('messenger.dashboard'))
    if message['user_id'] != user['id']:
        conn.close()
        flash('Можно редактировать только свои сообщения.')
        return redirect(url_for('messenger.dashboard', channel_id=message['channel_id'] or 1))
    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        if content:
            conn.execute('UPDATE messages SET content = ?, status = ? WHERE id = ?', (content[:500], 'edited', message_id))
            conn.commit()
            conn.close()
            flash('Сообщение обновлено.')
            return redirect(url_for('messenger.dashboard', channel_id=message['channel_id'] or 1))
    conn.close()
    return render_template('edit_message.html', user=user, message=message)


@bp.route('/delete-message/<int:message_id>', methods=['POST'])
def delete_message(message_id):
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    message = conn.execute('SELECT * FROM messages WHERE id = ?', (message_id,)).fetchone()
    if not message:
        conn.close()
        flash('Сообщение не найдено.')
        return redirect(url_for('messenger.dashboard'))
    if message['user_id'] != user['id'] and user['role'] not in ('admin', 'moderator'):
        conn.close()
        flash('Недостаточно прав для удаления.')
        return redirect(url_for('messenger.dashboard', channel_id=message['channel_id'] or 1))
    redirect_channel = message['channel_id'] or 1
    conn.execute('DELETE FROM messages WHERE id = ?', (message_id,))
    conn.commit()
    conn.close()
    flash('Сообщение удалено.')
    return redirect(url_for('messenger.dashboard', channel_id=redirect_channel))


@bp.route('/channels', methods=['GET', 'POST'])
def channels():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    if request.method == 'POST':
        name = request.form.get('name', '').strip().lower().replace(' ', '-')
        description = request.form.get('description', '').strip()
        visibility = request.form.get('visibility', 'team')
        if name and description:
            conn.execute('INSERT INTO channels(name, description, visibility) VALUES (?, ?, ?)', (name[:80], description[:255], visibility))
            conn.commit()
    channels = conn.execute('SELECT * FROM channels ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('channels.html', user=user, channels=channels)


@bp.route('/roles')
def roles():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    users = conn.execute('SELECT * FROM users ORDER BY id').fetchall()
    conn.close()
    return render_template('roles.html', user=user, users=users)


@bp.route('/moderation', methods=['GET', 'POST'])
def moderation():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    if request.method == 'POST':
        queue_id = request.form.get('queue_id', type=int)
        action = request.form.get('action')
        conn.execute('UPDATE moderation_queue SET status = ? WHERE id = ?', ('resolved' if action == 'approve' else 'rejected', queue_id))
        conn.commit()
    items = conn.execute('SELECT mq.id, mq.reason, mq.status, mq.created_at, m.content, m.sender_name FROM moderation_queue mq JOIN messages m ON m.id = mq.message_id ORDER BY mq.id DESC').fetchall()
    conn.close()
    return render_template('moderation.html', user=user, items=items)


@bp.route('/bot-workflows', methods=['GET', 'POST'])
def bot_workflows():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    if request.method == 'POST':
        command = request.form.get('command', '').strip().lower()
        response = request.form.get('response', '').strip()
        if command and response:
            conn.execute('INSERT OR REPLACE INTO bot_commands(command, response, active) VALUES (?, ?, 1)', (command[:60], response[:400]))
            conn.commit()
    commands = conn.execute('SELECT * FROM bot_commands ORDER BY command').fetchall()
    conn.close()
    return render_template('bot_workflows.html', user=user, commands=commands)


@bp.route('/analytics')
def analytics():
    user = get_current_user()
    if not user:
        return redirect(url_for('messenger.login'))
    conn = db()
    channel_stats = conn.execute('SELECT c.name, COUNT(m.id) AS total FROM channels c LEFT JOIN messages m ON m.channel_id = c.id GROUP BY c.id ORDER BY total DESC').fetchall()
    role_stats = conn.execute('SELECT role, COUNT(*) AS total FROM users GROUP BY role ORDER BY total DESC').fetchall()
    status_stats = conn.execute('SELECT status, COUNT(*) AS total FROM messages GROUP BY status ORDER BY total DESC').fetchall()
    conn.close()
    return render_template('analytics.html', user=user, channel_stats=channel_stats, role_stats=role_stats, status_stats=status_stats)
