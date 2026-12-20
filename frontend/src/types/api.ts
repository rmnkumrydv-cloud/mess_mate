// Mirrors backend/app/schemas/api.py and backend/app/models/enums.py.

export type Language = 'en-IN' | 'hi-IN'
export type MealType = 'breakfast' | 'lunch' | 'dinner'
export type Priority = 'normal' | 'high'
export type ComplaintStatus = 'new' | 'acknowledged' | 'in_progress' | 'resolved'
export type Category =
  | 'food_quality'
  | 'contamination'
  | 'hygiene'
  | 'quantity'
  | 'timing'
  | 'staff_behaviour'
  | 'other'

export interface MealMenu {
  meal_type: MealType
  items: string[]
  is_demo: boolean
  updated_at: string
}

export interface MenuResponse {
  date: string
  available: boolean
  meals: MealMenu[]
}

export interface ComplaintPublic {
  ticket_code: string
  category: Category
  meal_type: MealType | null
  dish: string | null
  incident_date: string
  priority: Priority
  status: ComplaintStatus
  admin_note: string | null
  others_reporting: number
  created_at: string
  updated_at: string
}

export interface ComplaintAdmin extends ComplaintPublic {
  id: number
  description: string
  is_demo: boolean
  allowed_statuses: ComplaintStatus[]
}

export interface ComplaintDraft {
  category: Category
  description: string
  meal_type: MealType | null
  dish: string | null
  incident_date: string
  priority: Priority
  similar_ticket: string | null
}

export interface SuggestionDraft {
  suggestion: string
}

export interface PraiseDraft {
  words: string
  dish: string | null
  meal_type: MealType | null
}

export interface SuggestionAdmin {
  id: number
  suggestion: string
  status: 'new' | 'reviewed'
  is_demo: boolean
  created_at: string
}

export interface Issue {
  complaint_ids: number[]
  unanswered_ids: number[]
  people: number
  unanswered_people: number
  category: Category
  meal_type: MealType | null
  dish: string | null
  incident_date: string
  priority: Priority
  is_open: boolean
  can_resolve: boolean
  quotes: string[]
  last_note: string | null
  is_demo: boolean
}

export interface SafetyAlert {
  incident_date: string
  meal_type: MealType
  people: number
  dishes: string[]
  quotes: string[]
}

export interface IssuesResponse {
  alerts: SafetyAlert[]
  issues: Issue[]
  top_dishes: { dish: string; complaints: number; days: number }[]
  liked_dishes: { dish: string; times: number }[]
}

export interface Briefing {
  opening: string
  praise: { ids: number[]; people: number; dishes: string[]; quotes: string[]; spoken: string } | null
  issues: (Issue & { spoken: string })[]
  not_read: number
  alerts: SafetyAlert[]
}

export type HeardIntent = 'yes' | 'no' | 'skip' | 'repeat' | 'stop' | 'other'

export interface Overview {
  total_complaints: number
  new: number
  acknowledged: number
  in_progress: number
  resolved: number
  high_priority: number
  total_suggestions: number
}

export interface Health {
  status: 'ok' | 'degraded'
  database: boolean
  llm_configured: boolean
  admin_configured: boolean
  today: string
}

export interface ChatRequest {
  session_id: string
  message: string
  language: Language
  history: { role: 'user' | 'assistant'; content: string }[]
  message_id: string
}

/** The structured result of a turn. `type` says what shape `data` has. */
export type ChatResult =
  | { type: 'menu_found' | 'menu_unavailable'; data: MenuResponse }
  | { type: 'complaint_draft'; data: ComplaintDraft }
  | { type: 'suggestion_draft'; data: SuggestionDraft }
  | { type: 'praise_draft'; data: PraiseDraft }
  | { type: 'complaint_created' | 'complaint_status'; data: ComplaintPublic }
  | {
      type:
        | 'complaint_cancelled'
        | 'complaint_not_found'
        | 'suggestion_created'
        | 'suggestion_cancelled'
        | 'praise_created'
        | 'praise_cancelled'
      data: unknown
    }

export interface ChatResponse {
  reply: string
  action: { type: ChatResult['type']; success: boolean } | null
  data: unknown
}
