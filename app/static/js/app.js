// Auto-resize textarea
document.querySelectorAll('textarea').forEach(el => {
  el.addEventListener('input', () => {
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 180) + 'px';
  });
});

// WebSocket live chat
const channelInput = document.querySelector('input[name="channel_id"]');
const messagesBox = document.querySelector('.messages-box');
const composer = document.querySelector('.composer textarea');

if (channelInput && messagesBox) {
  const socket = io();
  const channelId = channelInput.value;
  const senderEl = document.querySelector('.userbox strong');
  const sender = senderEl ? senderEl.textContent.trim() : 'User';

  socket.emit('join', { channel_id: channelId });

  socket.on('message_received', (data) => {
    const div = document.createElement('div');
    div.className = 'msg live';
    div.innerHTML = `
      <div class="msg-meta"><strong>${data.sender}</strong><span>${data.time}</span></div>
      <div class="msg-body">${data.content}</div>
      <div class="msg-status live-badge">● live · ${data.status}</div>
    `;
    messagesBox.appendChild(div);
    messagesBox.scrollTop = messagesBox.scrollHeight;
  });

  const composerForm = document.querySelector('.composer');
  if (composerForm) {
    composerForm.addEventListener('submit', () => {
      const content = composer ? composer.value.trim() : '';
      if (content) {
        socket.emit('new_message', { channel_id: channelId, sender: sender, content: content });
      }
    });
  }
}
