// WebSocket client for live match updates (FR-5.1)
// Falls back to polling when WebSocket unavailable

const WS_BASE = (() => {
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = location.host;
  return `${proto}//${host}/ws/match/`;
})();

export function openMatchSocket(matchId, onMessage, onOpen, onClose, onError) {
  let ws = null;
  let closed = false;

  function connect() {
    if (closed) return;
    ws = new WebSocket(`${WS_BASE}${matchId}`);
    ws.onopen = () => {
      console.log('[WS] Connected to match', matchId);
      if (onOpen) onOpen();
    };
    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        if (data.type === 'match_update' && data.match) {
          onMessage(data.match);
        }
      } catch (_) {
        // ignore invalid messages
      }
    };
    ws.onclose = () => {
      if (!closed) {
        console.log('[WS] Disconnected, will not auto-reconnect (fallback polling handles it)');
        if (onClose) onClose();
      }
    };
    ws.onerror = (err) => {
      console.warn('[WS] Error:', err);
      if (onError) onError(err);
    };
  }

  connect();

  return {
    close() {
      closed = true;
      if (ws) {
        ws.close();
        ws = null;
      }
    },
    send(msg) {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(typeof msg === 'string' ? msg : JSON.stringify(msg));
      }
    },
  };
}