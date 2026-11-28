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

export type CardInfo = { id: number; due: string; state: number; reps: number; lapses: number };

export type Item = {
  id: number;
  type: string;
  payload: Record<string, unknown>;
  source_quote: string | null;
  status: string;
  card: CardInfo | null;
};

export type QueueItem = { card_id: number; item: Item; section_title: string; book_title: string };

export type LessonSummary = {
  id: number;
  title: string;
  section_id: number;
  section_title: string;
  book_id: number;
  book_title: string;
  question_count: number;
  opened_at: string | null;
};

export type Lesson = LessonSummary & { body: string; questions: Item[] };

export type Today = {
  due: QueueItem[];
  due_total: number;
  new_lesson: LessonSummary | null;
  reviewed_today: number;
  opened_today: number;
  lessons_left: number;
};

export type OpenLesson = { lesson: Lesson; queue: QueueItem[] };

export type ReviewResult = {
  card: CardInfo;
  rating: number;
  correct: boolean | null;
  interval_days: number;
};

export type Source = {
  item_id: number;
  book_title: string;
  section_title: string;
  ref: string | null;
  text: string;
  start: number;
  end: number;
};

export type RoadmapSection = {
  section_id: number;
  title: string;
  level: number;
  lessons: {
    id: number;
    title: string;
    status: "new" | "seen" | "skipped";
    questions: number;
    due: number;
  }[];
  incidents: { id: number; title: string; status: "locked" | "ready" | "played" }[];
};
