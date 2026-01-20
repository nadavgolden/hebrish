import React from 'react';
import { TermDetails } from '../types';

interface TermDetailModalProps {
  termDetails: TermDetails | null;
  isOpen: boolean;
  onClose: () => void;
  isLoading?: boolean;
}

const TermDetailModal: React.FC<TermDetailModalProps> = ({ termDetails, isOpen, onClose, isLoading = false }) => {
  if (!isOpen) return null;

  return (
    <div 
      className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4"
      onClick={onClose}
    >
      <div 
        className="bg-white rounded-2xl shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 bg-white border-b border-slate-200 px-6 py-4 flex items-center justify-between">
          <h3 className="text-xl font-bold text-slate-900">פרטי המונח</h3>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600 transition-colors"
          >
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="p-6 space-y-6">
          {isLoading ? (
            <div className="py-12 text-center">
              <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600"></div>
              <p className="mt-4 text-slate-500">טוען פרטי מונח...</p>
            </div>
          ) : termDetails ? (
            <>
              <div>
                <h4 className="text-sm font-semibold text-slate-500 mb-2">מונח באנגלית</h4>
                <p className="text-lg font-medium text-slate-900">{termDetails.term}</p>
              </div>

          <div>
            <h4 className="text-sm font-semibold text-slate-500 mb-2">תרגומים לעברית</h4>
            <div className="space-y-2">
              {termDetails.hebrew_translations.map((translation, idx) => (
                <div 
                  key={idx}
                  className="p-3 bg-slate-50 rounded-lg text-right text-lg font-medium text-slate-800"
                >
                  {translation}
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="text-sm font-semibold text-slate-500 mb-3">
              מילונים זמינים ({termDetails.total_dictionaries})
            </h4>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {termDetails.dictionaries.slice(0, 10).map((dict, idx) => (
                <div 
                  key={idx}
                  className="p-3 bg-slate-50 rounded-lg hover:bg-indigo-50 transition-colors"
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-grow text-right">
                      <p className="font-medium text-slate-900">{dict.name}</p>
                      {dict.genre && (
                        <p className="text-sm text-slate-500 mt-1">{dict.genre}</p>
                      )}
                      {dict.keywords && (
                        <p className="text-xs text-slate-400 mt-1">{dict.keywords}</p>
                      )}
                    </div>
                    {dict.url && (
                      <a
                        href={dict.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex-shrink-0 text-indigo-600 hover:text-indigo-800 text-sm font-medium whitespace-nowrap"
                      >
                        צפה במילון →
                      </a>
                    )}
                  </div>
                </div>
              ))}
              {termDetails.dictionaries.length > 10 && (
                <p className="text-sm text-slate-500 text-center py-2">
                  ועוד {termDetails.dictionaries.length - 10} מילונים...
                </p>
              )}
            </div>
          </div>

          <div className="pt-4 border-t border-slate-200">
            <a
              href={termDetails.search_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-medium"
            >
              <span>חפש באתר האקדמיה ללשון העברית</span>
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
              </svg>
            </a>
          </div>
            </>
          ) : (
            <div className="py-12 text-center">
              <p className="text-slate-500">לא נמצאו פרטים למונח זה</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default TermDetailModal;
