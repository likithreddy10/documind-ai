export type User = { id: string; name: string; email: string };
export type Doc = { id: string; name: string; kind: string; status: string; pages: number; created_at: string };
export type Session = { id: string; title: string; created_at: string; message_count: number };
export type Citation = { id: string; document_id: string; document_name: string; kind: string; page: number; chunk_id: string; supporting_text: string; similarity_score: number; question?: string; answer?: string };
export type Message = { id: string; role: 'user' | 'assistant'; text: string; created_at: string; citations: Citation[] };
export type Stats = { total_documents: number; total_conversations: number; documents: Doc[]; sessions: Session[] };
