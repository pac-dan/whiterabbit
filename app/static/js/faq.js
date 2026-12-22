// The FAQ page: a link that points at one question (/faq#tour-question) opens that question,
// and a jump to a group puts the reader's place at its first question. The search is in public.js.
const open = () => {
  const id = decodeURIComponent(location.hash.slice(1));
  const target = id && document.getElementById(id);
  if (target && target.matches('details[data-faq]')) target.open = true;
};
addEventListener('hashchange', open);
open();
