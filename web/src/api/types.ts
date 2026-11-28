// Mirrors bookdrill/api/schemas.py.

export type Section = {
  id: number;
  parent_id: number | null;
  position: number;
  level: number;
  title: string;
  enabled: boolean;
  ref: string | null;
  token_count: number;
  chunk_count: number;
  item_count: number;
  lesson_count: number;
  too_short: boolean;
};

export type SectionDetail = Section & { text: string };

export type BookSummary = {
  id: number;
  title: string;
  author: string | null;
  format: string;
  created_at: string;
  section_count: number;
  enabled_count: number;
  generated_count: number;
};

export type Book = BookSummary & { sections: Section[]; active_job_id: number | null };

export type RoleEstimate = {
  role: string;
  provider: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  price_known: boolean;
};

export type Estimate = {
  sections: number;
  chunks: number;
  cached_chunks: number;
  skipped_short: number;
  roles: RoleEstimate[];
  total_usd: number;
  cap_usd: number;
  warnings: string[];
  can_start: boolean;
};

export type Job = {
  id: number;
  book_id: number;
  kind: string;
  status: "pending" | "running" | "done" | "failed" | "stopped";
  progress: number;
  total: number;
  spent_usd: number;
  cap_usd: number;
  error: string | null;
  stats: Record<string, number>;
  created_at: string;
  finished_at: string | null;
};
