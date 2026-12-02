/* AIプロフィール用の同梱画像。外部URL・生成APIは使用しない。 */
window.SecondBrainPersonaHeaders = (() => {
  const templates = [{"id": "dawn", "name": "朝焼けの山並み", "colors": ["#ffd9ab", "#dc8d9d", "#625b88"]}, {"id": "ocean", "name": "青い海", "colors": ["#9cdef0", "#378fae", "#1c597d"]}, {"id": "forest", "name": "深い森", "colors": ["#c4dfbd", "#649a82", "#285c59"]}, {"id": "sakura", "name": "桜の丘", "colors": ["#fce0e9", "#e9a5bf", "#a6779e"]}, {"id": "night", "name": "星降る夜", "colors": ["#14284d", "#445083", "#242d59"]}, {"id": "lavender", "name": "ラベンダーの丘", "colors": ["#e3dbff", "#a59ad2", "#73699e"]}, {"id": "sunset", "name": "夕暮れの海", "colors": ["#ffd1a0", "#de8b8e", "#805985"]}, {"id": "snow", "name": "雪山", "colors": ["#e5f3fa", "#aac8de", "#6e8aa9"]}, {"id": "mint", "name": "ミントの波", "colors": ["#d7f5e8", "#7ac9b5", "#3b938e"]}, {"id": "desert", "name": "砂丘", "colors": ["#f7dfb2", "#d6ad78", "#aa805b"]}, {"id": "autumn", "name": "秋の山並み", "colors": ["#f8d6a8", "#ce9870", "#875d58"]}, {"id": "rain", "name": "雨の日の水辺", "colors": ["#d0dce8", "#8baaba", "#567b91"]}, {"id": "aurora", "name": "オーロラ", "colors": ["#172944", "#548f9a", "#646ca4"]}, {"id": "peach", "name": "桃色の雲", "colors": ["#ffe6d9", "#edb6ad", "#c992ad"]}, {"id": "lake", "name": "静かな湖", "colors": ["#d7edf2", "#8bb5b4", "#527f8e"]}, {"id": "cosmos", "name": "宇宙の稜線", "colors": ["#211c47", "#796ba5", "#433e78"]}, {"id": "lemon", "name": "光の丘", "colors": ["#fcf3c6", "#c7d79b", "#8aaf87"]}, {"id": "city", "name": "夜の街", "colors": ["#253454", "#7e7da0", "#424966"]}, {"id": "island", "name": "南の島", "colors": ["#b5ebee", "#64bdbc", "#388d99"]}, {"id": "ink", "name": "水墨の山", "colors": ["#e6e9e5", "#a2b4b0", "#607d7a"]}];
  const find = id => templates.find(t => t.id === id);
  const url = id => {
    if (!find(id)) return "";
    const path = "persona-headers/" + id + ".svg";
    return window.SecondBrainStaticAssets?.url(path) || path;
  };
  return {templates, find, url};
})();
