export type Presence = 'idle' | 'listen' | 'think' | 'speak' | 'error'

export type Profile = {
  key: string
  label: string
  description: string
  extra: string
  available: boolean
  state: 'ready' | 'missing'
  missing_python: string[]
  missing_commands: string[]
}

export type SystemInfo = {
  available: boolean
  platform?: string
  cpu_percent?: number
  memory_percent?: number
  disk_percent?: number
  network_sent?: number
  network_recv?: number
  boot?: string
  message?: string
}

export type ProviderInfo = {
  provider: string
  model: string
  online: boolean
  supported: string[]
  key_configured: boolean
}

export type VisionInfo = {
  enabled: boolean
  text: string
  error: string | null
  updated_at: number | null
}

export type MetricsInfo = {
  total: number
  successful: number
  failed: number
  last_action: string | null
  last_at: string | null
}

export type Dashboard = {
  ok: boolean
  clock: string
  system: SystemInfo
  metrics: MetricsInfo
  vision: VisionInfo
  speech_available: boolean
  provider: ProviderInfo
  memory: { preferences: Record<string, string>; facts: string[] }
  pending_action: string | null
  presence: Presence
}

export type BridgeEvent = {
  id: number
  kind: string
  at: number
  value?: Presence
  code?: string
  message?: string
  text?: string
  error?: string
  enabled?: boolean
}

export type ChatMessage = {
  id: number
  role: 'jarvis' | 'user'
  text: string
  at: string
  level?: string
  pending_action?: string | null
}

export type Reply = {
  ok: boolean
  text: string
  level: string
  kind: string
  pending_action: string | null
  metrics: MetricsInfo
}

export type ApiResponse = Record<string, unknown>
