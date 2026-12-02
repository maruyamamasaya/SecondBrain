import React from 'react';
import {createRoot} from 'react-dom/client';

/** 入力欄は既存の再送・下書き管理が所有する。ここでは入口だけを共通化する。 */
export function QuickComposer({onCompose}) {
  return <section className="quick-composer" aria-label="投稿を作成">
    <button type="button" className="primary" onClick={onCompose}>投稿を書く</button>
  </section>;
}

const container = document.getElementById('quick-composer-root');
if (container) createRoot(container).render(<QuickComposer onCompose={() => window.SecondBrainWorkspace?.compose()}/>);
