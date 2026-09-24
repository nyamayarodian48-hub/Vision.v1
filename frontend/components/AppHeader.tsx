"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "Home" },
  { href: "/scan", label: "Scan" },
  { href: "/guide", label: "Hidden sites" },
  { href: "/learn", label: "Research" },
];

export function AppHeader() {
  const pathname = usePathname();
  if (pathname === "/onboarding") return null;

  return (
    <header className="bg-cream/90 backdrop-blur">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-5">
        <Link href="/" className="text-lg font-semibold tracking-[0.12em] text-ink">
          VISION<span className="text-mint">.AI</span>
        </Link>
        <nav className="hidden items-center gap-1 text-sm sm:flex">
          {links.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`rounded-pill px-3 py-1.5 ${
                  active ? "bg-ink text-cream" : "text-ink/70 hover:text-ink"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
        <Link
          href="/history"
          className="rounded-pill border border-ink/20 px-4 py-1.5 text-xs font-semibold uppercase tracking-wider text-ink"
        >
          History
        </Link>
      </div>
    </header>
  );
}
