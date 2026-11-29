export type Presence = 'idle' | 'listen' | 'think' | 'speak' | 'error'

export type Profile = {
  key: string
  label: string
  description: string
  extra: string
  required?: boolean
  available: boolean
  state: 'ready' | 'missing'
  missing_python: string[]
  missing_commands: string[]
}

export type ModuleRecord = {
  operation: string
  status: 'ok' | 'failed'
  code: string
  message: string
  at: string
}

export type ModuleManifest = {
  version: number
  onboarding_done: boolean
  selected: string[]
  records: Record<string, ModuleRecord[]>
  updated_at: string | null
  path: string
}

export type ModuleInfo = {
  ok: boolean
  profiles: Profile[]
  python: string
  last_install: Record<string, unknown> | null
  manifest: ModuleManifest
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

export type MissionStep = {
  label: string
  tool: string | null
  args: Record<string, unknown>
  message?: string
  status: 'pending' | 'done' | 'failed' | 'undone'
  result?: string
}

export type MissionInfo = {
  id: string | null
  state: 'idle' | 'running' | 'done' | 'cancelled'
  steps: MissionStep[]
  index: number
  text: string
}

export type TaskItem = {
  id: string
  text: string
  done: boolean
  created: string
}

export type ToolsInfo = {
  ok: boolean
  data_dir: string
  notes: number
  tasks: TaskItem[]
  reminders: { id: string; text: string; due: string; created: string }[]
  events: { uid: string; title: string; start: string; minutes: number }[]
  calendar_exported: boolean
}

export type AuditEntry = {
  at: string
  event: string
  detail: string
  [key: string]: unknown
}

export type ModelInfo = {
  ok: boolean
  current_model: string
  current_voice: string
  ollama: string[]
  voices: { name: string; path: string }[]
}

export type HotkeyInfo = {
  ok: boolean
  combo: string
  available: boolean
  active: boolean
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
  mission: MissionInfo
  tools: ToolsInfo
  history_count: number
  pending_action: string | null
  presence: Presence
}

export type BridgeEvent = {
  id: number
  kind: string
  at: number
  value?: Presence | string | boolean
  code?: string
  message?: string
  text?: string
  error?: string
  enabled?: boolean
  level?: number
  ok?: boolean
  mission?: MissionInfo
  task_id?: string
}

export type BridgeTask = {
  id: string
  kind: string
  target: string
  status: 'running' | 'cancelling' | 'done' | 'failed' | 'cancelled'
  message: string
  result?: { ok?: boolean; code?: string; message?: string } | null
  started_at: number
  finished_at?: number | null
}

export type ChatMessage = {
  id: number
  role: 'jarvis' | 'user'
  text: string
  at: string
  level?: string
  pending_action?: string | null
  streaming?: boolean
  mission?: MissionInfo | null
}

export type Reply = {
  ok: boolean
  text: string
  level: string
  kind: string
  pending_action: string | null
  confirmation_token?: string | null
  metrics: MetricsInfo
  mission?: MissionInfo | null
}

export type ApiResponse = Record<string, unknown>
