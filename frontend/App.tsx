
import React, { useState, useCallback } from 'react';
import Header from './components/Header';
import DictionaryBrowser from './components/DictionaryBrowser';
import { translateText } from './services/apiService';
import { AppStatus, TranslationResult } from './types';

const App: React.FC = () => {
  const [inputText, setInputText] = useState('');
  const [status, setStatus] = useState<AppStatus>(AppStatus.IDLE);
  const [result, setResult] = useState<TranslationResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [copySuccess, setCopySuccess] = useState(false);

  const handleTranslate = useCallback(async () => {
    if (!inputText.trim()) return;

    setStatus(AppStatus.LOADING);
    setErrorMessage(null);
    
    try {
      const translation = await translateText(inputText);
      setResult(translation);
      setStatus(AppStatus.SUCCESS);
    } catch (error) {
      console.error('Translation error:', error);
      setErrorMessage('אירעה שגיאה בתהליך העיברות. אנא נסו שוב מאוחר יותר.');
      setStatus(AppStatus.ERROR);
    }
  }, [inputText]);

  const clearResult = () => {
    setResult(null);
    setStatus(AppStatus.IDLE);
    setInputText('');
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 dark:bg-slate-900">
      <Header />
      
      <main className="flex-grow container max-w-5xl mx-auto px-4 py-8 md:py-12">
        <section className="text-center mb-12">
          <h2 className="text-3xl md:text-5xl font-extrabold text-slate-900 dark:text-white mb-4 tracking-tight">
            הופכים כל טקסט <span className="text-indigo-600 dark:text-indigo-400">לעברית צרופה</span>
          </h2>
          <p className="text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto">
            נמאס לכם משימוש יתר במונחים באנגלית? הזינו טקסט וקבלו אותו בחזרה כשכל המונחים הלועזיים הוחלפו בחלופות עבריות תקניות.
          </p>
        </section>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-16">
          {/* Input Area */}
          <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 p-6 transition-all focus-within:ring-2 focus-within:ring-indigo-100 dark:focus-within:ring-indigo-900 flex flex-col h-full">
            <div className="flex items-center justify-between mb-4">
              <label htmlFor="input" className="text-sm font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">טקסט מקורי</label>
              <span className="text-xs text-slate-400 dark:text-slate-500">{inputText.length} תווים</span>
            </div>
            <textarea
              id="input"
              className="w-full flex-grow min-h-[250px] p-4 bg-slate-50 dark:bg-slate-900 border-none rounded-xl text-slate-800 dark:text-slate-200 placeholder:text-slate-400 dark:placeholder:text-slate-500 focus:outline-none resize-none text-lg leading-relaxed"
              placeholder="לדוגמה: הלכתי ל-Startup שלי וראיתי שה-Interface של ה-App לא עובד טוב ב-Browser..."
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                  e.preventDefault();
                  if (inputText.trim() && status !== AppStatus.LOADING) {
                    handleTranslate();
                  }
                }
              }}
            />
            <button
              onClick={handleTranslate}
              disabled={status === AppStatus.LOADING || !inputText.trim()}
              className={`mt-6 w-full py-4 rounded-xl font-bold text-lg shadow-lg transition-all flex items-center justify-center gap-2 ${
                status === AppStatus.LOADING || !inputText.trim()
                  ? 'bg-slate-200 dark:bg-slate-700 text-slate-400 dark:text-slate-500 cursor-not-allowed shadow-none'
                  : 'bg-indigo-600 dark:bg-indigo-500 text-white hover:bg-indigo-700 dark:hover:bg-indigo-600 active:scale-[0.98]'
              }`}
            >
              {status === AppStatus.LOADING ? (
                <>
                  <svg className="animate-spin h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  מעברת...
                </>
              ) : (
                <>
                  עברת את הטקסט
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 5l7 7-7 7M5 5l7 7-7 7" />
                  </svg>
                </>
              )}
            </button>
          </div>

          {/* Result Area */}
          <div className={`rounded-2xl border-2 p-6 transition-all flex flex-col h-full ${
            status === AppStatus.SUCCESS ? 'bg-indigo-50/30 dark:bg-indigo-900/20 border-indigo-200 dark:border-indigo-800 shadow-indigo-100/50 dark:shadow-indigo-900/50 shadow-xl' : 'bg-white dark:bg-slate-800 border-dashed border-slate-200 dark:border-slate-700'
          }`}>
            <div className="flex items-center justify-between mb-4">
              <label className="text-sm font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">תוצאה מעוברתת</label>
              {status === AppStatus.SUCCESS && (
                <button 
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(result?.translated || '');
                      setCopySuccess(true);
                      setTimeout(() => setCopySuccess(false), 2000);
                    } catch (err) {
                      console.error('Failed to copy:', err);
                    }
                  }}
                  className="text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300 flex items-center gap-1 transition-colors"
                >
                  {copySuccess ? (
                    <>
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
                      </svg>
                      הועתק!
                    </>
                  ) : (
                    <>
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
                      </svg>
                      העתקה
                    </>
                  )}
                </button>
              )}
            </div>
            
            <div className="flex-grow">
              {status === AppStatus.IDLE && (
                <div className="h-full flex flex-col items-center justify-center text-center p-8">
                  <div className="w-16 h-16 bg-slate-50 dark:bg-slate-700 rounded-full flex items-center justify-center mb-4 text-slate-300 dark:text-slate-500">
                    <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                  </div>
                  <p className="text-slate-400 dark:text-slate-500 font-medium italic">הזינו טקסט משמאל ולחצו על הכפתור כדי לראות את הקסם קורה</p>
                </div>
              )}

              {status === AppStatus.LOADING && (
                <div className="h-full flex flex-col items-center justify-center space-y-4">
                  <div className="flex space-x-2 space-x-reverse">
                    <div className="w-3 h-3 bg-indigo-600 dark:bg-indigo-500 rounded-full animate-bounce delay-100"></div>
                    <div className="w-3 h-3 bg-indigo-500 dark:bg-indigo-400 rounded-full animate-bounce delay-200"></div>
                    <div className="w-3 h-3 bg-indigo-400 dark:bg-indigo-300 rounded-full animate-bounce delay-300"></div>
                  </div>
                  <p className="text-slate-500 dark:text-slate-400 animate-pulse">מחפשים חלופות עבריות הולמות...</p>
                </div>
              )}

              {status === AppStatus.SUCCESS && result && (
                <div className="space-y-6">
                  <div className="p-4 bg-white dark:bg-slate-900 rounded-xl shadow-inner text-lg leading-relaxed text-slate-800 dark:text-slate-200 min-h-[150px]">
                    {result.translated}
                  </div>
                  
                  <div>
                    <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase mb-3 tracking-widest">שינויים שבוצעו ({result.changes.length})</h4>
                    <div className="flex flex-wrap gap-2">
                      {result.changes.map((change, idx) => (
                        <span key={idx} className="inline-flex items-center gap-2 px-3 py-1.5 bg-white dark:bg-slate-900 border border-indigo-100 dark:border-indigo-900 rounded-full text-sm shadow-sm">
                          <span className="text-slate-400 dark:text-slate-500 line-through font-mono text-xs">{change.from}</span>
                          <svg className="w-3 h-3 text-indigo-400 dark:text-indigo-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M11 19l-7-7 7-7" />
                          </svg>
                          <span className="font-bold text-indigo-700 dark:text-indigo-400">{change.to}</span>
                        </span>
                      ))}
                    </div>
                  </div>

                  <button 
                    onClick={clearResult}
                    className="text-sm font-medium text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-300 underline underline-offset-4 decoration-slate-300 dark:decoration-slate-600"
                  >
                    ניקוי והתחלה מחדש
                  </button>
                </div>
              )}

              {status === AppStatus.ERROR && (
                <div className="h-full flex flex-col items-center justify-center text-center p-8 bg-red-50 dark:bg-red-900/20 rounded-xl border border-red-100 dark:border-red-900">
                  <div className="w-12 h-12 bg-red-100 dark:bg-red-900/50 rounded-full flex items-center justify-center mb-3 text-red-500 dark:text-red-400">
                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                  </div>
                  <p className="text-red-600 dark:text-red-400 font-bold mb-2">אופס!</p>
                  <p className="text-red-500 dark:text-red-400 text-sm">{errorMessage}</p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Dictionary Section */}
        <DictionaryBrowser />
      </main>

      <footer className="bg-slate-900 dark:bg-slate-950 text-slate-400 dark:text-slate-500 py-12 mt-12 border-t border-slate-800 dark:border-slate-800">
        <div className="max-w-5xl mx-auto px-4 text-center">
          <div className="flex items-center justify-center gap-2 mb-6 opacity-80">
            <div className="w-8 h-8 bg-indigo-600 dark:bg-indigo-500 rounded flex items-center justify-center">
              <span className="text-white font-bold text-lg">ה</span>
            </div>
            <span className="text-xl font-bold text-white">היבריש</span>
          </div>
          <p className="mb-6 max-w-md mx-auto text-sm">פרויקט להנגשת השפה העברית ושימור עושרה בעידן הדיגיטלי. מוזמנים להשתמש ולהפיץ.</p>
          <p className="mt-8 text-[10px] uppercase tracking-widest text-slate-600 dark:text-slate-500 font-mono">
            &copy; {new Date().getFullYear()} היבריש (Hebrish) - כל הזכויות שמורות
          </p>
        </div>
      </footer>
    </div>
  );
};

export default App;
