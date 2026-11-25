"use client";

import { useRouter } from "next/navigation";
import { markOnboarded } from "@/lib/history";

export default function OnboardingPage() {
  const router = useRouter();

  function accept() {
    markOnboarded();
    router.push("/");
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8 pt-8 text-center sm:text-left">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-mint">Welcome</p>
      <h1 className="text-4xl font-semibold tracking-tight text-ink">Melanin is not immunity.</h1>
      <p className="text-lg leading-relaxed text-muted">
        People with darker skin (Fitzpatrick types IV–VI) have a lower overall incidence of
        skin cancer, yet higher rates of late-stage diagnosis and death. Cancers often appear
        on palms, soles, nail beds, and mucosal surfaces.
      </p>
      <ul className="space-y-3 text-left text-ink/85">
        <li className="rounded-2xl bg-paper p-4 ring-1 ring-sand">
          <strong>The immunity myth.</strong> Melanin lowers UV penetration; it does not make
          skin cancer impossible.
        </li>
        <li className="rounded-2xl bg-paper p-4 ring-1 ring-sand">
          <strong>Hidden sites.</strong> Acral and subungual lesions are easy to miss.
        </li>
        <li className="rounded-2xl bg-paper p-4 ring-1 ring-sand">
          <strong>Not a diagnosis.</strong> Vision.AI uses a classifier trained on HAM10000
          dermoscopy plus Fitzpatrick17k clinical photos of darker skin. Africa EHR phototype
          tags are provisional, and Fitzpatrick17k labels are atlas labels. Phone photos are
          often unreliable. Only a licensed clinician can diagnose.
        </li>
      </ul>
      <button
        type="button"
        onClick={accept}
        className="w-full rounded-pill bg-ink px-6 py-3 font-semibold text-cream sm:w-auto"
      >
        I understand — continue
      </button>
    </div>
  );
}
