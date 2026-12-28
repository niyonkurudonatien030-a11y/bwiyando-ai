// A small highlighter for all the languages: it finds comments, text in
// quotes, numbers and common keywords. It is a reading aid, not a parser.

const KEYWORDS = new Set(`
abstract actor and as async await begin bool boolean break byte case catch char class const
constexpr continue data def default defer defp defmodule delete dim display division do double
each echo elif else elseif elsif end endfor endif enum except export extends extern false final
finally float fn for foreach from fun func function global go goto if implements import imports in include
int integer interface is it lambda let library local long loop main match method mod module move mut my
namespace new next nil none not null object of open or override package perform permission print
private procedure program protected proc pub public puts range record ref repeat require return
section select self sealed set shared short signed static string struct sub super switch template then this
throw throws to trait true try type typedef typename union unless unsigned until use using val var
varying virtual void volatile when where while with yield implicit subroutine compute
insert into values table create update join group order by primary key
global mov syscall xor equ db add jmp call ret
`.trim().split(/\s+/));

const escapeRegExp = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const escapeHtml = (text) =>
  text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const patterns = new Map();

function patternFor(language) {
  if (patterns.has(language.id)) return patterns.get(language.id);
  const comments = [
    ...(language.block ?? []).map(([open, close]) =>
      `${escapeRegExp(open)}[\\s\\S]*?(?:${escapeRegExp(close)}|$)`),
    // A "#" must follow a space or start the line, so "$#" and "#{" stay code.
    ...(language.line ?? []).map((mark) =>
      mark === "#" ? "(?<![^\\s;])#(?!\\{).*" : `${escapeRegExp(mark)}.*`),
  ];
  const quotes = (language.quotes ?? ['"', "'", "`"]).map((quote) =>
    quote === "`"
      ? "`(?:\\\\[\\s\\S]|[^`\\\\])*`?"
      : `${quote}(?:\\\\.|[^${quote}\\\\\\n])*${quote}?`);
  const pattern = new RegExp([
    `(${comments.join("|") || "(?!)"})`,
    `(${quotes.join("|")})`,
    "(\\b\\d[\\w.]*\\b)",
    "([A-Za-z_][\\w]*)",
  ].join("|"), "g");
  patterns.set(language.id, pattern);
  return pattern;
}

/** Return `code` as safe HTML with <span> marks. */
export function highlight(code, language) {
  let html = "";
  let position = 0;
  for (const match of code.matchAll(patternFor(language))) {
    const [text, comment, quote, number, word] = match;
    html += escapeHtml(code.slice(position, match.index));
    position = match.index + text.length;
    const keyword = word && KEYWORDS.has(language.ignoreCase ? word.toLowerCase() : word);
    const kind = comment ? "comment" : quote ? "string" : number ? "number" : keyword ? "keyword" : "";
    html += kind ? `<span class="${kind}">${escapeHtml(text)}</span>` : escapeHtml(text);
  }
  return html + escapeHtml(code.slice(position));
}
