from flask import Blueprint, redirect, render_template, request, flash, session, url_for, current_app
from .db import get_conn
from datetime import datetime

admin_bp = Blueprint('admin', __name__)

def db():
    return get_conn(current_app.config['DATABASE'])

def require_admin():
    username = session.get('username')
    if not username:
        return redirect(url_for('messenger.login'))
    conn = db()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    if not user or user['role'] != 'admin':
        return 'Access denied: admin only.', 403
    return user

@admin_bp.route('/')
def dashboard():
    check = require_admin()
    if not isinstance(check, type(check)) or not hasattr(check, 'keys'):
        return check
    user = check
    conn = db()
    users = conn.execute('SELECT * FROM users ORDER BY id').fetchall()
    channels = conn.execute('SELECT c.*, COUNT(m.id) AS msg_count FROM channels c LEFT JOIN messages m ON m.channel_id = c.id GROUP BY c.id ORDER BY c.id').fetchall()
    logs = conn.execute('SELECT * FROM action_log ORDER BY id DESC LIMIT 50').fetchall()
    stats = {
        'users': conn.execute('SELECT COUNT(*) AS c FROM users').fetchone()['c'],
        'messages': conn.execute('SELECT COUNT(*) AS c FROM messages').fetchone()['c'],
        'channels': conn.execute('SELECT COUNT(*) AS c FROM channels').fetchone()['c'],
        'flagged': conn.execute('SELECT COUNT(*) AS c FROM moderation_queue WHERE status="open"').fetchone()['c']
    }
    conn.close()
    return render_template('admin/dashboard.html', user=user, users=users, channels=channels, logs=logs, stats=stats)

@admin_bp.route('/delete-user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    check = require_admin()
    if not isinstance(check, type(check)) or not hasattr(check, 'keys'):
        return check
    user = check
    conn = db()
    target = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if target and target['role'] != 'admin':
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.execute('INSERT INTO action_log(actor, action, target, created_at) VALUES (?, ?, ?, ?)',
                     (user['full_name'], 'delete_user', target['full_name'], datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        flash(f'User {target["full_name"]} deleted.')
    else:
        flash('Cannot delete admin accounts.')
    conn.close()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/change-role/<int:user_id>', methods=['POST'])
def change_role(user_id):
    check = require_admin()
    if not isinstance(check, type(check)) or not hasattr(check, 'keys'):
        return check
    user = check
    new_role = request.form.get('role', 'operator')
    conn = db()
    target = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if target:
        conn.execute('UPDATE users SET role = ? WHERE id = ?', (new_role, user_id))
        conn.execute('INSERT INTO action_log(actor, action, target, created_at) VALUES (?, ?, ?, ?)',
                     (user['full_name'], f'role_changed_to_{new_role}', target['full_name'], datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        flash(f'Role updated for {target["full_name"]}.')
    conn.close()
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/delete-channel/<int:channel_id>', methods=['POST'])
def delete_channel(channel_id):
    check = require_admin()
    if not isinstance(check, type(check)) or not hasattr(check, 'keys'):
        return check
    user = check
    conn = db()
    channel = conn.execute('SELECT * FROM channels WHERE id = ?', (channel_id,)).fetchone()
    if channel:
        conn.execute('DELETE FROM channels WHERE id = ?', (channel_id,))
        conn.execute('INSERT INTO action_log(actor, action, target, created_at) VALUES (?, ?, ?, ?)',
                     (user['full_name'], 'delete_channel', channel['name'], datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        flash(f'Channel #{channel["name"]} deleted.')
    conn.close()
    return redirect(url_for('admin.dashboard'))
