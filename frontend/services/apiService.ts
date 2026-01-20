
import { TranslationResult, TermDetails } from "../types";

// Use relative URL in browser (nginx will proxy), absolute URL for SSR
const API_BASE_URL = import.meta.env.VITE_API_URL || (typeof window !== 'undefined' ? '' : 'http://localhost:5000');

export const translateText = async (text: string): Promise<TranslationResult> => {
  try {
    const url = API_BASE_URL ? `${API_BASE_URL}/api/translate` : '/api/translate';
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ text }),
    });

    if (!response.ok) {
      let errorMessage = `Translation failed: ${response.statusText}`;
      try {
        const errorData = await response.json();
        if (errorData.error) {
          errorMessage = errorData.error;
        }
      } catch {
        // If response is not JSON, use statusText
      }
      throw new Error(errorMessage);
    }

    const result = await response.json();
    return {
      original: result.original,
      translated: result.translated,
      changes: result.changes || []
    };
  } catch (error) {
    console.error('Translation error:', error);
    throw error;
  }
};

export const searchDictionary = async (searchTerm: string, page: number = 1, perPage: number = 50) => {
  try {
    const params = new URLSearchParams({
      search: searchTerm,
      page: page.toString(),
      per_page: perPage.toString(),
    });

    const url = API_BASE_URL ? `${API_BASE_URL}/api/dictionary?${params}` : `/api/dictionary?${params}`;
    const response = await fetch(url);
    
    if (!response.ok) {
      let errorMessage = `Dictionary search failed: ${response.statusText}`;
      try {
        const errorData = await response.json();
        if (errorData.error) {
          errorMessage = errorData.error;
        }
      } catch {
        // If response is not JSON, use statusText
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (error) {
    console.error('Dictionary search error:', error);
    throw error;
  }
};

export const getTermDetails = async (term: string): Promise<TermDetails> => {
  try {
    const url = API_BASE_URL ? `${API_BASE_URL}/api/dictionary/term/${encodeURIComponent(term)}` : `/api/dictionary/term/${encodeURIComponent(term)}`;
    const response = await fetch(url);
    
    if (!response.ok) {
      let errorMessage = `Failed to fetch term details: ${response.statusText}`;
      try {
        const errorData = await response.json();
        if (errorData.error) {
          errorMessage = errorData.error;
        }
      } catch {
        // If response is not JSON, use statusText
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (error) {
    console.error('Term details error:', error);
    throw error;
  }
};
