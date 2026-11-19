const FENCED_CODE = /```[\s\S]*?```/g;
const TILDE_FENCE = /~~~[\s\S]*?~~~/g;

export function toSpeechText(input) {
  if (typeof input !== "string") return "";
  let text = input.replace(/\r\n?/g, "\n");

  text = text.replace(FENCED_CODE, " code block omitted from voice. ");
  text = text.replace(TILDE_FENCE, " code block omitted from voice. ");
  text = text.replace(/!\[([^\]]*)\]\([^)]*\)/g, (_m, alt) => alt ? ` image: ${alt}. ` : " image. ");
  text = text.replace(/\[([^\]]+)\]\([^)]*\)/g, "$1");
  text = text.replace(/<[^>]+>/g, " ");
  text = text.replace(/`([^`]+)`/g, "$1");
  text = text.replace(/^\s{0,3}#{1,6}\s*/gm, "");
  text = text.replace(/\s*#{1,6}\s*$/gm, "");
  text = text.replace(/^\s{0,3}>\s?/gm, "");
  text = text.replace(/^\s{0,3}(?:[-*+]|\d+[.)])\s+/gm, "");
  text = text.replace(/^\s{0,3}(-{3,}|\*{3,}|_{3,})\s*$/gm, " ");

  text = text.split("\n").map((line) => {
    if (line.includes("|") && /^\s*\|?\s*:?-{3,}/.test(line)) return "";
    if (line.includes("|")) {
      const cells = line.split("|").map((cell) => cell.trim()).filter(Boolean);
      return cells.join(", ");
    }
    return line;
  }).join("\n");

  text = text.replace(/\*\*([^*]+)\*\*/g, "$1");
  text = text.replace(/__([^_]+)__/g, "$1");
  text = text.replace(/\*([^*]+)\*/g, "$1");
  text = text.replace(/_([^_]+)_/g, "$1");
  text = text.replace(/~~([^~]+)~~/g, "$1");
  text = text.replace(/\\([\\`*_{}\[\]()#+\-.!>~|])/g, "$1");

  text = text.replace(/->|=>/g, " to ");
  text = text.replace(/&/g, " and ");
  text = text.replace(/@/g, " at ");
  text = text.replace(/%/g, " percent ");
  text = text.replace(/\+/g, " plus ");
  text = text.replace(/=/g, " equals ");
  text = text.replace(/[#*_`~|]/g, " ");
  text = text.replace(/[\[\]]/g, " ");

  text = text.replace(/[ \t]+/g, " ");
  text = text.replace(/\n{2,}/g, ". ");
  text = text.replace(/\n/g, " ");
  text = text.replace(/\s+([,.;:!?])/g, "$1");
  text = text.replace(/\.{2,}/g, ".");
  return text.trim();
}
