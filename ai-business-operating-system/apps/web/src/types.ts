export type AIMode = 'autonomous' | 'approval' | 'draft' | 'disabled'

export interface User {
  id: string
  email: string
  name: string
  is_active: boolean
}

export interface Business {
  id: string
  name: string
  slug: string
  ai_mode: AIMode
  emergency_stopped: boolean
  settings: Record<string, any>
}

export interface Membership {
  id: string
  business_id: string
  user_id: string
  role: string
}

export interface Customer {
  id: string
  business_id: string
  name: string
  email?: string
  phone?: string
  status: string
  tags: string[]
  notes: string
  preferences: Record<string, any>
  consent: Record<string, any>
  created_at: string
  updated_at: string
}

export interface Conversation {
  id: string
  business_id: string
  customer_id: string
  customer_name?: string
  channel: string
  external_id?: string
  status: string
  subject: string
  last_message?: string
  created_at: string
  updated_at: string
}

export interface Message {
  id: string
  conversation_id: string
  customer_id: string
  direction: 'inbound' | 'outbound'
  channel: string
  body: string
  status: string
  error?: string
  created_at: string
}

export interface Agent {
  key: string
  name: string
  description: string
  mode: AIMode
  enabled: boolean
  permissions: Record<string, any>
}

export interface Integration {
  key: string
  name: string
  provider: string
  description: string
  availability: string
  status: string
  config: Record<string, any>
  last_error?: string
}

export interface Automation {
  id: string
  name: string
  trigger_type: string
  trigger_config: Record<string, any>
  action_type: string
  action_config: Record<string, any>
  enabled: boolean
}

export interface WorkflowRun {
  id: string
  automation_id: string
  status: string
  attempts: number
  error?: string
  result: Record<string, any>
  created_at: string
}

export interface Call {
  id: string
  customer_id: string
  direction: string
  status: string
  phone: string
  scheduled_for?: string
  duration_seconds: number
  outcome?: string
  consent_verified: boolean
  error?: string
  created_at: string
}

export interface AppNotification {
  id: string
  title: string
  body: string
  type: string
  read: boolean
  created_at: string
}

export interface KnowledgeDocument {
  id: string
  filename: string
  content_type: string
  text_content?: string
  status: string
  error?: string
  created_at: string
}

export interface Product {
  id: string
  name: string
  description: string
  price_cents: number
  currency: string
  active: boolean
}

export interface Quote {
  id: string
  customer_id: string
  items: any[]
  total_cents: number
  currency: string
  status: string
  created_at: string
}

export interface FollowUp {
  id: string
  customer_id: string
  channel: string
  scheduled_for: string
  notes: string
  status: string
}

export interface AuditLog {
  id: string
  action: string
  entity_type: string
  entity_id?: string
  meta: Record<string, any>
  created_at: string
}

export interface AnalyticsOverview {
  customers: number
  conversations: number
  calls: number
  quotes_value: number
  currency: string
  daily_events: { date: string; events: number }[]
  channels: { channel: string; count: number }[]
  emergency_stopped: boolean
  ai_mode: AIMode
}
