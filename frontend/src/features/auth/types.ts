export interface AuthUser {
  id: string;
  email: string;
}

export interface DeviceSession {
  family_id: string;
  user_agent: string | null;
  created_at: string;
  last_used_at: string;
  idle_expires_at: string;
  absolute_expires_at: string;
  is_current: boolean;
}

export interface AuthError {
  code: string;
  message: string;
}
