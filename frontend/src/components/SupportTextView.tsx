import React from 'react';
import { cn } from '@/lib/utils';

interface SupportTextViewProps {
  text: string;
}

const TOPIC_PARAGRAPH_RE = /^(\[\d+\]|\(\d+\)|[ivx]{1,4}\))\s+([\s\S]+)$/i;
const CITATION_RE =
  /^\(?\s*(?:Dispon[íi]vel\s+em:|Texto\s+Adaptado|Fonte:|Adaptado\s+de|[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,},\s+[A-Z])/i;

export const SupportTextView: React.FC<SupportTextViewProps> = ({ text }) => {
  const blocks = text
    .split(/\n{2,}/)
    .map((b) => b.trim())
    .filter(Boolean);

  return (
    <div className="space-y-3.5">
      {blocks.map((block, idx) => {
        // 1. Exam instruction lead-in ("> As questões de 01 a 06...")
        if (block.startsWith('> ')) {
          return (
            <div
              key={idx}
              className="rounded-r-xl border-l-2 border-accent/60 bg-accent-soft/45 px-3.5 py-2.5 font-sans text-[12.5px] leading-relaxed text-ink-muted italic"
            >
              {block.slice(2).trim()}
            </div>
          );
        }

        // 2. Passage Title ("# ...")
        if (block.startsWith('# ')) {
          const nextIsSubtitle = blocks[idx + 1]?.startsWith('## ');
          return (
            <h3
              key={idx}
              className={cn(
                'font-serif text-[20px] sm:text-[22px] font-bold tracking-tight text-ink leading-[1.3] pt-1',
                !nextIsSubtitle && 'pb-2.5 border-b border-line/70',
              )}
            >
              {block.slice(2).trim()}
            </h3>
          );
        }

        // 3. Subtitle or Author Byline ("## ...")
        if (block.startsWith('## ')) {
          return (
            <p
              key={idx}
              className="font-sans text-[13px] font-medium text-ink-muted leading-snug pb-3 border-b border-line/70 -mt-1.5"
            >
              {block.slice(3).trim()}
            </p>
          );
        }

        // 4. Standalone omission ellipsis "[...]"
        if (block === '[...]' || block === '(...)') {
          return (
            <div
              key={idx}
              className="font-mono text-xs tracking-widest text-ink-subtle select-none"
            >
              {block}
            </div>
          );
        }

        // 5. Numbered paragraph / topic marker ("[1]", "[4]", "[5]", "i)", "ii)")
        const topicMatch = block.match(TOPIC_PARAGRAPH_RE);
        if (topicMatch) {
          const [, marker, content] = topicMatch;
          return (
            <div
              key={idx}
              className="flex items-start gap-3 rounded-xl border border-line/60 bg-surface/65 px-3.5 py-3 transition-colors hover:border-accent/30"
            >
              <span className="mt-1 inline-flex min-w-[30px] shrink-0 items-center justify-center rounded-md border border-accent/30 bg-accent-soft px-1.5 py-0.5 font-mono text-[11px] font-bold leading-none text-accent">
                {marker}
              </span>
              <p className="flex-1 font-serif text-[16px] leading-[1.78] text-ink/90 whitespace-pre-line">
                {content}
              </p>
            </div>
          );
        }

        // 6. Trailing bibliographic citation / credit
        if (CITATION_RE.test(block) && idx >= blocks.length - 2) {
          return (
            <footer
              key={idx}
              className="pt-2.5 border-t border-line/60 font-sans text-[11.5px] leading-relaxed text-ink-subtle break-words"
            >
              {block}
            </footer>
          );
        }

        // 7. Verse / song lyrics (multi-line block with intentional line breaks)
        if (block.includes('\n')) {
          return (
            <div
              key={idx}
              className="border-l-2 border-line pl-4 py-1 font-serif italic text-[16px] leading-[1.85] text-ink/90 whitespace-pre-line"
            >
              {block}
            </div>
          );
        }

        // 8. Standard body paragraph
        return (
          <p
            key={idx}
            className="font-serif text-[16px] leading-[1.8] text-ink/90"
          >
            {block}
          </p>
        );
      })}
    </div>
  );
};
