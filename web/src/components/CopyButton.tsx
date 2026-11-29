'use client';
import { useState } from 'react';

export function CopyButton({ text, label, done, className = '' }: { text: string; label: string; done: string; className?: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }
  return (
    <button
      type="button"
      onClick={copy}
      className={`h-11 rounded-xl px-4 text-sm font-medium active:scale-[0.98] ${
        copied ? 'bg-accent text-white dark:text-black' : 'border border-border'
      } ${className}`}
    >
      {copied ? done : label}
    </button>
  );
}
