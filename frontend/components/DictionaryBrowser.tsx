
import React, { useState, useEffect } from 'react';
import { searchDictionary, getTermDetails } from '../services/apiService';
import { DictionaryEntry, TermDetails } from '../types';
import TermDetailModal from './TermDetailModal';

const DictionaryBrowser: React.FC = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [entries, setEntries] = useState<DictionaryEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [selectedTerm, setSelectedTerm] = useState<string | null>(null);
  const [termDetails, setTermDetails] = useState<TermDetails | null>(null);
  const [termDetailsLoading, setTermDetailsLoading] = useState(false);
  const [isModalOpen, setIsModalOpen] = useState(false);

  useEffect(() => {
    const fetchEntries = async () => {
      setLoading(true);
      setError(null);
      try {
        const result = await searchDictionary(searchTerm, page, 50);
        setEntries(result.entries);
        setTotalPages(result.total_pages);
      } catch (error) {
        console.error('Failed to fetch dictionary:', error);
        setEntries([]);
        setError(error instanceof Error ? error.message : 'אירעה שגיאה בטעינת המילון');
      } finally {
        setLoading(false);
      }
    };

    const timeoutId = setTimeout(() => {
      fetchEntries();
    }, searchTerm ? 300 : 0); // Debounce search

    return () => clearTimeout(timeoutId);
  }, [searchTerm, page]);

  const handleTermClick = async (term: string) => {
    setSelectedTerm(term);
    setTermDetailsLoading(true);
    setIsModalOpen(true);
    setTermDetails(null);
    
    try {
      const details = await getTermDetails(term);
      setTermDetails(details);
    } catch (error) {
      console.error('Failed to fetch term details:', error);
      setError(error instanceof Error ? error.message : 'אירעה שגיאה בטעינת פרטי המונח');
    } finally {
      setTermDetailsLoading(false);
    }
  };

  const handleCloseModal = () => {
    setIsModalOpen(false);
    setSelectedTerm(null);
    setTermDetails(null);
  };

  return (
    <div id="dictionary" className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 p-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">מילון המונחים</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">דפדפו במונחים שסוכני הבינה המלאכותית שלנו מכירים</p>
        </div>
        <div className="relative">
          <input 
            type="text" 
            placeholder="חפשו מונח..." 
            className="w-full md:w-64 pr-10 pl-4 py-2 border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-200 placeholder:text-slate-400 dark:placeholder:text-slate-500 rounded-lg focus:ring-2 focus:ring-indigo-500 dark:focus:ring-indigo-400 focus:border-indigo-500 dark:focus:border-indigo-400 transition-all outline-none"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
          <svg className="w-5 h-5 text-slate-400 dark:text-slate-500 absolute right-3 top-1/2 -translate-y-1/2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
        </div>
      </div>

      {loading ? (
        <div className="py-12 text-center">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 dark:border-indigo-400"></div>
          <p className="mt-4 text-slate-500 dark:text-slate-400">טוען מונחים...</p>
        </div>
      ) : error ? (
        <div className="py-12 text-center">
          <div className="w-12 h-12 bg-red-100 dark:bg-red-900/30 rounded-full flex items-center justify-center mx-auto mb-3 text-red-500 dark:text-red-400">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <p className="text-red-600 dark:text-red-400 font-medium mb-2">אירעה שגיאה</p>
          <p className="text-red-500 dark:text-red-400 text-sm">{error}</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {entries.length > 0 ? (
              entries.map((item, idx) => (
                <button
                  key={`${item.english}-${item.hebrew}-${idx}`}
                  onClick={() => handleTermClick(item.english)}
                  className="flex items-center gap-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-700 hover:bg-indigo-50 dark:hover:bg-indigo-900/30 transition-colors border border-transparent hover:border-indigo-100 dark:hover:border-indigo-800 cursor-pointer text-right w-full min-w-0"
                >
                  <span className="text-sm font-semibold text-indigo-700 dark:text-indigo-400 font-mono tracking-tight max-w-[40%] min-w-0 break-words">{item.english}</span>
                  <svg className="w-4 h-4 text-slate-300 dark:text-slate-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5l7 7-7 7" />
                  </svg>
                  <span className="text-sm font-medium text-slate-800 dark:text-slate-200 text-right flex-1 min-w-0">{item.hebrew}</span>
                </button>
              ))
            ) : (
              <div className="col-span-full py-12 text-center">
                <p className="text-slate-400 dark:text-slate-500">לא נמצאו מונחים תואמים לחיפוש שלך.</p>
              </div>
            )}
          </div>
          
          {totalPages > 1 && (
            <div className="mt-6 flex justify-center gap-2">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-50 dark:hover:bg-slate-600"
              >
                הקודם
              </button>
              <span className="px-4 py-2 text-slate-600 dark:text-slate-400">
                עמוד {page} מתוך {totalPages}
              </span>
              <button
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-50 dark:hover:bg-slate-600"
              >
                הבא
              </button>
            </div>
          )}
        </>
      )}

      <TermDetailModal
        termDetails={termDetails}
        isOpen={isModalOpen}
        onClose={handleCloseModal}
        isLoading={termDetailsLoading}
      />
    </div>
  );
};

export default DictionaryBrowser;
