/** DTO домена subscribers. */
import type { Page } from "@/app/shared/api/api_types";

export interface Subscriber {
  chatId: number;
  username: string | null;
  firstName: string | null;
  lastName: string | null;
  languageCode: string | null;
  isAdmin: boolean;
  isBlockedByUser: boolean;
  notificationsEnabled: boolean;
  subscribedAt: string;
  lastMessageAt: string | null;
  lastSeenAt: string | null;
}

export type SubscribersPage = Page<Subscriber>;

export interface SubscribersStats {
  total: number;
  active: number;
  blocked: number;
  admins: number;
  new24h: number;
  new7d: number;
}

export interface SubscriberPatch {
  notificationsEnabled?: boolean;
  isAdmin?: boolean;
}

export type BroadcastStatus =
  | "queued"
  | "sending"
  | "done"
  | "partial_failure"
  | "failed";

export interface Broadcast {
  id: string;
  text: string;
  status: BroadcastStatus;
  recipientsTotal: number;
  recipientsDelivered: number;
  recipientsFailed: number;
  startedAt: string | null;
  finishedAt: string | null;
  createdAt: string;
}

export interface BroadcastDelivery {
  chatId: number;
  delivered: boolean;
  errorCode: string | null;
  errorMessage: string | null;
  createdAt: string;
}

export interface BroadcastDetail extends Broadcast {
  deliveries: BroadcastDelivery[];
}
