"use client";

import { useEffect, useState } from "react";
import { TERMS_OF_SERVICE_CONTENT } from "@/lib/terms-of-service-content";

interface TermsOfServiceProps {
  params: Promise<Record<string, unknown>>;
  searchParams: Promise<Record<string, unknown>>;
}

export default function TermsOfServicePage({ params, searchParams }: TermsOfServiceProps) {
  // Suppress unused parameter warnings
  void params;
  void searchParams;
  const [activeAnchor, setActiveAnchor] = useState<string | null>(null);

  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.slice(1);
      if (hash) {
        setActiveAnchor(hash);
        const el = document.getElementById(hash);
        if (el) {
          el.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    };

    handleHashChange();
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  // Parse the markdown-like content into sections (skip the TOC — it's already in the sidebar)
  const sections = TERMS_OF_SERVICE_CONTENT.split(/^##\s+/m)
    .slice(1)
    .map((section) => {
      const lines = section.trim().split("\n");
      const titleLine = lines[0];
      const anchorMatch = titleLine.match(/\{#([^}]+)\}/);
      const anchor = anchorMatch
        ? anchorMatch[1]
        : titleLine.toLowerCase().replace(/[^a-z0-9]+/g, "-");
      const title = titleLine.replace(/\s*\{#.*\}/, "").trim();
      const content = lines.slice(1).join("\n");
      return { anchor, title, content };
    })
    .filter((s) => s.title !== "Table of Contents");

  // Extract table of contents
  const tocMatch = TERMS_OF_SERVICE_CONTENT.match(/## Table of Contents\n([\s\S]*?)\n---/);
  const tocItems = tocMatch
    ? (tocMatch[1]
        .trim()
        .split("\n")
        .map((line) => {
          const match = line.match(/^\d+\.\s+\[(.+?)\]\(#(.+?)\)$/);
          return match ? { title: match[1], anchor: match[2] } : null;
        })
        .filter(Boolean) as { title: string; anchor: string }[])
    : [];

  // Convert inline markdown (**bold**, `code`, [text](#link)) to HTML — never show raw ** markers
  const renderInline = (text: string) =>
    text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\*\*(.+?)\*\*/g, "<strong class='text-white'>$1</strong>")
      .replace(/\*([^*]+)\*/g, "<em>$1</em>")
      .replace(/`(.+?)`/g, "<code class='font-mono bg-neutral-800 text-white px-1 rounded'>$1</code>")
      .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" class="text-primary hover:underline">$1</a>');

  const renderContent = (md: string) => {
    // Simple markdown renderer for our specific content
    let blockIndex = 0;
    return md
      .split("\n\n")
      .map((block) => {
        block = block.trim();
        if (!block) return null;
        if (block === "---") return null; // Skip horizontal rules

        const uniqueKey = `block-${blockIndex++}`;

        // Tables
        if (block.startsWith("|")) {
          const rows = block.split("\n").map((r) => r.trim());
          if (rows.length < 2)
            return (
              <pre key={uniqueKey} className="bg-neutral-900 text-white p-4 rounded">
                {block}
              </pre>
            );
          const headers = rows[0]
            .split("|")
            .slice(1, -1)
            .map((h) => h.trim());
          const dataRows = rows.slice(2);
          return (
            <div key={uniqueKey} className="overflow-x-auto my-4">
              <table className="min-w-full text-xs border border-neutral-700">
                <thead className="bg-neutral-900">
                  <tr>
                    {headers.map((h, i) => (
                      <th
                        key={i}
                        className="border border-neutral-700 px-3 py-2 text-left font-semibold text-white"
                        dangerouslySetInnerHTML={{ __html: renderInline(h) }}
                      />
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {dataRows.map((row, ri) => {
                    const cells = row
                      .split("|")
                      .slice(1, -1)
                      .map((c) => c.trim());
                    return (
                      <tr key={ri} className={ri % 2 === 0 ? "bg-neutral-900" : "bg-neutral-950"}>
                        {cells.map((c, ci) => (
                          <td
                            key={ci}
                            className="border border-neutral-700 px-3 py-2 text-neutral-300"
                            dangerouslySetInnerHTML={{ __html: renderInline(c) }}
                          />
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          );
        }

        // Headers
        if (block.startsWith("### ")) {
          const text = block.slice(4);
          const id = text.toLowerCase().replace(/[^a-z0-9]+/g, "-");
          return (
            <h3
              key={uniqueKey}
              id={id}
              className="text-base font-semibold mt-6 mb-2 text-white"
              dangerouslySetInnerHTML={{ __html: renderInline(text) }}
            />
          );
        }
        if (block.startsWith("#### ")) {
          const text = block.slice(5);
          const id = text.toLowerCase().replace(/[^a-z0-9]+/g, "-");
          return (
            <h4
              key={uniqueKey}
              id={id}
              className="text-sm font-medium mt-4 mb-2 text-white"
              dangerouslySetInnerHTML={{ __html: renderInline(text) }}
            />
          );
        }

        // Lists
        if (block.startsWith("- ") || block.startsWith("* ")) {
          const items = block.split("\n").filter((l) => l.startsWith("- ") || l.startsWith("* "));
          return (
            <ul key={uniqueKey} className="list-disc pl-6 space-y-1 text-sm text-neutral-300">
              {items.map((item, i) => (
                <li
                  key={`${uniqueKey}-li-${i}`}
                  dangerouslySetInnerHTML={{ __html: renderInline(item.slice(2)) }}
                />
              ))}
            </ul>
          );
        }
        if (/^\d+\.\s/.test(block.split("\n")[0])) {
          const items = block.split("\n").filter((l) => /^\d+\.\s/.test(l));
          return (
            <ol key={uniqueKey} className="list-decimal pl-6 space-y-1 text-sm text-neutral-300">
              {items.map((item, i) => (
                <li
                  key={`${uniqueKey}-li-${i}`}
                  dangerouslySetInnerHTML={{ __html: renderInline(item.replace(/^\d+\.\s/, "")) }}
                />
              ))}
            </ol>
          );
        }

        // Bold/inline code/links + paragraph breaks
        const formatted = renderInline(block).replace(/\n/g, "<br />");

        return (
          <p
            key={uniqueKey}
            className="text-sm leading-relaxed text-neutral-300"
            dangerouslySetInnerHTML={{ __html: formatted }}
          />
        );
      })
      .filter(Boolean);
  };

  return (
    <div className="min-h-screen bg-black text-white font-sans antialiased">
      {/* Header */}
      <header className="border-b border-neutral-800 bg-black/95 backdrop-blur sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-3">
              <a href="/" className="flex items-center gap-2">
                <img src="/nexuss-logo.png" alt="Nexuss" className="w-7 h-7" />
                <span className="text-lg font-extrabold tracking-wider uppercase text-white">
                  NEXUSS
                </span>
              </a>
            </div>
            <nav className="hidden md:flex items-center gap-6 text-sm">
              <a href="/" className="text-neutral-400 hover:text-white transition-colors">
                Home
              </a>
              <a
                href="/privacy-policy"
                className="text-neutral-400 hover:text-white transition-colors"
              >
                Privacy Policy
              </a>
              <a href="#terms-of-service" className="text-primary font-medium">
                Terms of Service
              </a>
            </nav>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 bg-black text-white">
        <div className="grid grid-cols-1 lg:grid-cols-[240px_1fr] gap-8">
          {/* Table of Contents */}
          <aside className="lg:sticky lg:top-24 lg:self-start lg:max-h-[calc(100vh-8rem)] lg:overflow-y-auto hidden lg:block">
            <nav className="space-y-1" aria-label="Table of contents">
              <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-neutral-400 mb-3 px-2">
                Contents
              </h4>
              {tocItems.map((item) => (
                <a
                  key={item.anchor}
                  href={`#${item.anchor}`}
                  className={`block px-2 py-1.5 rounded-lg text-xs transition-colors ${
                    activeAnchor === item.anchor
                      ? "bg-primary/20 text-primary font-medium"
                      : "text-neutral-400 hover:text-white hover:bg-white/5"
                  }`}
                  onClick={(e) => {
                    e.preventDefault();
                    setActiveAnchor(item.anchor);
                    const el = document.getElementById(item.anchor);
                    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
                    history.pushState(null, "", `#${item.anchor}`);
                  }}
                >
                  {item.title}
                </a>
              ))}
            </nav>
          </aside>

          {/* Terms Content */}
          <article className="prose prose-invert max-w-none">
            <header id="terms-of-service" className="mb-8 pb-6 border-b border-neutral-800">
              <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-4 text-white">
                Terms of Service
              </h1>
              <div className="flex flex-wrap gap-4 text-sm text-neutral-400">
                <span>
                  Effective Date: <strong className="text-white">December 8, 2026</strong>
                </span>
                <span>
                  Last Updated: <strong className="text-white">December 8, 2026</strong>
                </span>
              </div>
            </header>

            <div className="space-y-10">
              {sections.map((section, i) => (
                <section
                  key={section.anchor}
                  id={section.anchor}
                  className={
                    activeAnchor === section.anchor
                      ? "ring-2 ring-primary/30 rounded-lg p-2 -ml-2 mr-2"
                      : ""
                  }
                >
                  <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                    <span className="text-xs font-mono text-neutral-400">{i + 1}.</span>
                    {section.title}
                  </h2>
                  <div className="text-sm leading-relaxed space-y-4 text-neutral-300">
                    {renderContent(section.content)}
                  </div>
                </section>
              ))}
            </div>

            <footer className="mt-12 pt-6 border-t border-neutral-800 text-sm text-neutral-500">
              <p>Document Version: 1.0</p>
              <p>Effective: December 8, 2026</p>
              <p>Next Review: March 8, 2027 (or upon material change)</p>
            </footer>
          </article>
        </div>
      </main>

      {/* Footer */}
      <footer className="bg-black border-t border-neutral-900 pt-16 pb-12 px-4 sm:px-6 lg:px-8 text-sm">
        <div className="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-5 gap-10 pb-12 border-b border-neutral-900">
          <div className="md:col-span-2 space-y-4">
            <div className="flex items-center gap-3">
              <div className="relative w-7 h-7 flex items-center justify-center shrink-0">
                <img src="/nexuss-logo.png" alt="NEXUSS Logo" className="w-full h-full object-contain" />
              </div>
              <span className="text-lg font-extrabold tracking-wider text-white uppercase font-sans">
                NEXUSS
              </span>
            </div>
            <p className="text-neutral-400 text-xs sm:text-sm max-w-sm leading-relaxed">
              The intelligence layer for modern work. Connecting AI infrastructure, APIs, and models
              into a single enterprise layer.
            </p>
          </div>

          <div className="space-y-3">
            <div className="text-xs font-mono text-white font-bold uppercase tracking-wider">
              PRODUCT
            </div>
            <ul className="space-y-2 text-neutral-400 text-xs">
              <li>
                <a href="/" className="hover:text-white transition-colors">
                  Home
                </a>
              </li>
              <li>
                <a href="/privacy-policy" className="hover:text-white transition-colors">
                  Privacy Policy
                </a>
              </li>
              <li>
                <a href="/terms-of-service" className="hover:text-white transition-colors font-medium">
                  Terms of Service
                </a>
              </li>
              <li>
                <a href="/security" className="hover:text-white transition-colors">
                  Security
                </a>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <div className="text-xs font-mono text-white font-bold uppercase tracking-wider">
              PLATFORM
            </div>
            <ul className="space-y-2 text-neutral-400 text-xs">
              <li>
                <a href="/docs/api" className="hover:text-white transition-colors">
                  API Infrastructure
                </a>
              </li>
              <li>
                <a href="/docs" className="hover:text-white transition-colors">
                  Developer Experience
                </a>
              </li>
              <li>
                <a href="/technologies" className="hover:text-white transition-colors">
                  Technologies
                </a>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <div className="text-xs font-mono text-white font-bold uppercase tracking-wider">
              ACCOUNT
            </div>
            <ul className="space-y-2 text-neutral-400 text-xs">
              <li>
                <a href="/login" className="hover:text-white transition-colors">
                  Login
                </a>
              </li>
              <li>
                <a href="/register" className="hover:text-white transition-colors">
                  Get Started
                </a>
              </li>
              <li>
                <a href="/privacy-policy#contact" className="hover:text-white transition-colors">
                  Contact
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-8 flex flex-col sm:flex-row items-center justify-between text-xs text-neutral-500 gap-4">
          <div>© 2026 NEXUSS. All rights reserved.</div>
          <div className="flex items-center gap-6">
            <a href="/privacy-policy" className="hover:text-neutral-400 transition-colors">
              Privacy Policy
            </a>
            <a href="/terms-of-service" className="hover:text-neutral-400 transition-colors">
              Terms of Service
            </a>
            <a href="/security" className="hover:text-neutral-400 transition-colors">
              Security Policy
            </a>
            <a href="mailto:pillishanu5@gmail.com" className="hover:text-neutral-400 transition-colors">
              Contact
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
