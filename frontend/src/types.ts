export type RoleCode = 'client' | 'agent' | 'magasinier' | 'livreur' | 'caisse' | 'gerant'

export interface User {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  phone: string
  is_active: boolean
  role_codes: RoleCode[]
}

export interface Category {
  id: number
  name: string
  description: string
  is_active: boolean
  position: number
}

export interface Article {
  id: number
  reference: string
  name: string
  category: number
  category_name: string
  description: string
  photo: string | null
  unit: string
  replacement_value: number
  stock_tracking: string
  stock_tracking_display: string
  is_active: boolean
  current_price: number
}

export interface PackComponent {
  id: number
  article: number
  article_name: string
  article_reference: string
  quantity: number
  unit_price: number
}

export interface Pack {
  id: number
  reference: string
  name: string
  description: string
  photo: string | null
  price_ttc: number
  is_active: boolean
  components: PackComponent[]
  components_unit_total: number
  replacement_value: number
}

export interface Client {
  id: number
  type: string
  type_display: string
  name: string
  phone: string
  email: string
  address: string
  contact_name: string
  contact_phone: string
  professional_id: string
  payment_terms: string
  is_professional_account: boolean
  notes: string
  is_active: boolean
  user: number | null
}

export interface Stock {
  id: number
  article: number
  article_reference: string
  article_name: string
  usable: number
  out: number
  in_control: number
  in_repair: number
  lost: number
  out_of_service: number
  low_threshold: number
  total_owned: number
  serviceable: number
  is_low: boolean
  updated_at: string
}

export interface ReservationLine {
  id?: number
  article: number | null
  pack: number | null
  label: string
  quantity: number
  unit_price?: number
  line_total?: number
  is_pack?: boolean
}

export interface ReservationEvent {
  id?: number
  nature: string
  nature_display?: string
  date: string
  address: string
  guest_count: number
  onsite_contact: string
  onsite_phone: string
  delivery_at: string | null
  pickup_at: string | null
  delivery_included: boolean
  install_included: boolean
  cleaning_included: boolean
  insurance_required: boolean
  notes: string
}

export interface Reservation {
  id: number
  code: string
  client: number
  client_name: string
  event: ReservationEvent | null
  status: string
  status_display: string
  logistics_status: string
  logistics_status_display: string
  start: string
  end: string
  option_expires_at: string | null
  notes: string
  lines: ReservationLine[]
  total_location?: number
  is_committing: boolean
  created_at: string
}

export interface Payment {
  id: number
  reservation: number
  kind: string
  kind_display: string
  method: string
  method_display: string
  amount: number
  reference: string
  receipt_number: string
  note: string
  is_reversal: boolean
  created_at: string
}

export interface FinancialSummary {
  total_location: number
  deposit_amount: number
  balance_amount: number
  caution_amount: number
  pickup_total: number
  extra_total: number
  invoiced_total: number
  deposit_paid: number
  balance_paid: number
  revenue_collected: number
  balance_due: number
  caution: { due: number; received: number; refunded: number; retained: number; held: number }
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
