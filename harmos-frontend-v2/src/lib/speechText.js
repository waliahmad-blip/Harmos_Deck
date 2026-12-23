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

  // Normalize crypto standards, technical acronyms, and long hex digests for TTS.
  text = text.replace(/\b0x[0-9a-f]{16,}\b/gi, "long hex value");
  text = text.replace(/\b[0-9a-f]{32,}\b/gi, "long verification hash");
  const SPEECH_TERMS = [
    [/\bML-DSA-87\b/gi, "M L D S A 87"],
    [/\bML-DSA\b/gi, "M L D S A"],
    [/\bSHA-?512\b/gi, "S H A 512"],
    [/\bSHA-?256\b/gi, "S H A 256"],
    [/\bFIPS\s+180-4\b/gi, "Fips 180 4"],
    [/\bRFC\s+6962\b/gi, "R F C 6962"],
    [/\bGF\(256\)|\bGF256\b/gi, "G F 256"],
    [/\bP2P\b/g, "peer to peer"],
    [/\bWASM\b/g, "Web Assembly"],
    [/\bWASI\b/g, "W A S I"],
    [/\bDRBG\b/g, "D R B G"],
    [/\bHMAC\b/g, "H mac"],
    [/\bMFA\b/g, "M F A"],
    [/\bJWT\b/g, "J W T"],
    [/\bPQC\b/g, "P Q C"],
    [/\bPCR\b/g, "P C R"],
    [/\bPUF\b/g, "P U F"],
    [/\bRBAC\b/g, "R B A C"],
    [/\bDHT\b/g, "D H T"],
    [/\bTEE\b/g, "T E E"],
    [/\bTLS\b/g, "T L S"],
    [/\bAPI\b/g, "A P I"],
    [/\bURL\b/g, "U R L"],
    [/\bUUID\b/g, "U U I D"],
    [/\bJSON\b/g, "J S O N"],
  ];
  for (const [pattern, spoken] of SPEECH_TERMS) {
    text = text.replace(pattern, spoken);
  }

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
