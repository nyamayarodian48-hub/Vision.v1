"use client";

import { useMemo, useState } from "react";
import type { AnatomicalSite } from "@/lib/types";

const sites: { id: AnatomicalSite; title: string; how: string; tip: string }[] = [
  {
    id: "palm",
    title: "Palms",
    how: "Open the hand under even indoor light. Photograph any new streak, dark patch, or changing mole on the palm or between fingers.",
    tip: "Fill the frame with the area of concern; avoid flash glare.",
  },
  {
    id: "sole",
    title: "Soles",
    how: "Sit and rest the foot on the opposite knee, or ask someone to help. Check the heel, arch, and between toes.",
    tip: "Acral melanoma is over-represented in melanated skin — do not skip this site.",
  },
  {
    id: "nail",
    title: "Nail beds",
    how: "Photograph fingernails and toenails looking for a new dark streak, pigment under the nail, or a line that widens.",
    tip: "Include the cuticle. A streak that involves the skin around the nail needs clinical review.",
  },
  {
    id: "mucosa",
    title: "Oral mucosa",
    how: "Use a well-lit bathroom mirror. Gently pull the lip and photograph persistent pigmented patches inside the mouth.",
    tip: "This is hard to self-photograph; a partner or clinician exam is often better.",
  },
];

export function BodyMap({
  selected,
  onSelect,
}: {
  selected?: AnatomicalSite;
  onSelect?: (site: AnatomicalSite) => void;
}) {
  const [focus, setFocus] = useState<AnatomicalSite>(selected ?? "palm");
  const active = selected ?? focus;
  const detail = useMemo(() => sites.find((s) => s.id === active) ?? sites[0], [active]);

  function pick(id: AnatomicalSite) {
    setFocus(id);
    onSelect?.(id);
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <svg viewBox="0 0 280 360" className="w-full max-w-sm justify-self-center" role="img" aria-label="Body map of high-risk sites">
        <rect width="280" height="360" rx="24" fill="#E4EDEC" />
        <ellipse cx="140" cy="48" rx="28" ry="32" fill="#1A333A" />
        <rect x="118" y="78" width="44" height="28" rx="10" fill="#1A333A" />
        <rect x="108" y="104" width="64" height="110" rx="18" fill="#1A333A" />
        <rect x="72" y="112" width="36" height="88" rx="16" fill="#1A333A" />
        <rect x="172" y="112" width="36" height="88" rx="16" fill="#1A333A" />
        <rect x="114" y="210" width="22" height="100" rx="10" fill="#1A333A" />
        <rect x="144" y="210" width="22" height="100" rx="10" fill="#1A333A" />
        <MapButton x={62} y={188} label="P" selected={active === "palm"} onClick={() => pick("palm")} />
        <MapButton x={188} y={188} label="P" selected={active === "palm"} onClick={() => pick("palm")} />
        <MapButton x={108} y={318} label="S" selected={active === "sole"} onClick={() => pick("sole")} />
        <MapButton x={148} y={318} label="S" selected={active === "sole"} onClick={() => pick("sole")} />
        <MapButton x={58} y={112} label="N" selected={active === "nail"} onClick={() => pick("nail")} />
        <MapButton x={198} y={112} label="N" selected={active === "nail"} onClick={() => pick("nail")} />
        <MapButton x={128} y={44} label="M" selected={active === "mucosa"} onClick={() => pick("mucosa")} />
      </svg>
      <div className="space-y-3">
        <div className="flex flex-wrap gap-2">
          {sites.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => pick(s.id)}
              className={`rounded-full px-3 py-1.5 text-sm ${
                active === s.id ? "bg-ink text-cream" : "bg-sand text-ink"
              }`}
            >
              {s.title}
            </button>
          ))}
        </div>
        <h2 className="text-2xl font-semibold">{detail.title}</h2>
        <p>{detail.how}</p>
        <p className="text-sm text-ink/70">{detail.tip}</p>
      </div>
    </div>
  );
}

function MapButton({
  x,
  y,
  label,
  selected,
  onClick,
}: {
  x: number | string;
  y: number | string;
  label: string;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <g
      role="button"
      tabIndex={0}
      onClick={onClick}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") onClick();
      }}
      className="cursor-pointer"
    >
      <circle cx={x} cy={y} r="16" fill={selected ? "#5ED4C4" : "#FAF6F2"} stroke="#1A333A" strokeWidth="2" />
      <text x={x} y={Number(y) + 4} textAnchor="middle" fontSize="11" fontWeight="700" fill="#1A333A">
        {label}
      </text>
    </g>
  );
}
