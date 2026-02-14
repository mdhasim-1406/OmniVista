import { useEffect, useRef, useState } from "react";

type WsMessage = { type: string; data: Record<string, unknown> };

export function useWebSocket(investigationId: string | null) {
  const socketRef = useRef<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [messages, setMessages] = useState<WsMessage[]>([]);
  const [lastMessage, setLastMessage] = useState<WsMessage | null>(null);

  useEffect(() => {
    if (!investigationId) return;

    let reconnectTimer: number | null = null;

    const connect = () => {
      const socket = new WebSocket(`ws://localhost:8000/ws/investigations/${investigationId}`);
      socketRef.current = socket;

      socket.onopen = () => setIsConnected(true);
      socket.onclose = () => {
        setIsConnected(false);
        reconnectTimer = window.setTimeout(connect, 2000);
      };
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data) as WsMessage;
        setLastMessage(message);
        setMessages((prev) => [...prev, message]);
      };
    };

    connect();

    return () => {
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      socketRef.current?.close();
    };
  }, [investigationId]);

  return { isConnected, lastMessage, messages };
}
