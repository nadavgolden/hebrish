
import React from 'react';

const Header: React.FC = () => {
  return (
    <header className="bg-white shadow-sm border-b border-slate-200 sticky top-0 z-50">
      <div className="max-w-5xl mx-auto px-4 h-16 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-10 h-10 bg-indigo-600 rounded-lg flex items-center justify-center">
            <span className="text-white font-bold text-xl">ה</span>
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 leading-tight">היבריש</h1>
            <p className="text-xs text-slate-500">Hebrish - מעברת המונחים</p>
          </div>
        </div>
        
        <nav className="hidden md:flex gap-6 text-sm font-medium text-slate-600">
          <a href="#" className="text-indigo-600">תרגום</a>
          <a href="#dictionary" className="hover:text-indigo-600 transition-colors">מילון מונחים</a>
        </nav>
      </div>
    </header>
  );
};

export default Header;
