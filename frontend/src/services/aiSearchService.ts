import { apiRequest, jsonBody } from './apiClient';

export interface ParsedSearchFilters {
  intent: 'search' | 'compare' | 'rent_trends';
  localities: string[];
  city?: string | null;
  bedrooms?: number | null;
  budget_min?: number | null;
  budget_max?: number | null;
  furnishing_status?: 'furnished' | 'semi-furnished' | 'unfurnished' | null;
  property_type?: 'apartment' | 'house' | 'studio' | 'pg' | 'room' | 'other' | null;
  landmark?: string | null;
  keywords: string[];
}

export interface PropertyMatchCard {
  id: string;
  title: string;
  price: string;
  monthly_rent: number;
  location: string;
  locality?: string | null;
  city: string;
  beds: string;
  bedrooms: number;
  furnishing_status?: string | null;
  property_type: string;
  matchScore: number;
  badge?: string | null;
  match_reasons?: string[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  created_at?: string;
  parsed_filters?: ParsedSearchFilters | null;
  properties?: PropertyMatchCard[];
}

export type HistoryCategory = 'Today' | 'Yesterday' | 'Previous 7 Days' | 'Older';

export interface HistoryItem {
  id: string;
  title: string;
  preview_prompt: string;
  category: HistoryCategory;
  timestamp: string;
  created_at: string;
  updated_at: string;
}

export interface SearchSessionDetail extends HistoryItem {
  messages: ChatMessage[];
}

export interface AISearchQueryResponse {
  session: HistoryItem;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

export const AISearchService = {
  async query(
    token: string,
    query: string,
    sessionId?: string | null,
  ): Promise<AISearchQueryResponse> {
    return apiRequest<AISearchQueryResponse>('/ai-search/query', {
      method: 'POST',
      token,
      ...jsonBody({
        query,
        session_id: sessionId || null,
      }),
    });
  },

  async listHistory(token: string, search?: string): Promise<HistoryItem[]> {
    const params = search?.trim() ? `?q=${encodeURIComponent(search.trim())}` : '';
    return apiRequest<HistoryItem[]>(`/ai-search/history${params}`, {
      token,
    });
  },

  async getSession(token: string, sessionId: string): Promise<SearchSessionDetail> {
    return apiRequest<SearchSessionDetail>(`/ai-search/history/${encodeURIComponent(sessionId)}`, {
      token,
    });
  },

  async saveSession(token: string, title: string, previewPrompt: string): Promise<HistoryItem> {
    return apiRequest<HistoryItem>('/ai-search/history', {
      method: 'POST',
      token,
      ...jsonBody({
        title,
        preview_prompt: previewPrompt,
      }),
    });
  },

  async deleteSession(token: string, sessionId: string): Promise<void> {
    await apiRequest<void>(`/ai-search/history/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
      token,
    });
  },

  async clearHistory(token: string): Promise<void> {
    await apiRequest<void>('/ai-search/history', {
      method: 'DELETE',
      token,
    });
  },
};
