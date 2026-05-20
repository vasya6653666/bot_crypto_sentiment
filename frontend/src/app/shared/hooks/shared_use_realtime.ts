/**
 * Подписка на realtime-канал WebSocket'а API.
 * Хук открывает соединение один раз и переподписывает при изменении channels.
 */
import { useEffect, useRef } from "react";
import { ApiEndpoints, toWsUrl } from "../api/api_endpoints";
import { authTokenStorage } from "@/app/modules/auth/auth_token_storage";

interface RealtimeMessage<T = unknown> {
  channel: string;
  type: string;
  payload: T;
  ts: string;
}

type Listener = (msg: RealtimeMessage) => void;

class RealtimeBus {
  private socket: WebSocket | null = null;
  private listeners = new Map<string, Set<Listener>>();
  private subscribedChannels = new Set<string>();
  private reconnectTimer: number | null = null;

  ensureConnected() {
    if (this.socket && this.socket.readyState <= WebSocket.OPEN) return;
    const token = authTokenStorage.getAccessToken();
    const url = toWsUrl(`${ApiEndpoints.realtime.ws}?access_token=${token ?? ""}`);
    const socket = new WebSocket(url);
    this.socket = socket;

    socket.onopen = () => {
      // переподписываем все ранее запрошенные каналы
      if (this.subscribedChannels.size > 0) {
        socket.send(
          JSON.stringify({ op: "subscribe", channels: [...this.subscribedChannels] }),
        );
      }
    };

    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data) as RealtimeMessage;
        this.listeners.get(msg.channel)?.forEach((fn) => fn(msg));
      } catch {
        // игнорируем мусор
      }
    };

    socket.onclose = () => {
      this.socket = null;
      // авто-переподключение через 3с
      if (this.reconnectTimer) window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = window.setTimeout(() => this.ensureConnected(), 3000);
    };

    socket.onerror = () => {
      socket.close();
    };
  }

  subscribe(channel: string, listener: Listener): () => void {
    this.ensureConnected();
    if (!this.listeners.has(channel)) this.listeners.set(channel, new Set());
    this.listeners.get(channel)!.add(listener);

    if (!this.subscribedChannels.has(channel)) {
      this.subscribedChannels.add(channel);
      this.send({ op: "subscribe", channels: [channel] });
    }

    return () => {
      this.listeners.get(channel)?.delete(listener);
      if (this.listeners.get(channel)?.size === 0) {
        this.listeners.delete(channel);
        this.subscribedChannels.delete(channel);
        this.send({ op: "unsubscribe", channels: [channel] });
      }
    };
  }

  private send(payload: unknown) {
    if (this.socket && this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(payload));
    }
  }
}

const bus = new RealtimeBus();

/** Подписка одного компонента на канал. Колбэк должен быть стабилен (useCallback). */
export function useRealtime<T = unknown>(
  channel: string,
  onMessage: (msg: RealtimeMessage<T>) => void,
  enabled = true,
) {
  const cbRef = useRef(onMessage);
  cbRef.current = onMessage;

  useEffect(() => {
    if (!enabled) return;
    return bus.subscribe(channel, (msg) => cbRef.current(msg as RealtimeMessage<T>));
  }, [channel, enabled]);
}
