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
