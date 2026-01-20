
export interface DictionaryEntry {
  english: string;
  hebrew: string;
  category?: string;
}

export interface DictionaryInfo {
  code: string;
  name: string;
  url: string;
  genre?: string;
  keywords?: string;
}

export interface TermDetails {
  term: string;
  normalized_term: string;
  hebrew_translations: string[];
  dictionaries: DictionaryInfo[];
  total_dictionaries: number;
  search_url: string;
}

export interface TranslationResult {
  original: string;
  translated: string;
  changes: Array<{
    from: string;
    to: string;
  }>;
}

export enum AppStatus {
  IDLE = 'IDLE',
  LOADING = 'LOADING',
  SUCCESS = 'SUCCESS',
  ERROR = 'ERROR'
}
