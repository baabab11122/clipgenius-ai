"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { ClipView } from "@/components/ClipView";
import { BackLink, Banner, Spinner } from "@/components/ui";

function ClipPageInner() {
  const params = useSearchParams();
  const id = params.get("id") || "";

  if (!id) {
    return (
      <div className="space-y-4">
        <BackLink href="/">Terug naar studio</BackLink>
        <Banner tone="error" title="Geen clip gekozen">
          Open een clip vanaf een project.
        </Banner>
      </div>
    );
  }

  return <ClipView clipId={id} />;
}

export default function ClipPage() {
  return (
    <Suspense
      fallback={
        <div className="card flex items-center justify-center gap-2 py-16 text-xs text-muted">
          <Spinner /> Clip laden…
        </div>
      }
    >
      <ClipPageInner />
    </Suspense>
  );
}
