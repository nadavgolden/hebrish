
export interface DictionaryEntry {
  english: string;
  hebrew: string;
  category?: string;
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
