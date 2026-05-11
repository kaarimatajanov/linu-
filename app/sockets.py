from datetime import datetime
from flask_socketio import emit, join_room, leave_room
from . import socketio


@socketio.on('join')
def on_join(data):
    room = f"channel_{data.get('channel_id', 1)}"
    join_room(room)
    emit('status', {'msg': f'Joined {room}'}, room=room)


@socketio.on('leave')
def on_leave(data):
    room = f"channel_{data.get('channel_id', 1)}"
    leave_room(room)


@socketio.on('new_message')
def on_new_message(data):
    room = f"channel_{data.get('channel_id', 1)}"
    emit('message_received', {
        'sender': data.get('sender', 'Unknown'),
        'content': data.get('content', ''),
        'status': 'delivered',
        'time': datetime.now().strftime('%H:%M:%S')
    }, room=room)
