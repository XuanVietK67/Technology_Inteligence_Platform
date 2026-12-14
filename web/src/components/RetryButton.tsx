"use client";

import { useRouter } from "next/navigation";
import { Button } from "@/design-system/core/ui/button/button";

export function RetryButton() {
  const router = useRouter();

  return (
    <Button variant="secondary" size="sm" onClick={() => router.refresh()}>
      Try again
    </Button>
  );
}
