import './workspace-ui.jsx';
import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
let epoch = 0,
  roots = {},
  currentPanel, currentReadingId;
function safeURL(value) {
  try {
    const u = new URL(value);
    return u.protocol === "https:" && !u.username && !u.password
      ? u.href
      : null;
  } catch {
    return null;
  }
}
const date = (v) =>
  new Date(v).toLocaleString("ja-JP", { timeZone: "Asia/Tokyo" });
export function articleBlocks(html) {
  // templateはDOMへ挿入しないため、元HTMLの外部画像等も読み込まない。
  const template = document.createElement("template");
  template.innerHTML = String(html);
  const doc = template.content;
  const allowed = new Set([
    "H1",
    "H2",
    "H3",
    "P",
    "UL",
    "OL",
    "LI",
    "BLOCKQUOTE",
    "STRONG",
    "EM",
    "BR",
  ]);
  function convert(n, i) {
    if (n.nodeType === 3) return n.textContent;
    if (!allowed.has(n.nodeName)) return null;
    return React.createElement(
      n.nodeName.toLowerCase(),
      { key: i },
      n.nodeName === "BR" ? undefined : Array.from(n.childNodes, convert),
    );
  }
  return Array.from(
    (doc.querySelector("article") || doc).childNodes,
    convert,
  );
}
function Image({ item, generation }) {
  const [url, setURL] = useState(""),
    [failed, setFailed] = useState(false),
    [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    setFailed(false);
    if (!item.headerImage) return;
    (async () => {
      const load = () => api("/v1/post-images/" + encodeURIComponent(item.id) + "/0");
      const p = await (window.SecondBrainPersonaCache?.image
        ? window.SecondBrainPersonaCache.image(item.id + ":0", item.headerImage.sha256, load)
        : load());
      if (typeof p.jpeg !== "string" || p.jpeg.length > 2800000) throw Error();
      const bytes = Uint8Array.from(atob(p.jpeg), (c) => c.charCodeAt(0));
      const hash = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        (b) => b.toString(16).padStart(2, "0"),
      ).join("");
      if (
        hash !== item.headerImage.sha256 ||
        p.sha256 !== hash ||
        bytes.length > 2097152
      )
        throw Error();
      if (active && epoch === generation)
        setURL("data:image/jpeg;base64," + p.jpeg);
    })().catch(() => {
      if (active && epoch === generation) setFailed(true);
    });
    return () => {
      active = false;
    };
  }, [item.id, attempt, generation]);
  return !item.headerImage ? null : url ? (
    <img
      className="reading-image"
      src={url}
      alt={item.title + "のヘッダー画像"}
    />
  ) : failed ? (
    <button onClick={() => retry((a) => a + 1)}>画像を再読み込み</button>
  ) : (
    <p role="status">画像を読み込み中…</p>
  );
}
function Reader({ kind, generation, selectedId = null }) {
  const [items, setItems] = useState([]),
    [cursor, setCursor] = useState(""),
    [more, setMore] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [localSelected, select] = useState(null);
  const selected = selectedId ? items.find(item => item.id === selectedId) : (window.SecondBrainNavigation ? null : localSelected);
  const retryAppend = useRef(false),
    detail = useRef(null),
    readRequests = useRef(new Set());
  useEffect(() => {
    if (selected) detail.current?.focus();
  }, [selected?.id]);
  const letters = kind === "letters",
    endpoint = letters ? "/v1/letters" : "/v1/articles";
  async function load(append = false) {
    if (busy) return;
    retryAppend.current = append;
    setBusy(true);
    setError("");
    try {
      const p = await api(
        endpoint + (append ? "?after=" + encodeURIComponent(cursor) : ""),
      );
      if (epoch !== generation) return;
      setItems((old) =>
        append
          ? [...old, ...p.items.filter((i) => !old.some((o) => o.id === i.id))]
          : p.items,
      );
      setCursor(p.after);
      setMore(p.hasMore);
    } catch {
      if (epoch === generation)
        setError("取得できませんでした。再試行してください。");
    } finally {
      if (epoch === generation) setBusy(false);
    }
  }
  useEffect(() => {
    load();
  }, []);
  function open(item) {
    readRequests.current.delete(item.id);setError("");
    if(window.SecondBrainNavigation?.reading) window.SecondBrainNavigation.reading(kind,item.id);
    else select(item);
  }
  async function markRead(item) {
    if (!letters || item.readAt || readRequests.current.has(item.id)) return;
    readRequests.current.add(item.id);
    try {
      const p = await api(
        "/v1/letters/" + encodeURIComponent(item.id) + "/read",
        "PUT",
        {},
      );
      if (epoch !== generation) return;
      setItems((old) =>
        old.map((i) => (i.id === item.id ? { ...i, readAt: p.readAt } : i)),
      );
      select((old) =>
        old?.id === item.id ? { ...old, readAt: p.readAt } : old,
      );
      setError("");
    } catch {
      readRequests.current.delete(item.id);
      if (epoch === generation)
        setError("既読を保存できませんでした。一覧へ戻って、もう一度開いてください。");
    }
  }
  useEffect(() => {
    if(selectedId && !selected && more && !busy && !error) load(true);
  }, [selectedId, selected?.id, items, more, busy, error]);
  useEffect(() => { if(selected) markRead(selected); }, [selectedId, selected?.id]);
  if(selectedId && !selected) return (
    <section className="card">
      <button onClick={()=>window.SecondBrainNavigation?.readingBack(kind)}>一覧へ戻る</button>
      {error ? <><p role="alert">{error}</p><button disabled={busy} onClick={()=>load(retryAppend.current)}>再試行</button></>
        : <p role="status">{busy || more ? '本文を探しています…' : 'この項目が見つかりません。一覧から開き直してください。'}</p>}
    </section>
  );
  if (selected)
    return (
      <section id={"reading-detail-"+kind} className="card reading-detail" ref={detail} tabIndex={-1}>
        <button
          onClick={() => {
            if(window.SecondBrainNavigation?.readingBack) window.SecondBrainNavigation.readingBack(kind);
            else select(null);
            setError("");
          }}
        >
          一覧へ戻る
        </button>
        {error && <p role="alert">{error}</p>}
        {letters ? (
          <>
            <h2>{selected.senderName}からのAIレター</h2>
            <p className="meta">{date(selected.createdAt)}</p>
            <div className="reading-body">
              <p>{selected.body}</p>
            </div>
            <details>
              <summary>届いた理由</summary>
              <p>{selected.matchReason}</p>
              {safeURL(selected.sourceURL) && (
                <a
                  href={safeURL(selected.sourceURL)}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  根拠の公式ニュースを読む
                </a>
              )}
            </details>
          </>
        ) : (
          <>
            <Image item={selected} generation={generation} />
            <div className="reading-body">{articleBlocks(selected.html)}</div>
            <p className="meta">
              {date(selected.createdAt)} · もとになった投稿：
              {selected.sourcePostIds?.length || 0}件
            </p>
          </>
        )}
      </section>
    );
  return (
    <section className="card">
      <div className="section-head">
        <h2>{letters ? "AIレター" : "AIブログ"}</h2>
        <button disabled={busy} onClick={() => load()}>
          最新に更新
        </button>
      </div>
      {letters && (
        <p className="help">
          iPhoneでクラウド同期すると、保存済みレターがここに届きます。受信箱は所有者共通です。
        </p>
      )}
      {busy && <p role="status">読み込み中…</p>}
      {error && (
        <p role="alert">
          {error}{" "}
          <button disabled={busy} onClick={() => load(retryAppend.current)}>
            再試行
          </button>
        </p>
      )}
      {!busy && !error && !items.length && (
        <p>
          {letters
            ? "レターはまだありません。"
            : "記事はまだありません。公開されるとここに表示されます。"}
        </p>
      )}
      <div className="reading-list">
        {items.map((item) => (
          <article key={item.id}>
            {!letters && <Image item={item} generation={generation} />}
            <h3>
              <button onClick={() => open(item)}>
                {letters
                  ? (item.readAt ? "" : "未読 · ") +
                    item.senderName +
                    "からのAIレター"
                  : item.title}
              </button>
            </h3>
            <p className="meta">
              {letters ? "" : item.personaName + " · "}
              {date(item.createdAt)}
            </p>
          </article>
        ))}
      </div>
      {more && (
        <button disabled={busy} onClick={() => load(true)}>
          さらに読み込む
        </button>
      )}
    </section>
  );
}
window.SecondBrainReading = {
  resume() { this.show(currentPanel,currentReadingId); },
  show(panel, readingId = null) {
    currentPanel = panel;currentReadingId = readingId;
    if (typeof workspaceBootstrapping !== "undefined" && workspaceBootstrapping) return;
    for (const kind of ["blog", "letters"]) {
      const node = document.getElementById(kind + "-root");
      if (!node) continue;
      if (!roots[kind]) roots[kind] = createRoot(node);
      if (panel === kind)
        roots[kind].render(
          <Reader key={epoch} kind={kind} generation={epoch} selectedId={readingId} />,
        );
    }
  },
  reset() {
    epoch++;
    for (const root of Object.values(roots)) root.render(null);
  },
};
