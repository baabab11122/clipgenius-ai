"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { ProjectView } from "@/components/ProjectView";
import { BackLink, Banner, Spinner } from "@/components/ui";

function ProjectPageInner() {
  const params = useSearchParams();
  const id = params.get("id") || "";

  if (!id) {
    return (
      <div className="space-y-4">
        <BackLink href="/">Terug naar studio</BackLink>
        <Banner tone="error" title="Geen project gekozen">
          Open een project vanaf het dashboard.
        </Banner>
      </div>
    );
  }

  return <ProjectView projectId={id} />;
}

export default function ProjectPage() {
  return (
    <Suspense
      fallback={
        <div className="card flex items-center justify-center gap-2 py-16 text-xs text-muted">
          <Spinner /> Project laden…
        </div>
      }
    >
      <ProjectPageInner />
    </Suspense>
  );
}
